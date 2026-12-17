"""Loading a record for a caller: permission check plus audit, in one place, so no endpoint can skip either
(NFR-SEC-03, NFR-SEC-04)."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.deps import Actor
from app.models import Person
from app.services.permissions import Access, access_for

NOT_FOUND = "Record not found or not shared with you"


def load_person(db: Session, actor: Actor, tika_id: str, action: str, need_manage: bool = False) -> tuple[Person, Access]:
    """Same 404 for "does not exist" and "not shared with you", so Tika IDs cannot be probed. Every outcome is audited."""
    person = db.scalar(select(Person).where(Person.tika_id == tika_id))
    access = access_for(db, actor, person) if person else None
    allowed = access is not None and (access.can_manage if need_manage else access.can_view)
    audit(db, actor.label, action if allowed else f"{action}.denied", tika_id, actor.ip)
    db.commit()
    if not allowed:
        raise HTTPException(404, NOT_FOUND)
    return person, access
