"""Clinic dashboard (FR-CLN-01..03) and hand-off queue (FR-NEW-03). Every route needs a clinic account of an
approved organisation (require_org_approved); a clinic sees only people registered with it who consented to share
(access_for). The QR scan opens GET /persons/{tika_id}; a dose is confirmed with POST /doses (source = clinic)."""
from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_org_approved
from app.models import Account, AssistantLog, Clinic, Consent, Dose, Handoff, Permission, Person
from app.schemas.clinic import (ClinicInfoOut, HandoffAnswerIn, HandoffAnswerOut, HandoffRowOut, NudgeIn, NudgeOut,
                                OverdueRowOut, OverviewOut)
from app.schemas.common import LocalisedName
from app.security import decrypt_phone, mask_phone
from app.services.permissions import ADULT_AGE, access_for, age_years, permission_valid
from app.services.reminders import contacts, contacts_for, send_handoff_answer, send_nudge
from app.services.schedule import schedules_for, vaccine_name

log = logging.getLogger(__name__)
router = APIRouter(tags=["clinic"])
staff = require_org_approved("clinic")


def _my_clinic(db: Session, actor: Actor, clinic_id: str) -> Clinic:
    if clinic_id != actor.account.clinic_id:
        raise HTTPException(404, "Not found")
    return db.get(Clinic, clinic_id)


def _patients(db: Session, clinic: Clinic) -> list[Person]:
    """Registered with this clinic AND consented to share with it (one query each, no N+1)."""
    consented = select(Consent.person_id).where(Consent.scope == "clinic_share", Consent.granted_to == f"clinic:{clinic.id}",
                                                Consent.withdrawn_at.is_(None))
    return db.scalars(select(Person).where(Person.clinic_id == clinic.id, Person.status == "active",
                                           Person.id.in_(consented))).all()


def _phone(p: Person) -> str | None:
    if not p.phone_enc:
        return None
    try:
        return mask_phone(decrypt_phone(p.phone_enc))
    except InvalidToken:   # wrong PHONE_FERNET_KEY for this row: hide the number, keep the list working
        log.warning("phone of %s cannot be decrypted with the current key", p.tika_id)
        return None


