"""Sharing requests in the Family panel (FR-ORG-02, SRS 3.14): what clinics, employers and agencies asked this
account's mobile number to share, and the accept / decline answers."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import Actor, require_role
from app.schemas.common import LocalisedName
from app.schemas.roster import AcceptIn, ShareAnswerOut, ShareChoiceOut, ShareRequestOut
from app.services.rosters import accept, decline, requests_for

router = APIRouter(prefix="/me/share-requests", tags=["sharing requests"])
family = require_role("family")


@router.get("", response_model=list[ShareRequestOut])
def list_requests(actor: Actor = Depends(family), db: Session = Depends(get_db)):
    rows, people = requests_for(db, actor)
    choices = [ShareChoiceOut(tika_id=p.tika_id, name=LocalisedName(en=p.name_en, bn=p.name_bn),
                              is_me=p.id == actor.account.person_id) for p in people]
    return [ShareRequestOut(id=str(m.id), org_name=org.name, org_type=org.type, kind=m.kind, name_given=m.display_name,
                            group_label=g.label if g else None, departs=g.departs if g else None, created_at=m.created_at,
                            choices=choices) for m, org, g in rows]


@router.post("/{request_id}/accept", response_model=ShareAnswerOut)
def accept_request(request_id: uuid.UUID, body: AcceptIn, actor: Actor = Depends(family), db: Session = Depends(get_db)):
    m = accept(db, actor, request_id, body.tika_id)
    return ShareAnswerOut(id=str(m.id), status="linked")


@router.post("/{request_id}/decline", response_model=ShareAnswerOut)
def decline_request(request_id: uuid.UUID, actor: Actor = Depends(family), db: Session = Depends(get_db)):
    m = decline(db, actor, request_id)
    return ShareAnswerOut(id=str(m.id), status="declined")
