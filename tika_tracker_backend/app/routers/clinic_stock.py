"""Clinic > Stock (FR-INV-01..04): receive deliveries by lot, see balances and expiry, record wastage, recall a lot,
and list the lots a nurse may give for a vaccine (FEFO). Every change is an append-only transaction and is audited."""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_org_approved
from app.models import ClinicVaccine, StockLot, StockTxn, Vaccine, VaccineProduct
from app.schemas.common import LocalisedName
from app.services.stock import balances, fefo_lots

router = APIRouter(tags=["clinic-stock"])
staff = require_org_approved("clinic")
EXPIRY_WARN_DAYS = 30


class LotOut(BaseModel):
    id: str
    vaccine_code: str
    vaccine: LocalisedName
    brand: str
    lot_no: str
    expires_on: date
    supplier: str | None
    status: str
    balance: int
    state: Literal["ok", "expiring", "expired", "recalled", "quarantined", "empty"]


class VaccineStockOut(BaseModel):
    vaccine_code: str
    vaccine: LocalisedName
    usable: int
    threshold: int
    low: bool


class StockOut(BaseModel):
    today: date
    lots: list[LotOut]
    vaccines: list[VaccineStockOut]
    expiring_soon: int
    expired_with_stock: int


class ProductOut(BaseModel):
    id: str
    vaccine_code: str
    vaccine: LocalisedName
    brand: str


class ReceiveIn(BaseModel):
    product_id: uuid.UUID
    lot_no: str = Field(min_length=1, max_length=40)
    expires_on: date
    quantity: int = Field(gt=0, le=10000)
    supplier: str | None = Field(None, max_length=120)


class WasteIn(BaseModel):
    quantity: int = Field(gt=0, le=10000)
    reason: str = Field(min_length=3, max_length=300)


class RecallIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class GiveLotOut(BaseModel):
    id: str
    brand: str
    lot_no: str
    expires_on: date
    balance: int


def _own(actor: Actor, clinic_id: str) -> None:
    if clinic_id != actor.account.clinic_id:
        raise HTTPException(404, "Not found")


def _state(lot: StockLot, bal: int, today: date) -> str:
    if lot.status == "recalled":
        return "recalled"
    if lot.status == "quarantined":
        return "quarantined"
    if lot.expires_on < today:
        return "expired"
    if bal <= 0:
        return "empty"
    return "expiring" if lot.expires_on <= today + timedelta(days=EXPIRY_WARN_DAYS) else "ok"


