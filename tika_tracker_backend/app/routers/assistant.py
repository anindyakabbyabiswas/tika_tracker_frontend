"""Ask Tika endpoints (SRS 6.2 POST /assistant/ask), the emergency alert and the health-worker hand-off.

The emergency alert goes to the closest family member: the first person on the record's alert list (set up through
consent, FR-FAM-02/03), skipping whoever is asking. The SMS says only that help was requested and to call; no
symptoms. At most one per record every 10 minutes. Every message is in the on-screen SMS log (reminder table)."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.config import get_settings
from app.db import get_db
from app.deps import Actor, require_role
from app.models import AssistantLog, Clinic, Handoff, Person, Reminder
from app.rag.answer import ask
from app.schemas.assistant import (AlertCandidateOut, AskIn, AskOut, CitationOut, EmergencyAlertIn, EmergencyAlertOut,
                                   EmergencyOut, HandoffIn, HandoffOut)
from app.services.alerts import Recipient, alert_recipients
from app.services.permissions import visible_owner_ids
from app.services.records import load_person
from app.services.registration import my_person
from app.services.schedule import schedules_for, vaccine_name

router = APIRouter(tags=["ask tika"])
ALERT_WINDOW = timedelta(minutes=10)


def _subject(db: Session, actor: Actor, tika_id: str | None, action: str) -> tuple[Person, Person]:
    me = my_person(db, actor)
    if tika_id is None or tika_id == me.tika_id:
        audit(db, actor.label, action, me.tika_id, actor.ip)  # own record: audited like every other read
        return me, me
    person, _ = load_person(db, actor, tika_id, action)
    return me, person


def _record_text(db: Session, person: Person, me: Person) -> str:
    """The subject's schedule for source [R]: vaccines, statuses and dates only, no names or IDs."""
    s = schedules_for(db, [person], clock.today(db))[person.id]
    who = "the person asking" if person.id == me.id else "a family member of the person asking"
    lines = [f"Record of {who}, age {(clock.today(db) - person.dob).days // 365} years. Today is {s.today}."]
    for d in s.doses:
        when = d.given.date if d.given else d.due_date
        lines.append(f"- {vaccine_name(d.vaccine_code).en} {d.label}: {d.status}{f' ({when})' if when else ''}")
    return "\n".join(lines)


_STATUS_BN = {"overdue": "বিলম্বিত", "due": "আজ দেওয়ার কথা", "due_soon": "শীঘ্রই", "upcoming": "আসন্ন"}
_STATUS_EN = {"overdue": "overdue since", "due": "due on", "due_soon": "due soon, on", "upcoming": "coming up on"}


def _due_summary(db: Session, person: Person) -> dict[str, str]:
    """Plain-language answer to "what is due next", built from the rules-engine schedule only (no model)."""
    s = schedules_for(db, [person], clock.today(db))[person.id]
    rank = {"overdue": 0, "due": 1, "due_soon": 2, "upcoming": 3}
    open_ = sorted((d for d in s.doses if d.due_date and (d.status in ("overdue", "due", "due_soon")
                    or (d.status == "upcoming" and d.due_date >= s.today))), key=lambda d: (rank[d.status], d.due_date))[:3]
    if not open_:
        return {"en": "No vaccine is due right now according to this record [R]. Your clinic can confirm.",
                "bn": "এই রেকর্ড অনুযায়ী এখন কোনো টিকা বাকি নেই [R]। নিশ্চিত হতে ক্লিনিকে জিজ্ঞেস করুন।"}
    en = [f"{vaccine_name(d.vaccine_code).en} {d.label}: {_STATUS_EN[d.status]} {d.due_date.isoformat()}" for d in open_]
    bn = [f"{vaccine_name(d.vaccine_code).bn} (ডোজ {d.dose_no}): {_STATUS_BN[d.status]}, {d.due_date.isoformat()}" for d in open_]
    return {"en": "According to this record: " + "; ".join(en) + " [R]. Please confirm with your clinic.",
            "bn": "এই রেকর্ড অনুযায়ী: " + "; ".join(bn) + " [R]। ক্লিনিকে নিশ্চিত করে নিন।"}


def _closest(db: Session, subject: Person, me: Person) -> Recipient | None:
    for r in alert_recipients(db, subject, clock.today(db), clock.now(db)):
        if r.person.id not in (me.id, subject.id):  # never alert the asker or the person in the emergency
            return r
    return None


def _candidate(r: Recipient | None) -> AlertCandidateOut | None:
    return AlertCandidateOut(name_en=r.person.name_en, name_bn=r.person.name_bn, role=r.role) if r else None


