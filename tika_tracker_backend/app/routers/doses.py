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
from app.models import Clinic

log = logging.getLogger(__name__)
router = APIRouter(tags=["doses"])


@router.post("/doses", response_model=DosesOut)
def create_doses(body: DosesIn, actor: Actor = Depends(require_role("family", "clinic")), db: Session = Depends(get_db)):
    if (actor.role == "clinic") != (body.source == "clinic"):
        raise HTTPException(403, "Only clinic staff confirm doses as 'clinic'; families add 'scan' or 'self_report'")
    person, _ = load_person(db, actor, body.tika_id, "dose.write", need_manage=actor.role == "family")
    results = save_doses(db, person, body.doses, body.source,
                         confirmed_by=actor.account.id if body.source == "clinic" else None)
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
