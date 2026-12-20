"""In-app notifications for the signed-in account (SRS 3.15, FR-NTF-01). Independent of SMS: a notification is
written before any SMS is tried, so basic alerts work even if the SMS provider is down."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import clock
from app.db import get_db
from app.deps import Actor, current_actor
from app.models import Notification
from app.schemas.catalogue import NotificationOut, NotificationsOut
from app.schemas.common import LocalisedName

router = APIRouter(tags=["notifications"])


def _out(n: Notification) -> NotificationOut:
    return NotificationOut(id=str(n.id), kind=n.kind,
                           title=LocalisedName(en=n.title_en, bn=n.title_bn),
                           body=LocalisedName(en=n.body_en, bn=n.body_bn),
                           link=n.link, person_id=str(n.person_id) if n.person_id else None,
                           read_at=n.read_at, created_at=n.created_at)


@router.get("/notifications", response_model=NotificationsOut)
def list_notifications(actor: Actor = Depends(current_actor), db: Session = Depends(get_db),
                       limit: int = 50):
    acc_id = actor.account.id
    rows = db.scalars(select(Notification).where(Notification.account_id == acc_id)
                      .order_by(Notification.created_at.desc()).limit(min(max(limit, 1), 200))).all()
    unread = db.scalar(select(func.count()).select_from(Notification)
                       .where(Notification.account_id == acc_id, Notification.read_at.is_(None))) or 0
    return NotificationsOut(unread=unread, items=[_out(r) for r in rows])


@router.post("/notifications/read-all")
def mark_all_read(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    now = clock.now(db)
    res = db.execute(update(Notification).where(Notification.account_id == actor.account.id, Notification.read_at.is_(None))
                     .values(read_at=now))
    db.commit()
    return {"marked": res.rowcount or 0}


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: UUID, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if n is None or n.account_id != actor.account.id:
        raise HTTPException(404, "Not found")
    if n.read_at is None:
        n.read_at = clock.now(db)
        db.commit()
    return _out(n)
