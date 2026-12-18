"""Campaign creation (FR-NEW-02), for the content reviewer (the doctor role) and the super admin. The admin picks a
vaccine from the rules file, an area, an age band and dates; sees how many people are eligible (counts only); creates
the campaign, which flags everyone eligible and texts whoever manages them. Every create and cancel is audited."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_admin
from app.models import Campaign, CampaignFlag, Person
from app.rules.engine import load_rules
from app.schemas.campaign import (AreaOut, CampaignCreatedOut, CampaignIn, CampaignOut, CancelIn, PreviewIn, PreviewOut)
from app.schemas.common import LocalisedName
from app.services import campaigns
from app.services.schedule import vaccine_name

router = APIRouter(prefix="/admin/campaigns", tags=["admin"])
campaigner = require_admin("content_reviewer")


def _areas(db: Session) -> dict[str, int]:
    return dict(db.execute(select(Person.area, func.count()).where(Person.status == "active", Person.area.is_not(None))
                           .group_by(Person.area).order_by(Person.area)).all())


def _check_area(db: Session, area: str) -> None:
    if area not in _areas(db):
        raise HTTPException(422, "Choose an area from the list")


def _status(c: Campaign, today) -> str:
    if c.cancelled_at:
        return "cancelled"
    if today > c.end_date:
        return "ended"
    return "running" if today >= c.start_date else "scheduled"


def _out(db: Session, cs: list[Campaign]) -> list[CampaignOut]:
    today = clock.today(db)
    counts = {cid: (n, k) for cid, n, k in db.execute(
        select(CampaignFlag.campaign_id, func.count(), func.count(CampaignFlag.notified_at))
        .where(CampaignFlag.campaign_id.in_([c.id for c in cs])).group_by(CampaignFlag.campaign_id)).all()} if cs else {}
    return [CampaignOut(id=str(c.id), vaccine_code=c.vaccine_code, vaccine=vaccine_name(c.vaccine_code),
                        title=LocalisedName(en=c.title_en, bn=c.title_bn), area=c.area, age_min_days=c.age_min_days,
                        age_max_days=c.age_max_days, sex=c.sex, start_date=c.start_date, end_date=c.end_date,
                        status=_status(c, today), flagged=counts.get(c.id, (0, 0))[0], notified=counts.get(c.id, (0, 0))[1],
                        created_at=c.created_at, cancel_reason=c.cancel_reason) for c in cs]


@router.get("/areas", response_model=list[AreaOut])
def areas(actor: Actor = Depends(campaigner), db: Session = Depends(get_db)):
    return [AreaOut(area=a, people=n) for a, n in _areas(db).items()]


@router.post("/preview", response_model=PreviewOut)
def preview(body: PreviewIn, actor: Actor = Depends(campaigner), db: Session = Depends(get_db)):
    _check_area(db, body.area)
    n, reach = campaigns.preview(db, body.area, body.age_min_days, body.age_max_days, body.sex, body.start_date, body.end_date)
    return PreviewOut(eligible=n, reachable=reach)


@router.get("", response_model=list[CampaignOut])
def list_campaigns(actor: Actor = Depends(campaigner), db: Session = Depends(get_db)):
    return _out(db, db.scalars(select(Campaign).order_by(Campaign.start_date.desc(), Campaign.created_at.desc()).limit(100)).all())


@router.post("", response_model=CampaignCreatedOut, status_code=201)
def create(body: CampaignIn, actor: Actor = Depends(campaigner), db: Session = Depends(get_db)):
    """Create, flag everyone eligible and (in reminder hours) send the alerts at once."""
    if body.vaccine_code not in load_rules()["vaccines"]:
        raise HTTPException(422, "Choose a vaccine from the rules file")
    today, now = clock.today(db), clock.now(db)
    if body.start_date < today:
        raise HTTPException(422, "A campaign cannot start in the past")
    _check_area(db, body.area)
    c = Campaign(id=uuid.uuid4(), created_by=actor.account.id, **body.model_dump())
    db.add(c)
    audit(db, actor.label, "campaign.create", f"campaign:{c.id}", actor.ip)
    db.commit()
    sent = campaigns.run(db, c, today, now)
    db.refresh(c)
    out = _out(db, [c])[0]
    return CampaignCreatedOut(**out.model_dump(), sms_sent=sent, queued_for_morning=not campaigns.daytime(now))


@router.post("/{campaign_id}/cancel", response_model=CampaignOut)
def cancel(campaign_id: uuid.UUID, body: CancelIn, actor: Actor = Depends(campaigner), db: Session = Depends(get_db)):
    """No new flags or SMS after this; messages already sent cannot be recalled."""
    c = db.scalar(select(Campaign).where(Campaign.id == campaign_id).with_for_update())
    if c is None:
        raise HTTPException(404, "Not found")
    if c.cancelled_at is not None or clock.today(db) > c.end_date:
        raise HTTPException(409, "This campaign is already cancelled or over")
    c.cancelled_at, c.cancelled_by, c.cancel_reason = clock.now(db), actor.account.id, body.reason
    audit(db, actor.label, "campaign.cancel", f"campaign:{c.id}", actor.ip)
    db.commit()
    return _out(db, [c])[0]