@router.get("/clinics/{clinic_id}/overdue", response_model=OverviewOut)
def overdue(clinic_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-CLN-02: everyone overdue in this clinic's list, most days overdue first, plus the dashboard counts."""
    clinic = _my_clinic(db, actor, clinic_id)
    today = clock.today(db)
    people = _patients(db, clinic)
    schedules = schedules_for(db, people, today)
    by_id, now = {p.id: p for p in people}, clock.now(db)
    managed = {perm.owner_id for perm in db.scalars(select(Permission).where(Permission.owner_id.in_(list(by_id)),
                                                                             Permission.level == "manage"))
               if permission_valid(perm, by_id[perm.owner_id], today, now)}
    rows, adults_due = [], 0
    for p in people:
        s = schedules[p.id]
        late = [d for d in s.doses if d.status == "overdue" and d.due_date]
        if late:
            d = max(late, key=lambda x: x.days_overdue)
            v = vaccine_name(d.vaccine_code)
            rows.append(OverdueRowOut(tika_id=p.tika_id, name=LocalisedName(en=p.name_en, bn=p.name_bn),
                                      age_years=age_years(p.dob, today), vaccine_code=d.vaccine_code, vaccine=v,
                                      dose_no=d.dose_no, label=d.label, due_date=d.due_date, days_overdue=d.days_overdue,
                                      phone_masked=_phone(p), linked_family=p.id in managed))
        elif age_years(p.dob, today) >= ADULT_AGE and any(
                d.status in ("due", "due_soon") and d.due_date and d.due_date <= today + timedelta(days=7) for d in s.doses):
            adults_due += 1
    rows.sort(key=lambda r: -r.days_overdue)
    accounts = select(Account.id).where(Account.clinic_id == clinic.id)
    confirmed = db.scalar(select(func.count(Dose.id)).where(Dose.source == "clinic", Dose.date == today,
                                                           Dose.confirmed_by.in_(accounts)))
    open_h = db.scalar(select(func.count(Handoff.id)).where(Handoff.clinic_id == clinic.id, Handoff.status == "open"))
    # One audit row per record shown: the list reveals names, ages and doses.
    for r in rows:
        audit(db, actor.label, "clinic.overdue_list", r.tika_id, actor.ip)
    db.commit()
    return OverviewOut(clinic=ClinicInfoOut(id=clinic.id, name=clinic.name, ward=clinic.ward, today=today),
                       overdue_children=sum(r.age_years < ADULT_AGE for r in rows),
                       overdue_adults=sum(r.age_years >= ADULT_AGE for r in rows), adults_due_week=adults_due,
                       confirmed_today=confirmed or 0, open_handoffs=open_h or 0, rows=rows)


@router.post("/reminders/send", response_model=NudgeOut)
def send_reminders(body: NudgeIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-CLN-03: one action sends an overdue reminder to everyone selected (once per dose per day). Ids no longer on
    the list (consent withdrawn since the page loaded) are skipped, never messaged."""
    clinic = db.get(Clinic, actor.account.clinic_id)
    today, now = clock.today(db), clock.now(db)
    wanted = set(body.tika_ids)
    allowed = [p for p in _patients(db, clinic) if p.tika_id in wanted]   # same rule as access_for, in one query
    schedules = schedules_for(db, allowed, today)
    to = contacts_for(db, allowed, today, now)
    plan = []
    for p in allowed:
        late = [d for d in schedules[p.id].doses if d.status == "overdue"]
        if late:
            plan.append((p.id, p.tika_id, p.phone_enc, late[0], to[p.id]))
    people = {p.id: p for p in allowed}
    sms = no_contact = 0
    for pid, tika_id, phone, d, recipients in plan:   # plain values: send_once commits, which expires ORM objects
        n = send_nudge(db, people[pid], d, clinic.name, recipients, today, now)
        sms += n
        no_contact += 0 if recipients else 1
        audit(db, actor.label, "clinic.reminder", tika_id, actor.ip)
    db.commit()
    return NudgeOut(people=len(allowed), sms=sms, no_contact=no_contact, skipped=len(wanted) - len(allowed))


@router.get("/clinics/{clinic_id}/handoffs", response_model=list[HandoffRowOut])
def handoffs(clinic_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-NEW-03: questions the assistant could not answer, newest first. Open ones first."""
    clinic = _my_clinic(db, actor, clinic_id)
    rows = db.execute(select(Handoff, Person).outerjoin(Person, Person.id == Handoff.person_id)
                      .where(Handoff.clinic_id == clinic.id).order_by((Handoff.status == "open").desc(), Handoff.created_at.desc())
                      .limit(50)).all()
    out = []
    for h, p in rows:
        visible = p is not None and access_for(db, actor, p).can_view
        out.append(HandoffRowOut(id=str(h.id), tika_id=p.tika_id if visible else None,
                                 name=LocalisedName(en=p.name_en, bn=p.name_bn) if visible else None,
                                 question=h.question, status=h.status, answer=h.answer, created_at=h.created_at))
        audit(db, actor.label, "clinic.handoff_read", p.tika_id if visible else None, actor.ip)
    db.commit()
    return out


@router.post("/handoffs/{handoff_id}/answer", response_model=HandoffAnswerOut)
def answer_handoff(handoff_id: uuid.UUID, body: HandoffAnswerIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """A health worker answers; only the person who asked gets the answer by SMS (and in their SMS log)."""
    h = db.scalar(select(Handoff).where(Handoff.id == handoff_id).with_for_update())   # two staff cannot both answer
    if h is None or h.clinic_id != actor.account.clinic_id:
        raise HTTPException(404, "Not found")
    if h.status != "open":
        raise HTTPException(409, "This question has already been answered")
    p = db.get(Person, h.person_id) if h.person_id else None
    asker = None
    if h.question_id:
        log_row = db.get(AssistantLog, h.question_id)
        acc = db.get(Account, log_row.account_id) if log_row and log_row.account_id else None
        asker = db.get(Person, acc.person_id) if acc and acc.person_id else None
    # The asker when known; otherwise (older hand-offs) the record's own contacts.
    to_list = [asker] if asker is not None and asker.phone_enc else (contacts(db, p) if p is not None and asker is None else [])
    if not to_list:
        raise HTTPException(409, "There is no phone to send this answer to; call the family instead")
    h.status, h.answer, h.answered_by = "answered", body.answer.strip(), actor.account.id
    audit(db, actor.label, "handoff.answer", p.tika_id if p else None, actor.ip)
    hid, answer, clinic_name = h.id, h.answer, db.get(Clinic, h.clinic_id).name
    db.commit()
    sms = send_handoff_answer(db, p, to_list, hid, answer, clinic_name)
    db.commit()
    return HandoffAnswerOut(id=str(hid), status="answered", sms=sms)
