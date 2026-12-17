"""Append-only audit of every health-record read and write (NFR-SEC-04).
The table itself rejects UPDATE and DELETE through a trigger."""
from sqlalchemy.orm import Session

from app.models import AuditLog


def audit(db: Session, actor: str, action: str, target: str | None = None, ip: str | None = None) -> None:
    db.add(AuditLog(actor=actor, action=action, target=target, ip=ip))
