"""POST /doses: save doses the user confirmed from a scan, a self-report, or a clinic confirmation (SRS 6.2).
Family members need manage access and may only send scan/self_report; clinic staff need clinic access to the
record and may only send clinic. A clinic-confirmed dose is never overwritten by the other two."""
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_role
from app.schemas.scan import DoseResultOut, DosesIn, DosesOut
from app.services.doses import save_doses
from app.services.records import load_person
from app.services.reminders import send_confirmed
from sqlalchemy import select

from app import clock
from app.models import Clinic, Dose, StockTxn
from app.services.stock import take_one

log = logging.getLogger(__name__)
router = APIRouter(tags=["doses"])


@router.post("/doses", response_model=DosesOut)
def create_doses(body: DosesIn, actor: Actor = Depends(require_role("family", "clinic")), db: Session = Depends(get_db)):
    if (actor.role == "clinic") != (body.source == "clinic"):
        raise HTTPException(403, "Only clinic staff confirm doses as 'clinic'; families add 'scan' or 'self_report'")
    if body.source != "clinic" and any(d.lot_id or d.route or d.site for d in body.doses):
        raise HTTPException(422, "Only a clinic records the vial, route and site")
    person, _ = load_person(db, actor, body.tika_id, "dose.write", need_manage=actor.role == "family")
    today = clock.today(db)
    lots = {}   # FR-CVM-05: check (and lock) every vial before anything is saved
    for d in body.doses:
        if d.lot_id:
            lots[(d.vaccine_code, d.dose_no)] = take_one(db, actor.account.clinic_id, d.lot_id, d.vaccine_code, today)
    results = save_doses(db, person, body.doses, body.source,
                         confirmed_by=actor.account.id if body.source == "clinic" else None)
    if body.source == "clinic":
        db.flush()
        for c, n, o in results:
            d = next(x for x in body.doses if x.vaccine_code == c and x.dose_no == n)
            dose = db.scalar(select(Dose).where(Dose.person_id == person.id, Dose.vaccine_code == c, Dose.dose_no == n,
                                                Dose.date == d.date, Dose.source == "clinic"))
            if dose is None:
                continue
            dose.clinic_id, dose.administered_by = actor.account.clinic_id, actor.account.id
            dose.route, dose.site = d.route or dose.route, d.site or dose.site
            if (c, n) in lots and o in ("saved", "updated") and dose.lot_id != lots[(c, n)][0].id:
                lot, product = lots[(c, n)]
                dose.lot_id, dose.product_id, dose.batch, dose.product = lot.id, product.id, lot.lot_no, product.brand
                db.add(StockTxn(lot_id=lot.id, kind="administered", quantity=1, dose_id=dose.id,
                                actor=actor.account.id, at=clock.now(db)))
    audit(db, actor.label, f"dose.write.{body.source}", person.tika_id, actor.ip)
    db.commit()
    if body.source == "clinic":  # tell the family (FR-CLN-01); in the SMS log as well
        clinic = db.get(Clinic, actor.account.clinic_id)
        for c, n, o in results:
            if o in ("saved", "updated"):
                d = next(x for x in body.doses if x.vaccine_code == c and x.dose_no == n)
                try:   # the dose is already saved: a failed SMS must not turn into an error
                    send_confirmed(db, person, c, n, d.date, clinic.name if clinic else "the clinic")
                except Exception:
                    db.rollback()
                    log.exception("confirmation SMS failed for %s", person.tika_id)
        db.commit()
    out = [DoseResultOut(vaccine_code=c, dose_no=n, outcome=o) for c, n, o in results]
    return DosesOut(results=out, saved=sum(o in ("saved", "updated") for _, _, o in results),
                    kept_clinic=sum(o == "kept_clinic" for _, _, o in results))