@router.get("/clinics/{clinic_id}/stock", response_model=StockOut)
def stock(clinic_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    _own(actor, clinic_id)
    today = clock.today(db)
    rows = db.execute(select(StockLot, VaccineProduct, Vaccine)
                      .join(VaccineProduct, VaccineProduct.id == StockLot.product_id)
                      .join(Vaccine, Vaccine.code == VaccineProduct.vaccine_code)
                      .where(StockLot.clinic_id == clinic_id).order_by(Vaccine.name_en, StockLot.expires_on)).all()
    bal = balances(db, [lot.id for lot, _, _ in rows])
    thresholds = {cv.vaccine_code: cv.low_stock_threshold
                  for cv in db.scalars(select(ClinicVaccine).where(ClinicVaccine.clinic_id == clinic_id))}
    lots, per = [], {}
    for lot, p, v in rows:
        b, st = bal[lot.id], _state(lot, bal[lot.id], today)
        lots.append(LotOut(id=str(lot.id), vaccine_code=v.code, vaccine=LocalisedName(en=v.name_en, bn=v.name_bn),
                           brand=p.brand, lot_no=lot.lot_no, expires_on=lot.expires_on, supplier=lot.supplier,
                           status=lot.status, balance=b, state=st))
        agg = per.setdefault(v.code, [v, 0])
        if st in ("ok", "expiring"):
            agg[1] += b
    vaccines = []
    for code, (v, n) in per.items():
        th = thresholds.get(code, 10)
        vaccines.append(VaccineStockOut(vaccine_code=code, vaccine=LocalisedName(en=v.name_en, bn=v.name_bn),
                                        usable=n, threshold=th, low=n < th))
    return StockOut(today=today, lots=lots, vaccines=vaccines,
                    expiring_soon=sum(x.state == "expiring" for x in lots),
                    expired_with_stock=sum(x.state == "expired" and x.balance > 0 for x in lots))


@router.get("/clinics/{clinic_id}/stock/products", response_model=list[ProductOut])
def products(clinic_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """Brands a delivery can be logged against (catalogue products; clinics never create them)."""
    _own(actor, clinic_id)
    rows = db.execute(select(VaccineProduct, Vaccine).join(Vaccine, Vaccine.code == VaccineProduct.vaccine_code)
                      .where(Vaccine.active.is_(True)).order_by(Vaccine.name_en, VaccineProduct.brand)).all()
    return [ProductOut(id=str(p.id), vaccine_code=v.code, vaccine=LocalisedName(en=v.name_en, bn=v.name_bn), brand=p.brand)
            for p, v in rows]


@router.post("/clinics/{clinic_id}/stock/lots", response_model=LotOut, status_code=201)
def receive(clinic_id: str, body: ReceiveIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-INV-01: log a delivery. The same lot again adds to it; an already expired lot is refused."""
    _own(actor, clinic_id)
    today = clock.today(db)
    p = db.get(VaccineProduct, body.product_id)
    if p is None:
        raise HTTPException(404, "Product not found")
    if body.expires_on < today:
        raise HTTPException(422, "This lot has already expired: do not accept it")
    lot_no = body.lot_no.strip().upper()
    lot = db.scalar(select(StockLot).where(StockLot.clinic_id == clinic_id, StockLot.product_id == p.id,
                                           StockLot.lot_no == lot_no))
    if lot is None:
        lot = StockLot(clinic_id=clinic_id, product_id=p.id, lot_no=lot_no, expires_on=body.expires_on,
                       supplier=body.supplier, created_by=actor.account.id)
        db.add(lot)
        db.flush()
    elif lot.expires_on != body.expires_on:
        raise HTTPException(409, f"Lot {lot_no} is already recorded with expiry {lot.expires_on.isoformat()}")
    elif lot.status == "recalled":
        raise HTTPException(409, f"Lot {lot_no} is recalled")
    db.add(StockTxn(lot_id=lot.id, kind="received", quantity=body.quantity, actor=actor.account.id, at=clock.now(db)))
    if db.scalar(select(ClinicVaccine).where(ClinicVaccine.clinic_id == clinic_id,
                                             ClinicVaccine.vaccine_code == p.vaccine_code)) is None:
        db.add(ClinicVaccine(clinic_id=clinic_id, vaccine_code=p.vaccine_code))   # stocking it means offering it
    audit(db, actor.label, "stock.received", f"stock_lot:{lot.id}", actor.ip)
    db.commit()
    v = db.get(Vaccine, p.vaccine_code)
    b = balances(db, [lot.id])[lot.id]
    return LotOut(id=str(lot.id), vaccine_code=v.code, vaccine=LocalisedName(en=v.name_en, bn=v.name_bn), brand=p.brand,
                  lot_no=lot.lot_no, expires_on=lot.expires_on, supplier=lot.supplier, status=lot.status, balance=b,
                  state=_state(lot, b, today))


def _lot(db: Session, clinic_id: str, lot_id: uuid.UUID) -> StockLot:
    lot = db.scalar(select(StockLot).where(StockLot.id == lot_id, StockLot.clinic_id == clinic_id).with_for_update())
    if lot is None:
        raise HTTPException(404, "Stock lot not found")
    return lot


@router.post("/clinics/{clinic_id}/stock/lots/{lot_id}/waste", status_code=204)
def waste(clinic_id: str, lot_id: uuid.UUID, body: WasteIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-INV-02: broken vial, cold-chain break, opened vial past its time, expired stock disposed."""
    _own(actor, clinic_id)
    lot = _lot(db, clinic_id, lot_id)
    if body.quantity > balances(db, [lot.id])[lot.id]:
        raise HTTPException(409, "More than this lot holds")
    db.add(StockTxn(lot_id=lot.id, kind="wasted", quantity=body.quantity, reason=body.reason.strip(),
                    actor=actor.account.id, at=clock.now(db)))
    audit(db, actor.label, "stock.wasted", f"stock_lot:{lot.id}", actor.ip)
    db.commit()


@router.post("/clinics/{clinic_id}/stock/lots/{lot_id}/recall", status_code=204)
def recall(clinic_id: str, lot_id: uuid.UUID, body: RecallIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-INV-03: a recalled lot can never be given again; its remaining doses leave usable stock."""
    _own(actor, clinic_id)
    lot = _lot(db, clinic_id, lot_id)
    if lot.status == "recalled":
        raise HTTPException(409, "Already recalled")
    left = balances(db, [lot.id])[lot.id]
    lot.status = "recalled"
    if left > 0:
        db.add(StockTxn(lot_id=lot.id, kind="recalled", quantity=left, reason=body.reason.strip(),
                        actor=actor.account.id, at=clock.now(db)))
    audit(db, actor.label, "stock.recalled", f"stock_lot:{lot.id}", actor.ip)
    db.commit()


@router.get("/clinics/{clinic_id}/stock/give/{vaccine_code}", response_model=list[GiveLotOut])
def lots_to_give(clinic_id: str, vaccine_code: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-CVM-05: lots a nurse may use for this vaccine, earliest expiry first (the first one is suggested)."""
    _own(actor, clinic_id)
    return [GiveLotOut(id=str(lot.id), brand=p.brand, lot_no=lot.lot_no, expires_on=lot.expires_on, balance=b)
            for lot, p, b in fefo_lots(db, clinic_id, vaccine_code, clock.today(db))]
