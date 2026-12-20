"""Reminder and escalation cycle (FR-REM-01, 03, 04; FR-RAB-02). Runs every minute in the API process (APScheduler)
and right after the demo clock moves. Idempotent: every message has a dedupe key, so running twice sends nothing twice.

  - 3 days and 1 day before a due dose: SMS to the record's "first" recipients (FR-REM-01/03).
  - Rabies PEP (stronger, FR-RAB-02): also on the due day.
  - When a dose becomes overdue (its due window has passed): "missed" SMS to the first recipients; after the rule's
    escalate_after_hours (24 h, PEP 12 h) an escalation SMS to the "escalation" relatives (FR-REM-04).
Payment never limits any of this: nothing here reads plan or subscription state."""
from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta

from sqlalchemy import case, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.schemas.common import LocalisedName
from app.audit import audit
from app.config import get_settings
from app.models import Clinic, Course, Permission, Person, Reminder
from app.services.alerts import Recipient
from app.services.permissions import ADULT_AGE, age_years, permission_valid
from app.services.schedule import schedules_for, vaccine_name
from app.services.sms import deliver

log = logging.getLogger("tika.reminders")
ESCALATION_LOOKBACK = timedelta(days=14)   # never escalate doses that were missed long ago (no message floods)
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def _bn(n: int | str) -> str:
    return str(n).translate(BN_DIGITS)


def _first(name: str) -> str:
    return name.split()[0]


def _day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=clock.DHAKA)


def texts(kind: str, p: Person, vaccine_code: str, dose_no: int, due: date, place: str | None, helper: Person | None) -> tuple[str, str]:
    v = vaccine_name(vaccine_code)
    en_d, bn_d = due.strftime("%d %b"), _bn(due.strftime("%d/%m"))
    who_en, who_bn = _first(p.name_en), _first(p.name_bn)
    at_en, at_bn = (f" at {place}" if place else ""), (f", {place}" if place else "")
    if kind == "pre3":
        return (f"Tika Tracker: {who_en}'s {v.en} dose {dose_no} is due in 3 days ({en_d}){at_en}.",
                f"টিকা ট্র্যাকার: {who_bn}-এর {v.bn} {_bn(dose_no)} নম্বর ডোজ ৩ দিন পর ({bn_d}){at_bn}।")
    if kind == "pre1":
        return (f"Tika Tracker: {who_en}'s {v.en} dose {dose_no} is due tomorrow ({en_d}){at_en}.",
                f"টিকা ট্র্যাকার: {who_bn}-এর {v.bn} {_bn(dose_no)} নম্বর ডোজ আগামীকাল ({bn_d}){at_bn}।")
    if kind == "due":
        return (f"Tika Tracker: {who_en}'s {v.en} dose {dose_no} is due TODAY{at_en}. Do not skip it.",
                f"টিকা ট্র্যাকার: {who_bn}-এর {v.bn} {_bn(dose_no)} নম্বর ডোজ আজ{at_bn}। বাদ দেবেন না।")
    if kind == "missed":
        return (f"Tika Tracker: {who_en}'s {v.en} dose {dose_no} was missed ({en_d}). Please go to the clinic as soon as possible.",
                f"টিকা ট্র্যাকার: {who_bn}-এর {v.bn} {_bn(dose_no)} নম্বর ডোজ বাদ পড়েছে ({bn_d})। যত দ্রুত সম্ভব ক্লিনিকে যান।")
    h_en, h_bn = (_first(helper.name_en), _first(helper.name_bn)) if helper else ("the family", "পরিবারকে")
    return (f"Tika Tracker: {who_en}'s {v.en} dose {dose_no} was missed ({en_d}). Please help {h_en} get it done.",
            f"টিকা ট্র্যাকার: {who_bn}-এর {v.bn} {_bn(dose_no)} নম্বর ডোজ বাদ পড়েছে ({bn_d})। {h_bn}-কে সাহায্য করুন।")


def _queue(db: Session, kind: str, p: Person, to: Person, d, place: str | None, helper: Person | None, now: datetime) -> bool:
    key = f"{kind}:{p.id}:{d.vaccine_code}:{d.dose_no}:{d.due_date}:{to.id}"
    if db.scalar(select(Reminder.id).where(Reminder.dedupe_key == key)) is not None:
        return False
    en, bn = texts(kind, p, d.vaccine_code, d.dose_no, d.due_date, place, helper)
    r = Reminder(person_id=p.id, recipient_id=to.id, channel="sms", kind=kind, vaccine_code=d.vaccine_code,
                 dose_no=d.dose_no, due_date=d.due_date, send_at=now, body_en=en, body_bn=bn, dedupe_key=key)
    return send_once(db, r)


