"""Person records: profile with doses (GET /persons/{tika_id}) and computed schedule (GET /persons/{tika_id}/schedule).
SRS section 6.2. Every read is permission-checked and audited through services.records.load_person."""
from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app import clock
from app.db import get_db
from app.deps import Actor, current_actor
from app.rules.engine import load_rules
from sqlalchemy import select

from app.models import Dose, Vaccine
from app.schemas.common import LocalisedName
from app.schemas.person import AlertRecipientOut, OtherDoseOut, ProfileOut
from app.services.doses import vaccine_doses
from app.schemas.schedule import ScheduleOut
from app.services.alerts import alert_recipients
from app.services.family import age_parts
from app.services.records import load_person
from app.services.schedule import items_out, next_out, person_status, schedules_for

router = APIRouter(prefix="/persons", tags=["persons"])
TikaIdPath = Path(pattern=r"^TT-\d{4}-\d{4}$", examples=["TT-2017-0834"])


@router.get("/{tika_id}", response_model=ProfileOut)
def get_profile(tika_id: str = TikaIdPath, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    person, access = load_person(db, actor, tika_id, "person.read")
    today = clock.today(db)
    s = schedules_for(db, [person], today)[person.id]
    years, days = age_parts(person.dob, today)
    recipients = alert_recipients(db, person, today, clock.now(db))
    return ProfileOut(
        tika_id=person.tika_id, name_en=person.name_en, name_bn=person.name_bn, dob=person.dob, age_years=years,
        age_days=days, sex=person.sex, area=person.area, status=person_status(s), next=next_out(s),
        doses=items_out(s), other_doses=_other_doses(db, person), access=access.level, today=today,
        alert_recipients=[AlertRecipientOut(tika_id=r.person.tika_id, name_en=r.person.name_en,
                                            name_bn=r.person.name_bn, role=r.role)
                          if access.level != "clinic" else AlertRecipientOut(role=r.role) for r in recipients])


def _other_doses(db: Session, person) -> list[OtherDoseOut]:
    """Doses of vaccines the schedule rules do not cover, newest first (one query)."""
    rows = db.execute(select(Dose, Vaccine).join(Vaccine, Vaccine.code == Dose.vaccine_code)
                      .where(Dose.person_id == person.id, Dose.vaccine_code.not_in(list(vaccine_doses())))
                      .order_by(Dose.date.desc(), Dose.dose_no.desc())).all()
    return [OtherDoseOut(vaccine_code=d.vaccine_code, vaccine=LocalisedName(en=v.name_en, bn=v.name_bn), dose_no=d.dose_no,
                         date=d.date, source=d.source, product=d.product, batch=d.batch) for d, v in rows]


@router.get("/{tika_id}/schedule", response_model=ScheduleOut)
def get_schedule(tika_id: str = TikaIdPath, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    person, _ = load_person(db, actor, tika_id, "person.schedule.read")
    today = clock.today(db)
    s = schedules_for(db, [person], today)[person.id]
    return ScheduleOut(tika_id=person.tika_id, rules_version=s.rules_version, rules_reviewed=load_rules()["reviewed"],
                       today=today, status=person_status(s), next=next_out(s), items=items_out(s))
