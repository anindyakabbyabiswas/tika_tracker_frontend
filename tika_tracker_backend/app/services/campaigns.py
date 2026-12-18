"""Campaign alerts (FR-NEW-02). A campaign names a vaccine, an age band, an area and dates. Everyone active in that area
whose age falls in the band on any campaign day is flagged; whoever gets that person's alerts (the "first" recipients,
or the phone on the record when nobody is linked) gets one Bangla + English SMS per batch, listing everyone they look
after. Runs when the campaign is created and again in every reminder cycle, so people registered later are flagged too.
SMS go out only in reminder hours. Payment never limits this: nothing here reads plan state."""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

import logging

from sqlalchemy import and_, literal, select, update
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.config import get_settings
from app.models import Campaign, CampaignFlag, Person, Reminder
from app.services.reminders import _bn, _first, contacts_for, send_once

MAX_NAMES = 3
log = logging.getLogger("tika.campaigns")


def daytime(now: datetime) -> bool:
    start_h, end_h = (int(x) for x in get_settings().reminder_hours.split("-"))
    return start_h <= now.astimezone(clock.DHAKA).hour < end_h


def eligible(area: str, age_min_days: int, age_max_days: int, sex: str | None, start: date, end: date):
    """Condition for people in the band on at least one campaign day: age <= max at the start, age >= min at the end."""
    cond = [Person.status == "active", Person.area == area,
            Person.dob >= start - timedelta(days=age_max_days), Person.dob <= end - timedelta(days=age_min_days)]
    if sex:
        cond.append(Person.sex == sex)
    return and_(*cond)


def preview(db: Session, area: str, age_min_days: int, age_max_days: int, sex: str | None, start: date, end: date) -> tuple[int, int]:
    """(people eligible, of whom someone can be texted). Counts only: the admin never sees who."""
    people = db.scalars(select(Person).where(eligible(area, age_min_days, age_max_days, sex, start, end))).all()
    to = contacts_for(db, list(people), clock.today(db), clock.now(db))
    return len(people), sum(1 for p in people if any(x.phone_enc for x in to[p.id]))


def live(c: Campaign, today: date) -> bool:
    return c.cancelled_at is None and today <= c.end_date


def flag(db: Session, c: Campaign) -> int:
    """Flag everyone eligible who is not flagged yet (one INSERT ... SELECT)."""
    rows = select(literal(c.id, type_=UUID(as_uuid=True)), Person.id).where(
        eligible(c.area, c.age_min_days, c.age_max_days, c.sex, c.start_date, c.end_date))
    res = db.execute(insert(CampaignFlag).from_select(["campaign_id", "person_id"], rows)
                     .on_conflict_do_nothing(index_elements=["campaign_id", "person_id"]))
    return res.rowcount or 0


def texts(c: Campaign, people: list[Person]) -> tuple[str, str]:
    en_names = ", ".join(_first(p.name_en) for p in people[:MAX_NAMES]) + (f" +{len(people) - MAX_NAMES}" if len(people) > MAX_NAMES else "")
    bn_names = ", ".join(_first(p.name_bn) for p in people[:MAX_NAMES]) + (f" +{_bn(len(people) - MAX_NAMES)}" if len(people) > MAX_NAMES else "")
    en = (f"Tika Tracker: {c.title_en}, {c.start_date.strftime('%d %b')} to {c.end_date.strftime('%d %b')}, for {en_names}. "
          "Please visit your nearest vaccination centre.")
    bn = (f"টিকা ট্র্যাকার: {c.title_bn}, {_bn(c.start_date.strftime('%d/%m'))} থেকে {_bn(c.end_date.strftime('%d/%m'))}, "
          f"{bn_names}-এর জন্য। নিকটস্থ টিকাকেন্দ্রে যান।")
    return en, bn


def notify(db: Session, c: Campaign, today: date, now: datetime) -> tuple[int, int]:
    """Send to the recipients of every flagged person not yet notified. Returns (SMS sent, people notified).
    People nobody can be texted about stay un-notified, so a relative linked later still gets the alert.
    Claim first, then send: one UPDATE marks exactly the people this pass will text, and only while the campaign is
    not cancelled, so a create running beside the reminder job, or a cancel in between, never causes a duplicate or
    a message after the cancel."""
    pending = db.scalars(select(Person).join(CampaignFlag, CampaignFlag.person_id == Person.id)
                         .where(CampaignFlag.campaign_id == c.id, CampaignFlag.notified_at.is_(None),
                                Person.status == "active")).all()
    if not pending:
        return 0, 0
    to = contacts_for(db, list(pending), today, now)
    reachable = [p.id for p in pending if any(r.phone_enc for r in to[p.id])]
    if not reachable:
        return 0, 0
    still_live = select(Campaign.id).where(Campaign.id == c.id, Campaign.cancelled_at.is_(None)).exists()
    claimed = set(db.scalars(update(CampaignFlag).where(CampaignFlag.campaign_id == c.id, CampaignFlag.notified_at.is_(None),
                                                       CampaignFlag.person_id.in_(reachable), still_live)
                             .values(notified_at=now).returning(CampaignFlag.person_id)).all())
    db.commit()
    batches: dict[uuid.UUID, list[Person]] = defaultdict(list)
    for p in pending:
        if p.id in claimed:
            for r in to[p.id]:
                if r.phone_enc:
                    batches[r.id].append(p)
    cid, code = c.id, c.vaccine_code
    sent = 0
    for rid, group in batches.items():
        group.sort(key=lambda p: p.dob, reverse=True)     # youngest first
        en, bn = texts(c, group)
        first = min(str(p.id) for p in group)              # a new batch for the same recipient gets a new key
        sent += send_once(db, Reminder(person_id=group[0].id, recipient_id=rid, channel="sms", kind="campaign",
                                       vaccine_code=code, due_date=c.start_date, send_at=now, body_en=en, body_bn=bn,
                                       dedupe_key=f"campaign:{cid}:{rid}:{first}"))
    return sent, len(claimed)


def run(db: Session, c: Campaign, today: date, now: datetime) -> int:
    """Flag, then (in reminder hours) notify. Returns SMS sent. Both steps are audited when they change anything."""
    if not live(c, today):
        return 0
    cid = c.id
    n = flag(db, c)
    if n:
        audit(db, "system:campaigns", f"campaign.flagged:{n}", f"campaign:{cid}")
    db.commit()
    if not daytime(now):
        return 0
    sent, people = notify(db, c, today, now)
    if people:
        audit(db, "system:campaigns", f"campaign.notified:{people}:sms:{sent}", f"campaign:{cid}")
        db.commit()
    return sent


def run_all(db: Session, today: date, now: datetime) -> int:
    """Every live campaign; one that fails is logged and skipped, never blocking the others."""
    live_ids = db.scalars(select(Campaign.id).where(Campaign.cancelled_at.is_(None), Campaign.end_date >= today)).all()
    sent = 0
    for cid in live_ids:
        try:
            sent += run(db, db.get(Campaign, cid), today, now)
        except Exception:
            db.rollback()
            log.exception("campaign %s failed in this cycle", cid)
    return sent
