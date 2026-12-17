"""The signed-in account (GET /me) and their household (GET /me/family)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, current_actor, require_role
from app.models import Person
from app.schemas.family import FamilyMemberOut, FamilyOut
from app.schemas.me import MeOut
from app.services.family import age_parts, relations
from app.services.permissions import visible_owner_ids
from app.services.schedule import next_out, person_status, schedules_for

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=MeOut)
def me(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    acc = actor.account
    person = db.get(Person, acc.person_id) if acc.person_id else None
    if person:
        audit(db, actor.label, "me.read", person.tika_id, actor.ip)
        db.commit()
    return MeOut(role=acc.role, display_name=acc.display_name, clinic_id=acc.clinic_id, agency_id=acc.agency_id,
                 tika_id=person.tika_id if person else None, name_en=person.name_en if person else None,
                 name_bn=person.name_bn if person else None)


@router.get("/family", response_model=FamilyOut)
def my_family(actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    me_id = actor.account.person_id
    if me_id is None:
        raise HTTPException(409, "Finish registration first")
    levels = dict(visible_owner_ids(db, me_id))
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_(levels)))}
    today = clock.today(db)
    schedules = schedules_for(db, list(people.values()), today)
    rel = relations(db, me_id, people)
    tika = {pid: p.tika_id for pid, p in people.items()}

    members = []
    for pid, p in people.items():
        r, s = rel[pid], schedules[pid]
        years, days = age_parts(p.dob, today)
        members.append(FamilyMemberOut(
            tika_id=p.tika_id, name_en=p.name_en, name_bn=p.name_bn, dob=p.dob, age_years=years, age_days=days,
            sex=p.sex, area=p.area, relation=r["relation"], access=levels[pid], generation=r["generation"],
            parents=[tika[x] for x in r["parents"]], spouse=tika.get(r["spouse"]) if r["spouse"] else None,
            i_am_caregiver=r["i_am_caregiver"], is_caregiver_of_me=r["is_caregiver_of_me"],
            status=person_status(s), next=next_out(s)))
    # Me first, then by generation, then oldest first.
    members.sort(key=lambda m: (m.relation != "self", m.generation, m.dob))
    audit(db, actor.label, "family.read", ",".join(m.tika_id for m in members), actor.ip)
    db.commit()
    return FamilyOut(today=today, me=tika[me_id], members=members, total=len(members),
                     up_to_date=sum(m.status == "up_to_date" for m in members))
