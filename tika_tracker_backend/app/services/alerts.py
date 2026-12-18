"""Who receives reminders for a person (FR-REM-03). Reused by the reminder job.
  - a minor: the managing parent(s) with alert_role "first"; "escalation" relatives only when a dose is missed;
  - an adult: the person themself, plus any caregiver with alert_role "first"; "escalation" relatives when missed.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.models import Permission, Person
from app.services.permissions import ADULT_AGE, age_years, permission_valid


@dataclass(frozen=True)
class Recipient:
    person: Person
    role: str  # first | escalation


def alert_recipients(db: Session, person: Person, today: date, now: datetime) -> list[Recipient]:
    out: list[Recipient] = []
    if age_years(person.dob, today) >= ADULT_AGE:
        out.append(Recipient(person, "first"))
    rows = db.execute(select(Permission, Person).join(Person, Person.id == Permission.viewer_id)
                      .where(Permission.owner_id == person.id, Permission.alert_role.in_(("first", "escalation")))
                      .order_by(case((Permission.alert_role == "first", 0), else_=1), Permission.created_at)).all()
    for perm, viewer in rows:
        if permission_valid(perm, person, today, now):
            out.append(Recipient(viewer, perm.alert_role))
    return out