@router.post("/assistant/ask", response_model=AskOut)
def ask_tika(body: AskIn, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    me, subject = _subject(db, actor, body.subject_tika_id, "assistant.subject")
    household = db.scalars(select(Person).where(Person.id.in_([me.id, subject.id, *(pid for pid, _ in visible_owner_ids(db, me.id))]))).all()
    names = [n for p in household for n in (p.name_en, p.name_bn)]
    r = ask(db, body.question, names=names, record=_record_text(db, subject, me), account_id=actor.account.id,
            subject_id=subject.id, lang_hint=body.language, due=_due_summary(db, subject))
    s = get_settings()
    emergency = None
    if r.kind == "emergency":
        emergency = EmergencyOut(kind=r.emergency_kind or "emergency", number=s.emergency_number,
                                 helpline=s.health_helpline, notify=_candidate(_closest(db, subject, me)))
        audit(db, actor.label, "assistant.emergency", subject.tika_id, actor.ip)
    db.commit()
    return AskOut(kind=r.kind, text=r.text, language=r.language, cached=r.cached, log_id=r.log_id, emergency=emergency,
                  citations=[CitationOut(**c.__dict__) for c in r.citations],
                  handoff_offered=r.kind in ("no_info", "unavailable", "referral"))


@router.post("/assistant/emergency-alert", response_model=EmergencyAlertOut)
def emergency_alert(body: EmergencyAlertIn, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    me, subject = _subject(db, actor, body.subject_tika_id, "assistant.alert_subject")
    # Only after an emergency answer this account received about this record, in the last 10 minutes.
    entry = db.get(AssistantLog, body.log_id)
    now = clock.now(db)
    if (entry is None or entry.account_id != actor.account.id or entry.subject_id != subject.id
            or not entry.route.startswith("emergency") or entry.created_at < now - ALERT_WINDOW - timedelta(minutes=5)):
        raise HTTPException(409, "No recent emergency answer for this record")
    target = _closest(db, subject, me)
    if target is None:
        return EmergencyAlertOut(status="no_recipient", notified=None)
    recent = select(Reminder.id).where(Reminder.kind == "emergency", Reminder.person_id == subject.id,
                                       Reminder.send_at > now - ALERT_WINDOW)
    if db.scalar(recent) is not None:
        return EmergencyAlertOut(status="already_sent", notified=_candidate(target))
    key = f"emergency:{subject.id}:{int(now.timestamp()) // 60}"  # unique per minute: a concurrent twin fails below
    me_en, me_bn = me.name_en.split()[0], me.name_bn.split()[0]
    if subject.id == me.id:
        en = f"Tika Tracker EMERGENCY: {me.name_en} may need urgent help. Please call {me_en} now."
        bn = f"টিকা ট্র্যাকার জরুরি: {me.name_bn}-এর এখনই সাহায্য লাগতে পারে। অনুগ্রহ করে এখনই {me_bn}-কে ফোন করুন।"
    else:
        en = f"Tika Tracker EMERGENCY: {me.name_en} asked for urgent help for {subject.name_en.split()[0]}. Please call {me_en} now."
        bn = f"টিকা ট্র্যাকার জরুরি: {me.name_bn} {subject.name_bn.split()[0]}-এর জন্য জরুরি সাহায্য চেয়েছেন। এখনই {me_bn}-কে ফোন করুন।"
    # Demo SMS provider: the message is recorded and shown in the on-screen SMS log (step 7 adds real sending).
    db.add(Reminder(person_id=subject.id, recipient_id=target.person.id, channel="sms", kind="emergency", send_at=now,
                    status="sent", body_en=en, body_bn=bn, dedupe_key=key, provider_ref="log"))
    audit(db, actor.label, "assistant.emergency_alert", subject.tika_id, actor.ip)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return EmergencyAlertOut(status="already_sent", notified=_candidate(target))
    return EmergencyAlertOut(status="sent", notified=_candidate(target))


@router.post("/handoffs", response_model=HandoffOut, status_code=201)
def handoff(body: HandoffIn, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    """FR-NEW-03: send an unanswered question to a health worker at the person's clinic."""
    me, subject = _subject(db, actor, body.subject_tika_id, "handoff.subject")
    clinic_id = subject.clinic_id or me.clinic_id
    if clinic_id is None:
        raise HTTPException(409, "No clinic is linked to this record yet")
    entry = db.get(AssistantLog, body.log_id) if body.log_id else None
    qid = entry.id if entry is not None and entry.account_id == actor.account.id else None
    h = Handoff(person_id=subject.id, clinic_id=clinic_id, question=body.question, question_id=qid)
    db.add(h)
    audit(db, actor.label, "handoff.create", subject.tika_id, actor.ip)
    db.commit()
    return HandoffOut(id=str(h.id), clinic=db.get(Clinic, clinic_id).name)
