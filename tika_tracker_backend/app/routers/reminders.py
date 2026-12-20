"""On-screen SMS log (SRS: "every message also goes to the on-screen SMS log") and the demo clock for UC-3."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session, aliased

from app import clock
from app.audit import audit
from app.config import get_settings
from app.db import get_db
from app.deps import Actor, require_role
from app.models import Account, Dose, Notification, Person, Reminder
from app.schemas.common import LocalisedName
from app.schemas.rabies import AdvanceIn, ClockOut, SmsOut
from app.services.permissions import visible_owner_ids
from app.services.registration import my_person
from app.services.reminders import run_cycle

router = APIRouter(tags=["reminders"])


@router.get("/reminders/log", response_model=list[SmsOut])
def sms_log(limit: int = Query(50, ge=1, le=200), actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    """Messages about, or sent to, anyone whose record this person can open. Newest first."""
    me = my_person(db, actor)
    ids = [pid for pid, _ in visible_owner_ids(db, me.id)]
    to, about = aliased(Person), aliased(Person)
    rows = db.execute(select(Reminder, to, about).join(to, to.id == Reminder.recipient_id).join(about, about.id == Reminder.person_id)
                      .where(or_(Reminder.person_id.in_(ids), Reminder.recipient_id == me.id))
                      .order_by(Reminder.send_at.desc(), Reminder.created_at.desc()).limit(limit)).all()
    audit(db, actor.label, "reminders.log", me.tika_id, actor.ip)
    db.commit()
    return [SmsOut(id=str(r.id), kind=r.kind, to_name=LocalisedName(en=t.name_en, bn=t.name_bn),
                   about_name=LocalisedName(en=a.name_en, bn=a.name_bn), body_en=r.body_en, body_bn=r.body_bn,
                   send_at=r.send_at, status=r.status, channel=r.channel) for r, t, a in rows]


def _demo_only() -> None:
    if not get_settings().demo_mode:
        raise HTTPException(404, "Not found")


def _clock_out(db: Session, sent: int = 0) -> ClockOut:
    return ClockOut(now=clock.now(db), today=clock.today(db), offset_minutes=clock.offset_minutes(db), sent=sent)


@router.get("/demo/clock", response_model=ClockOut, dependencies=[Depends(_demo_only)])
def get_clock(_: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    return _clock_out(db)


@router.post("/demo/advance-clock", response_model=ClockOut, dependencies=[Depends(_demo_only)])
def advance_clock(body: AdvanceIn, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    """Moves the shared demo clock forward, then runs the reminder cycle at once so the SMS log updates."""
    clock.advance(db, body.minutes)
    audit(db, actor.label, f"demo.clock_advance:{body.minutes}", None, actor.ip)
    sent = run_cycle(db)
    db.commit()
    return _clock_out(db, sent)


@router.post("/demo/reset-clock", response_model=ClockOut, dependencies=[Depends(_demo_only)])
def reset_clock(actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    """Back to real time. Messages "sent" at a fast-forwarded time are removed, so a rehearsal can run again (their
    dedupe keys would otherwise stop the same SMS on stage). Only those: real messages are kept. Doses dated after
    the real today go too: saving a dose refuses future dates, so these were confirmed during the fast-forward (the
    UC-5 rehearsal) and would otherwise stay "given" in the next run."""
    cutoff = datetime.now(timezone.utc) + timedelta(minutes=1)
    future_keys = [f"rem:{k}" for k in db.scalars(select(Reminder.dedupe_key).where(Reminder.send_at > cutoff)).all()]
    if future_keys:
        db.execute(delete(Notification).where(Notification.dedupe_key.in_(future_keys)))
    db.execute(delete(Reminder).where(Reminder.send_at > cutoff))
    future = db.execute(select(Dose.id, Person.tika_id).join(Person, Person.id == Dose.person_id)
                        .where(Dose.date > datetime.now(clock.DHAKA).date())).all()
    for _, tika_id in future:
        audit(db, actor.label, "demo.clock_reset.dose_removed", tika_id, actor.ip)
    if future:
        db.execute(delete(Dose).where(Dose.id.in_([i for i, _ in future])))
    removed = len(future)
    clock.reset(db)
    # A stage locked out by mistyped demo passwords gets its accounts back (FR-ACC-02 lockout, demo accounts only).
    db.execute(update(Account).where(Account.is_demo.is_(True)).values(failed_logins=0, locked_until=None))
    audit(db, actor.label, f"demo.clock_reset:doses_removed={removed}", None, actor.ip)
    db.commit()
    return _clock_out(db)
