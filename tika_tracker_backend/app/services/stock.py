"""Clinic stock (FR-INV-01..04, FR-CVM-05). Quantities are never stored: a lot's balance is the sum of its append-only
transactions. Expired or recalled lots are never given; the earliest expiry is used first (FEFO)."""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date

from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import StockLot, StockTxn, VaccineProduct

ADDS = ("received", "released", "adjusted")
REMOVES = ("administered", "wasted", "reserved", "recalled")


def balances(db: Session, lot_ids: list) -> dict:
    if not lot_ids:
        return {}
    signed = case((StockTxn.kind.in_(ADDS), StockTxn.quantity), else_=-StockTxn.quantity)
    rows = db.execute(select(StockTxn.lot_id, func.coalesce(func.sum(signed), 0))
                      .where(StockTxn.lot_id.in_(lot_ids)).group_by(StockTxn.lot_id)).all()
    out = defaultdict(int)
    out.update({lot_id: int(q) for lot_id, q in rows})
    return out


def usable(lot: StockLot, balance: int, today: date) -> bool:
    return lot.status == "usable" and lot.expires_on >= today and balance > 0


def fefo_lots(db: Session, clinic_id: str, vaccine_code: str, today: date) -> list[tuple[StockLot, VaccineProduct, int]]:
    """Lots this clinic can give for a vaccine, earliest expiry first."""
    rows = db.execute(select(StockLot, VaccineProduct).join(VaccineProduct, VaccineProduct.id == StockLot.product_id)
                      .where(StockLot.clinic_id == clinic_id, VaccineProduct.vaccine_code == vaccine_code)
                      .order_by(StockLot.expires_on, StockLot.created_at)).all()
    bal = balances(db, [lot.id for lot, _ in rows])
    return [(lot, p, bal[lot.id]) for lot, p in rows if usable(lot, bal[lot.id], today)]


def take_one(db: Session, clinic_id: str, lot_id: uuid.UUID, vaccine_code: str, today: date) -> tuple[StockLot, VaccineProduct]:
    """Check a lot can be given for this vaccine, locking it so two nurses cannot take the last vial at once."""
    lot = db.scalar(select(StockLot).where(StockLot.id == lot_id, StockLot.clinic_id == clinic_id).with_for_update())
    if lot is None:
        raise HTTPException(404, "Stock lot not found")
    product = db.get(VaccineProduct, lot.product_id)
    if product.vaccine_code != vaccine_code:
        raise HTTPException(422, "This lot is a different vaccine")
    if lot.status == "recalled":
        raise HTTPException(409, "This lot is recalled: do not use it")
    if lot.status != "usable":
        raise HTTPException(409, "This lot is quarantined")
    if lot.expires_on < today:
        raise HTTPException(409, f"This lot expired on {lot.expires_on.isoformat()}: do not use it")
    if balances(db, [lot.id])[lot.id] < 1:
        raise HTTPException(409, "This lot has no doses left")
    return lot, product
