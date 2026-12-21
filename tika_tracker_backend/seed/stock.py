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


def seed_sessions(db: Session) -> int:
    """Synthetic vaccination days (FR-CVM-04) so Find a clinic and booking have slots on stage. Ward 7: Saturday to
    Thursday 09:00-13:00, 20-minute slots, 3 places each; Mugda General: Sunday, Tuesday, Thursday 14:00-16:00, 30-minute
    slots, 2 places each, and it offers rabies and flu at its own (synthetic) prices. Added only when the clinic has no
    session yet, so a re-run never duplicates and never overwrites what a clinic set."""
    from datetime import time

    from app.models import ClinicSession
    added = 0
    plan = [
        (CLINIC, [5, 6, 0, 1, 2, 3], time(9), time(13), 20, 3),
        ("mugda-gen", [6, 1, 3], time(14), time(16), 30, 2),
    ]
    for clinic, weekdays, opens, closes, minutes, cap in plan:
        if db.scalar(select(ClinicSession.id).where(ClinicSession.clinic_id == clinic).limit(1)) is not None:
            continue
        for wd in weekdays:
            db.add(ClinicSession(clinic_id=clinic, weekday=wd, opens=opens, closes=closes,
                                 slot_minutes=minutes, capacity=cap, active=True))
            added += 1
    for clinic, code, price, fee in [("mugda-gen", "RABIES", 42000, 5000), ("mugda-gen", "FLU", 95000, 5000),
                                     (CLINIC, "RABIES", 38000, 0), (CLINIC, "FLU", 90000, 0)]:
        row = db.scalar(select(ClinicVaccine).where(ClinicVaccine.clinic_id == clinic, ClinicVaccine.vaccine_code == code))
        if row is None:
            db.add(ClinicVaccine(clinic_id=clinic, vaccine_code=code, price_paisa=price, admin_fee_paisa=fee))
        elif row.price_paisa is None:
            row.price_paisa, row.admin_fee_paisa = price, fee
    db.flush()
    return added