def _notification_meta(r: Reminder) -> tuple[str, str, str, str]:
    """Map a reminder row to (notification kind, title_en, title_bn, client route hint)."""
    rabies_link = "rabies" if r.vaccine_code == "RABIES" else "family"
    table = {
        "pre3": ("dose_upcoming", "Upcoming vaccine dose", "আসন্ন টিকার ডোজ", rabies_link),
        "pre1": ("dose_upcoming", "Dose due tomorrow", "আগামীকাল ডোজ দেওয়ার দিন", rabies_link),
        "due": ("dose_due", "Dose due today", "আজ ডোজ দেওয়ার দিন", rabies_link),
        "missed": ("dose_overdue", "Missed vaccine dose", "টিকার ডোজ বাদ পড়েছে", rabies_link),
        "escalation": ("dose_escalation", "Family follow-up needed", "পরিবারের সহায়তা প্রয়োজন", rabies_link),
        "clinic_nudge": ("dose_overdue", "Clinic reminder: overdue dose", "ক্লিনিকের রিমাইন্ডার: বাকি ডোজ", "family"),
        "confirmed": ("dose_confirmed", "Dose confirmed by clinic", "ক্লিনিক ডোজ নিশ্চিত করেছে", "family"),
        "handoff_answer": ("handoff_answer", "Health worker replied", "স্বাস্থ্যকর্মী উত্তর দিয়েছেন", "ask"),
        "travel_nudge": ("travel_nudge", "Travel vaccine needed", "ভ্রমণের টিকা প্রয়োজন", "family"),
        "campaign": ("campaign", "Vaccination campaign alert", "টিকা ক্যাম্পেইন সতর্কবার্তা", "reminders"),
        "share_request": ("share_request", "New sharing request", "নতুন শেয়ারিং অনুরোধ", "home"),
        "registered": ("registered", "Record registered at clinic", "ক্লিনিকে রেকর্ড নিবন্ধিত", "home"),
    }
    return table.get(r.kind, (r.kind, "Vaccine notification", "টিকার বিজ্ঞপ্তি", "reminders"))


def send_once(db: Session, r: Reminder) -> bool:
    """Insert the message (unique dedupe_key), write & commit its in-app notification first (FR-NTF-02), and only
    then attempt SMS delivery — so an SMS failure never stops the in-app notification or resends the message."""
    try:
        with db.begin_nested():
            db.add(r)
            db.flush()
    except IntegrityError:  # another worker queued it first
        return False
    db.commit()       # the row exists before anything leaves the building: a later failure never resends it
    try:
        from app.services.notifications import notify_recipient_accounts
        kind, title_en, title_bn, link = _notification_meta(r)
        notify_recipient_accounts(db, r.recipient_id, person_id=r.person_id, kind=kind,
                                  title_en=title_en, title_bn=title_bn,
                                  body_en=r.body_en, body_bn=r.body_bn,
                                  link=link, dedupe_key=f"rem:{r.dedupe_key}")
        db.commit()   # committed in its own transaction BEFORE any SMS is attempted
    except Exception:
        db.rollback()
        log.exception("Failed to create in-app notification for reminder %s", r.dedupe_key)
    try:
        deliver(db, r)
        db.commit()
    except Exception:
        db.rollback()
        log.exception("SMS delivery failed for reminder %s", r.dedupe_key)
    return True


def _recipients(db: Session, people: list[Person], today: date, now: datetime) -> dict:
    """alert_recipients() for everyone at once (same rules, two queries instead of two per person)."""
    by_id = {p.id: p for p in people}
    out = {p.id: ([Recipient(p, "first")] if age_years(p.dob, today) >= ADULT_AGE else []) for p in people}
    viewers = {}
    rows = db.scalars(select(Permission).where(Permission.alert_role.in_(("first", "escalation")),
                                               Permission.owner_id.in_(list(by_id)))
                      .order_by(case((Permission.alert_role == "first", 0), else_=1), Permission.created_at)).all()
    need = {r.viewer_id for r in rows} - by_id.keys()
    if need:
        viewers = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_(need)))}
    for perm in rows:
        owner, viewer = by_id.get(perm.owner_id), by_id.get(perm.viewer_id) or viewers.get(perm.viewer_id)
        if owner and viewer and permission_valid(perm, owner, today, now):
            out[owner.id].append(Recipient(viewer, perm.alert_role))
    return out


