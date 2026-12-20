"""In-app notifications (SRS 3.15, FR-NTF-01/02). Written inside the caller's DB transaction before any SMS is
tried, so an SMS failure never prevents the notification. Deduplicated by `dedupe_key`: a repeated job creates
nothing new. Call `notify_account(db, account, ...)` and the caller commits."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Notification, Person


def notify_account(db: Session, account: Account, *, kind: str,
                   title_en: str, title_bn: str, body_en: str, body_bn: str,
                   dedupe_key: str, link: str | None = None,
                   person: Person | None = None, person_id: uuid.UUID | None = None) -> Notification | None:
    """Create one notification unless an identical dedupe_key already exists. Uses a savepoint so a race never rolls
    back the caller's transaction. Returns the row created, or None when it was a duplicate. The caller commits."""
    if db.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe_key)) is not None:
        return None
    n = Notification(account_id=account.id, person_id=person.id if person else person_id, kind=kind,
                     title_en=title_en, title_bn=title_bn, body_en=body_en, body_bn=body_bn,
                     link=link, dedupe_key=dedupe_key)
    try:
        with db.begin_nested():
            db.add(n)
            db.flush()
        return n
    except IntegrityError:
        # A concurrent writer won the race. Not an error.
        return None


def notify_recipient_accounts(db: Session, recipient_person_id: uuid.UUID, *, dedupe_key: str,
                              person_id: uuid.UUID | None = None, **kw) -> int:
    """Notify every account whose own record is `recipient_person_id`. Each account gets a distinct dedupe key."""
    rows = db.scalars(select(Account).where(Account.person_id == recipient_person_id)).all()
    count = 0
    for acc in rows:
        key = dedupe_key if len(rows) == 1 else f"{dedupe_key}:{acc.id}"
        if notify_account(db, acc, person_id=person_id, dedupe_key=key, **kw):
            count += 1
    return count


def notify_person_accounts(db: Session, person: Person, **kw) -> int:
    """Notify every account that owns this person record."""
    return notify_recipient_accounts(db, person.id, person_id=person.id, **kw)
