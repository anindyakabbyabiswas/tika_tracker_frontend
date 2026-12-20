"""Personal vaccination plan (SRS 3.15, FR-MYV-02/03). Only chosen statuses are stored here; computed statuses
(recommended, due, overdue, series complete) come from the rules engine on top of doses, so a user can never mark
themselves "up to date"."""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_role
from app.models import Person, Vaccine, VaccinePlan
from app.schemas.catalogue import PlanIn, PlanItemOut, PlanOut
from app.schemas.common import LocalisedName
from app.services.permissions import access_for


router = APIRouter(tags=["vaccine-plan"])


def _person(db: Session, actor: Actor, tika_id: str) -> Person:
    p = db.scalar(select(Person).where(Person.tika_id == tika_id))
    if p is None:
        raise HTTPException(404, "Person not found")
    acc = access_for(db, actor, p)
    if acc.level not in ("self", "manage"):   # view-only cannot change the plan; clinics never change it here
        raise HTTPException(404, "Person not found")
    return p


@router.get("/persons/{tika_id}/vaccine-plan", response_model=PlanOut)
def read_plan(tika_id: str, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    p = _person(db, actor, tika_id)
    rows = db.scalars(select(VaccinePlan).where(VaccinePlan.person_id == p.id)).all()
    vaccines = {v.code: v for v in db.scalars(select(Vaccine).where(Vaccine.code.in_([r.vaccine_code for r in rows]))).all()}
    items = [PlanItemOut(vaccine_code=r.vaccine_code,
                         vaccine=LocalisedName(en=vaccines[r.vaccine_code].name_en, bn=vaccines[r.vaccine_code].name_bn)
                                 if r.vaccine_code in vaccines else LocalisedName(en=r.vaccine_code, bn=r.vaccine_code),
                         status=r.status, note=r.note, updated_at=r.updated_at) for r in rows]
    audit(db, actor.label, "plan.read", tika_id, actor.ip)
    db.commit()
    return PlanOut(tika_id=tika_id, items=items)


@router.put("/persons/{tika_id}/vaccine-plan/{code}", response_model=PlanItemOut)
def set_plan(tika_id: str, code: str, body: PlanIn,
             actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    """FR-MYV-02: set or update the chosen status for one vaccine. Users cannot set 'contraindicated' themselves; that
    comes from a clinic. The response is the saved row."""
    if body.status == "contraindicated":
        raise HTTPException(403, "Only a clinic can mark a vaccine contraindicated")
    p = _person(db, actor, tika_id)
    v = db.get(Vaccine, code)
    if v is None or not v.active or v.status != "approved":
        raise HTTPException(404, "Vaccine not found in the catalogue")
    row = db.scalar(select(VaccinePlan).where(VaccinePlan.person_id == p.id, VaccinePlan.vaccine_code == code))
    if row is None:
        row = VaccinePlan(person_id=p.id, vaccine_code=code, status=body.status, set_by=actor.account.id, note=body.note)
        db.add(row)
    else:
        row.status = body.status
        row.note = body.note
        row.set_by = actor.account.id
    audit(db, actor.label, f"plan.set.{body.status}", f"{tika_id}:{code}", actor.ip)
    db.commit()
    db.refresh(row)
    return PlanItemOut(vaccine_code=code, vaccine=LocalisedName(en=v.name_en, bn=v.name_bn),
                       status=row.status, note=row.note, updated_at=row.updated_at)


@router.delete("/persons/{tika_id}/vaccine-plan/{code}", status_code=204)
def remove_plan(tika_id: str, code: str,
                actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    p = _person(db, actor, tika_id)
    row = db.scalar(select(VaccinePlan).where(VaccinePlan.person_id == p.id, VaccinePlan.vaccine_code == code))
    if row is not None:
        db.delete(row)
        audit(db, actor.label, "plan.remove", f"{tika_id}:{code}", actor.ip)
        db.commit()
    return Response(status_code=204)