LOCK_ID = 7_210_003  # one reminder cycle at a time across every API process on the same database


def run_cycle(db: Session) -> int:
    """One pass, holding a database lock so two API processes never run it at once. Returns messages sent."""
    # The lock lives on its own connection: the cycle commits per message, which hands the session's connection back.
    with db.get_bind().connect() as lock:
        if not lock.execute(text("select pg_try_advisory_lock(:k)"), {"k": LOCK_ID}).scalar():
            return 0
        try:
            from app.services import campaigns   # campaigns imports this module
            sent = _cycle(db) + campaigns.run_all(db, clock.today(db), clock.now(db))
            if sent:
                audit(db, "system:reminder-job", f"reminders.cycle:{sent}")  # the job reads schedules, writes messages
            return sent
        finally:
            lock.execute(text("select pg_advisory_unlock(:k)"), {"k": LOCK_ID})
            lock.commit()


def _cycle(db: Session) -> int:
    now, today = clock.now(db), clock.today(db)
    people = db.scalars(select(Person).where(Person.status == "active")).all()
    recipients = _recipients(db, people, today, now)
    people = [p for p in people if recipients[p.id]]
    if not people:
        return 0
    places = {c.person_id: c.facility_id for c in db.scalars(select(Course).where(
        Course.person_id.in_([p.id for p in people]), Course.type == "rabies_pep", Course.active).order_by(Course.start_date))}
    clinic_names = dict(db.execute(select(Clinic.id, Clinic.name)).all())
    sent = 0
    start_h, end_h = (int(x) for x in get_settings().reminder_hours.split("-"))
    daytime = start_h <= now.astimezone(clock.DHAKA).hour < end_h   # no "due tomorrow" SMS at midnight
    schedules = schedules_for(db, people, today)
    for p in people:
        s = schedules[p.id]
        first = [r.person for r in recipients[p.id] if r.role == "first"]
        escal = [r.person for r in recipients[p.id] if r.role == "escalation"]
        for d in s.doses:
            if d.given or d.due_date is None or d.status in ("upcoming", "missed"):
                continue
            rabies = d.vaccine_code == "RABIES"
            place = clinic_names.get(places.get(p.id)) if rabies else clinic_names.get(p.clinic_id)
            days_left = (d.due_date - today).days
            kinds = {3: "pre3", 1: "pre1", 0: "due" if rabies else None}.get(days_left)
            if kinds and daytime:
                sent += sum(_queue(db, kinds, p, to, d, place, None, now) for to in first)
            if d.status != "overdue":
                continue
            missed_at = _day_start(d.due_date + timedelta(days=d.due_window_days + 1))
            if now - missed_at > ESCALATION_LOOKBACK:
                continue
            sent += sum(_queue(db, "missed", p, to, d, place, None, now) for to in first)
            if now >= missed_at + timedelta(hours=d.escalate_after_hours):
                helper = first[0] if first else None
                sent += sum(_queue(db, "escalation", p, to, d, place, helper, now) for to in escal if to.id not in {f.id for f in first})
    return sent


# ---------- messages started by clinic staff ----------

def contacts_for(db: Session, people: list[Person], today: date, now: datetime) -> dict:
    """Who a clinic message about each record goes to: the record's "first" recipients; if nobody is linked (most
    ward patients), the phone on the record itself (the guardian's for a child). One batch for the whole list."""
    rec = _recipients(db, people, today, now)
    out = {}
    for p in people:
        firsts = [r.person for r in rec[p.id] if r.role == "first"]
        out[p.id] = firsts or ([p] if p.phone_enc else [])
    return out


def contacts(db: Session, p: Person) -> list[Person]:
    return contacts_for(db, [p], clock.today(db), clock.now(db))[p.id]


