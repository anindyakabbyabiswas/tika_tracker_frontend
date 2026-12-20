"""In-app notifications (SRS 3.15, FR-NTF-01/02). Written inside the caller's DB transaction before any SMS is
tried, so an SMS failure never prevents the notification. Deduplicated by `dedupe_key`: a repeated job creates
nothing new. Call `notify_account(db, account, ...)` and the caller commits."""
from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Notification, Person


def notify_account(db: Session, account: Account, *, kind: str,
                   title_en: str, title_bn: str, body_en: str, body_bn: str,
                   dedupe_key: str, link: str | None = None, person: Person | None = None) -> Notification | None:
    """Create one notification unless an identical dedupe_key already exists. Returns the row created, or None when
    it was a duplicate. The caller commits."""
    existing = db.scalar(select(Notification).where(Notification.dedupe_key == dedupe_key))
    if existing is not None:
        return None
    n = Notification(account_id=account.id, person_id=person.id if person else None, kind=kind,
                     title_en=title_en, title_bn=title_bn, body_en=body_en, body_bn=body_bn,
                     link=link, dedupe_key=dedupe_key)
    try:
        db.add(n); db.flush()
        return n
    except IntegrityError:
        # A concurrent writer won the race. Not an error.
        db.rollback()
        return None


def notify_person_accounts(db: Session, person: Person, **kw) -> int:
    """Notify every account that can see this person (owner + anyone the owner's app session uses).
    For now that is only the account whose person_id matches; later this will fan out to managers/viewers."""
    rows = db.scalars(select(Account).where(Account.person_id == person.id)).all()
    count = 0
    for acc in rows:
        if notify_account(db, acc, person=person, **kw):
            count += 1
    return count
