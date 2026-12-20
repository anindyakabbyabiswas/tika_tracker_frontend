"""Catalogue review (FR-CAT-01 review step, FR-CAT-03, FR-CAT-04). The content reviewer (a doctor) approves or
returns each draft vaccine; nothing is shown to families or clinics until approved. A vaccine can only be approved
when it states facts and cites at least one source. Archive never deletes (FR-CAT-03). Every decision keeps the
before and after values in `catalogue_change` and is audited."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_admin
from app.models import CatalogueChange, Source, Vaccine, VaccineAntigen, VaccineSource
from app.schemas.common import LocalisedName

router = APIRouter(prefix="/admin/catalogue", tags=["admin-catalogue"])
reviewer = require_admin("content_reviewer")
RECHECK_DAYS = 365   # FR-CAT-05: default re-check period
FACT_FIELDS = ("purpose_en", "recommended_age_en", "contraindications_en", "precautions_en", "common_side_effects_en")


class ReviewRow(BaseModel):
    code: str
    name: LocalisedName
    category: str
    status: Literal["draft", "approved", "archived"]
    has_facts: bool
    sources: int
    oldest_source_check: date | None
    recheck_due: bool
    reviewed_at: str | None
    can_approve: bool


class ReviewListOut(BaseModel):
    rows: list[ReviewRow]
    drafts: int
    approved: int
    archived: int
    recheck_due: int


class ChangeRow(BaseModel):
    action: str
    before_status: str | None
    after_status: str | None
    reason: str | None
    decided_at: str | None


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ApproveIn(BaseModel):
    note: str | None = Field(None, max_length=500)


def _facts(v: Vaccine) -> bool:
    return any(getattr(v, f) for f in FACT_FIELDS)


def _row(v: Vaccine, n_sources: int, oldest: date | None, today: date) -> ReviewRow:
    due = bool(v.status == "approved" and (oldest is None or oldest < today - timedelta(days=RECHECK_DAYS)))
    return ReviewRow(code=v.code, name=LocalisedName(en=v.name_en, bn=v.name_bn), category=v.category, status=v.status,
                     has_facts=_facts(v), sources=n_sources, oldest_source_check=oldest, recheck_due=due,
                     reviewed_at=v.reviewed_at.isoformat() if v.reviewed_at else None,
                     can_approve=_facts(v) and n_sources > 0 and v.status != "approved")


@router.get("/vaccines", response_model=ReviewListOut)
def review_list(actor: Actor = Depends(reviewer), db: Session = Depends(get_db)):
    today = clock.today(db)
    vaccines = db.scalars(select(Vaccine).where(Vaccine.active.is_(True)).order_by(Vaccine.name_en)).all()
    counts = {code: (n, oldest) for code, n, oldest in db.execute(
        select(VaccineSource.vaccine_code, func.count(func.distinct(VaccineSource.source_id)),
               func.min(func.coalesce(Source.checked_on, Source.published_on)))
        .join(Source, Source.id == VaccineSource.source_id).group_by(VaccineSource.vaccine_code))}
    rows = [_row(v, *counts.get(v.code, (0, None)), today) for v in vaccines]
    return ReviewListOut(rows=rows, drafts=sum(r.status == "draft" for r in rows),
                         approved=sum(r.status == "approved" for r in rows), archived=sum(r.status == "archived" for r in rows),
                         recheck_due=sum(r.recheck_due for r in rows))


@router.get("/vaccines/{code}/history", response_model=list[ChangeRow])
def history(code: str, actor: Actor = Depends(reviewer), db: Session = Depends(get_db)):
    rows = db.scalars(select(CatalogueChange).where(CatalogueChange.entity == "vaccine", CatalogueChange.entity_id == code)
                      .order_by(CatalogueChange.created_at.desc())).all()
    return [ChangeRow(action=(c.after or {}).get("action", c.status), before_status=(c.before or {}).get("status"),
                      after_status=(c.after or {}).get("status"), reason=c.reason,
                      decided_at=c.decided_at.isoformat() if c.decided_at else None) for c in rows]


def _decide(db: Session, actor: Actor, v: Vaccine, action: str, new_status: str, reason: str | None) -> None:
    before = {"status": v.status}
    v.status = new_status
    now = clock.now(db)
    if action == "approve":
        v.reviewed_by, v.reviewed_at, v.last_checked = actor.account.id, now, now.date()
    db.add(CatalogueChange(entity="vaccine", entity_id=v.code, before=before, after={"status": new_status, "action": action},
                           status="returned" if action == "return" else "approved", drafted_by=actor.account.id,
                           reviewed_by=actor.account.id, reason=reason, decided_at=now))
    audit(db, actor.label, f"catalogue.{action}", f"vaccine:{v.code}", actor.ip)
    db.commit()


def _get(db: Session, code: str) -> Vaccine:
    v = db.get(Vaccine, code)
    if v is None or not v.active:
        raise HTTPException(404, "Vaccine not found")
    return v


@router.post("/vaccines/{code}/approve", response_model=ReviewRow)
def approve(code: str, body: ApproveIn, actor: Actor = Depends(reviewer), db: Session = Depends(get_db)):
    """Approve for families and clinics. Needs stated facts and at least one cited source (CLAUDE.md catalogue rule)."""
    v = _get(db, code)
    if v.status == "approved":
        raise HTTPException(409, "Already approved")
    n = db.scalar(select(func.count(func.distinct(VaccineSource.source_id))).where(VaccineSource.vaccine_code == code)) or 0
    if not _facts(v):
        raise HTTPException(409, "This entry has no medical facts yet: it cannot be approved")
    if n == 0:
        raise HTTPException(409, "This entry cites no source: it cannot be approved")
    _decide(db, actor, v, "approve", "approved", body.note)
    return _row(v, n, None, clock.today(db))


@router.post("/vaccines/{code}/return", response_model=ReviewRow)
def return_draft(code: str, body: ReasonIn, actor: Actor = Depends(reviewer), db: Session = Depends(get_db)):
    """Send a draft back to the editor with a reason; it stays hidden. An approved entry returned goes back to draft."""
    v = _get(db, code)
    if v.status == "archived":
        raise HTTPException(409, "Archived entries are not reviewed")
    _decide(db, actor, v, "return", "draft", body.reason.strip())
    return _row(v, 0, None, clock.today(db))


@router.post("/vaccines/{code}/archive", response_model=ReviewRow)
def archive(code: str, body: ReasonIn, actor: Actor = Depends(reviewer), db: Session = Depends(get_db)):
    """FR-CAT-03: archived, never deleted. Doses, offers and plans keep pointing at it; it leaves search."""
    v = _get(db, code)
    if v.status == "archived":
        raise HTTPException(409, "Already archived")
    _decide(db, actor, v, "archive", "archived", body.reason.strip())
    return _row(v, 0, None, clock.today(db))