def send_nudge(db: Session, p: Person, d, clinic_name: str, to_list: list[Person], today: date, now: datetime) -> int:
    """FR-CLN-03: an overdue reminder sent by clinic staff. At most one per dose per recipient per day."""
    v = vaccine_name(d.vaccine_code)
    en = f"Tika Tracker: {_first(p.name_en)}'s {v.en} dose {d.dose_no} is overdue. Please come to {clinic_name}."
    bn = f"টিকা ট্র্যাকার: {_first(p.name_bn)}-এর {v.bn} {_bn(d.dose_no)} নম্বর ডোজ বাকি। অনুগ্রহ করে {clinic_name}-এ আসুন।"
    sent = 0
    for to in to_list:
        sent += send_once(db, Reminder(person_id=p.id, recipient_id=to.id, channel="sms", kind="clinic_nudge",
                                       vaccine_code=d.vaccine_code, dose_no=d.dose_no, due_date=d.due_date, send_at=now,
                                       body_en=en, body_bn=bn, dedupe_key=f"clinic_nudge:{p.id}:{d.vaccine_code}:{d.dose_no}:{today}:{to.id}"))
    return sent


def send_confirmed(db: Session, p: Person, code: str, dose_no: int, on: date, clinic_name: str) -> int:
    v = vaccine_name(code)
    if v.en == code:   # not in the schedule rules: a catalogue vaccine given by the clinic
        from app.models import Vaccine
        cat = db.get(Vaccine, code)
        if cat:
            v = LocalisedName(en=cat.name_en, bn=cat.name_bn)
    en = f"Tika Tracker: {_first(p.name_en)}'s {v.en} dose {dose_no} was given at {clinic_name} and is saved to the record."
    bn = f"টিকা ট্র্যাকার: {_first(p.name_bn)}-এর {v.bn} {_bn(dose_no)} নম্বর ডোজ {clinic_name}-এ দেওয়া হয়েছে এবং রেকর্ডে সংরক্ষিত।"
    now = clock.now(db)
    return sum(send_once(db, Reminder(person_id=p.id, recipient_id=to.id, channel="sms", kind="confirmed", vaccine_code=code,
                                      dose_no=dose_no, due_date=on, send_at=now, body_en=en, body_bn=bn,
                                      dedupe_key=f"confirmed:{p.id}:{code}:{dose_no}:{on}:{to.id}"))
               for to in contacts(db, p))


def send_handoff_answer(db: Session, p: Person | None, to_list: list[Person], handoff_id, answer: str, clinic_name: str) -> int:
    """The answer goes only to the people the caller chose (the asker), never to everyone linked to the record."""
    en = f"Tika Tracker: a health worker at {clinic_name} answered your question: {answer}"
    bn = f"টিকা ট্র্যাকার: {clinic_name}-এর একজন স্বাস্থ্যকর্মী আপনার প্রশ্নের উত্তর দিয়েছেন: {answer}"
    now = clock.now(db)
    return sum(send_once(db, Reminder(person_id=(p or to).id, recipient_id=to.id, channel="sms", kind="handoff_answer",
                                      send_at=now, body_en=en, body_bn=bn, dedupe_key=f"handoff_answer:{handoff_id}:{to.id}"))
               for to in to_list)


def send_travel_nudge(db: Session, p: Person, group_id: str, group_label: str, deadline: date, agency_name: str,
                      to_list: list[Person], today: date, now: datetime) -> int:
    """Agency staff remind a pilgrim who is not ready for travel. At most one per pilgrim per group per recipient per day."""
    v = vaccine_name("MEN_ACWY")
    en = (f"Tika Tracker: {_first(p.name_en)} needs the {v.en} vaccine for {group_label} by {deadline.strftime('%d %b %Y')}. "
          f"Please visit a vaccine centre. ({agency_name})")
    bn = (f"টিকা ট্র্যাকার: {group_label}-এর জন্য {_first(p.name_bn)}-এর {v.bn} টিকা {_bn(deadline.strftime('%d/%m/%Y'))}-এর মধ্যে "
          f"প্রয়োজন। অনুগ্রহ করে টিকাকেন্দ্রে যান। ({agency_name})")
    return sum(send_once(db, Reminder(person_id=p.id, recipient_id=to.id, channel="sms", kind="travel_nudge",
                                      vaccine_code="MEN_ACWY", due_date=deadline, send_at=now, body_en=en, body_bn=bn,
                                      dedupe_key=f"travel_nudge:{p.id}:{group_id}:{today}:{to.id}"))
               for to in to_list)
