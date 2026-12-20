"""Synthetic demo stock for Mugda Ward 7 (FR-INV, FR-CVM-05). Lot numbers are made up. One rabies lot expires soon
(FEFO picks it first), one has expired (never offered), flu is below its low-stock threshold. Idempotent."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ClinicVaccine, StockLot, StockTxn, VaccineProduct

CLINIC = "mugda-w7"
# (vaccine_code, brand, lot_no, expires_on, quantity, supplier)
LOTS = [
    ("RABIES", "Verorab", "DEMO-VRB-0412", date(2027, 1, 8), 4, "Demo supplier"),
    ("RABIES", "Rabivax", "DEMO-RBV-1180", date(2027, 8, 31), 18, "Demo supplier"),
    ("RABIES", "Rabivax", "DEMO-RBV-0071", date(2026, 11, 30), 2, "Demo supplier"),
    ("BCG", "BCG", "DEMO-BCG-2201", date(2027, 5, 31), 30, "EPI supply (demo)"),
    ("OPV", "OPV", "DEMO-OPV-3307", date(2027, 3, 31), 40, "EPI supply (demo)"),
    ("FLU", "Influvax Tetra", "DEMO-FLU-0915", date(2027, 6, 30), 6, "Demo supplier"),
]


def seed_stock(db: Session) -> int:
    added = 0
    for code, brand, lot_no, exp, qty, supplier in LOTS:
        p = db.scalar(select(VaccineProduct).where(VaccineProduct.vaccine_code == code, VaccineProduct.brand == brand))
        if p is None:
            continue
        if db.scalar(select(ClinicVaccine).where(ClinicVaccine.clinic_id == CLINIC, ClinicVaccine.vaccine_code == code)) is None:
            db.add(ClinicVaccine(clinic_id=CLINIC, vaccine_code=code, epi_free=code in ("BCG", "OPV")))
        if db.scalar(select(StockLot).where(StockLot.clinic_id == CLINIC, StockLot.product_id == p.id,
                                            StockLot.lot_no == lot_no)):
            continue
        lot = StockLot(clinic_id=CLINIC, product_id=p.id, lot_no=lot_no, expires_on=exp, supplier=supplier)
        db.add(lot)
        db.flush()
        db.add(StockTxn(lot_id=lot.id, kind="received", quantity=qty, reason="Demo delivery"))
        added += 1
    db.flush()
    return added
