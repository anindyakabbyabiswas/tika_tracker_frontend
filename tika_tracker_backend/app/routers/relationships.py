"""Family links (FR-FAM-01/03): link an existing record, invite an adult by phone, answer link requests.
A link is never made on one side's word: the record's owner (or a child's manager) must accept."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_role
from app.models import Person
from app.schemas.common import LocalisedName
from app.schemas.registration import LinkIn, LinkOut, LinkRequestOut
from app.services.registration import account_person_by_phone, answer_request, pending_requests_for, request_link

router = APIRouter(prefix="/relationships", tags=["family links"])

# Same answer whether or not the target exists, so the endpoint cannot be used to look people up.
_SENT = "Request sent. They will see it next time they open Tika Tracker."


@router.post("", response_model=LinkOut)
def create_link(body: LinkIn, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    if body.tika_id:
        target = db.scalar(select(Person).where(Person.tika_id == body.tika_id))
    else:
        target = account_person_by_phone(db, body.phone)
    status = request_link(db, actor, target, body.relation) if target is not None else "pending"
    if status == "already_linked":
        return LinkOut(status=status, message="This person is already in your family.")
    # A phone invite answers "invited" whether or not the number is registered, so it reveals nothing.
    # Demo: the invite SMS goes to the on-screen SMS log once reminders are wired (step 7).
    return LinkOut(status="invited" if body.phone else "pending", message=_SENT)


@router.get("/requests", response_model=list[LinkRequestOut])
def list_requests(actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    rows = pending_requests_for(db, actor)
    for _, _, rec in rows:
        audit(db, actor.label, "link.requests.read", rec.tika_id, actor.ip)
    db.commit()
    return [LinkRequestOut(id=str(perm.id), from_name=LocalisedName(en=req.name_en, bn=req.name_bn),
                           for_tika_id=rec.tika_id, level=perm.level, relation=perm.requested_relation)
            for perm, req, rec in rows]


@router.post("/requests/{request_id}/accept", status_code=204)
def accept(request_id: uuid.UUID, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    answer_request(db, actor, request_id, True)


@router.post("/requests/{request_id}/decline", status_code=204)
def decline(request_id: uuid.UUID, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    answer_request(db, actor, request_id, False)
