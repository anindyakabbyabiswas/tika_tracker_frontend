"""Consent (FR-REG-05, NFR-PRV-01): list, grant and withdraw. Only the person, or whoever manages their record."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_role
from app.models import Consent, Person
from app.routers.persons import TikaIdPath
from app.schemas.registration import ConsentIn, ConsentOut
from app.services.records import NOT_FOUND, load_person
from app.services.registration import grant_consent, withdraw_consent
from app.services.rosters import grantee_names

router = APIRouter(tags=["consent"])


def _out(c: Consent, names: dict[str, str] | None = None) -> ConsentOut:
    return ConsentOut(id=str(c.id), scope=c.scope, granted_to=c.granted_to, grantee_name=(names or {}).get(c.granted_to),
                      granted_at=c.granted_at.isoformat(),
                      withdrawn_at=c.withdrawn_at.isoformat() if c.withdrawn_at else None)


@router.get("/persons/{tika_id}/consents", response_model=list[ConsentOut])
def list_consents(tika_id: str = TikaIdPath, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    person, _ = load_person(db, actor, tika_id, "consent.read", need_manage=True)
    rows = db.scalars(select(Consent).where(Consent.person_id == person.id).order_by(Consent.granted_at)).all()
    names = grantee_names(db, [c.granted_to for c in rows])
    return [_out(c, names) for c in rows]


@router.post("/consents", response_model=ConsentOut, status_code=201)
def grant(body: ConsentIn, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    person, _ = load_person(db, actor, body.tika_id, "consent.grant", need_manage=True)
    c = grant_consent(db, person, body.scope, body.granted_to)
    audit(db, actor.label, "consent.grant", person.tika_id, actor.ip)
    db.commit()
    db.refresh(c)
    return _out(c)


@router.delete("/consents/{consent_id}", status_code=204)
def withdraw(consent_id: uuid.UUID, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    c = db.get(Consent, consent_id)
    if c is None or c.withdrawn_at is not None:
        raise HTTPException(404, NOT_FOUND)  # same answer as a consent on someone else's record
    record = db.get(Person, c.person_id)
    load_person(db, actor, record.tika_id, "consent.withdraw", need_manage=True)
    withdraw_consent(db, actor, c, record)
