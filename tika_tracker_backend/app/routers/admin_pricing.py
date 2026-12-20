"""Admin: reference vaccine prices (SRS 3.15.6, FR-PRC-01..04, FR-PRC-07). Finance officers and the content reviewer
(and the super admin). Observations are append-only: a correction is a new observation and the old one is withdrawn.
Every write is audited. Clinics never reach these routes, so they cannot change reference prices."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_admin
from app.models import PriceObservation, PriceSource, Vaccine, VaccinePriceResearch, VaccineProduct
from app.schemas.common import LocalisedName
from app.schemas.pricing import (PriceObservationIn, PriceObservationOut, PriceReasonIn, PriceSourceOut,
                                 PricingOverviewOut, PricingOverviewRow, ResearchIn, VaccinePricesOut, VerifyIn)
from app.services.pricing import observation_out, research_status, sort_key, sources_by_id

router = APIRouter(prefix="/admin/pricing", tags=["admin pricing"])
pricing_admin = require_admin("finance_officer", "content_reviewer")


def _uuid(value: str, what: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(404, f"{what} not found")


@router.get("", response_model=PricingOverviewOut)
def overview(actor: Actor = Depends(pricing_admin), db: Session = Depends(get_db)):
    """FR-PRC-04: every active catalogue vaccine (drafts included) with its research status and counts."""
    vaccines = db.scalars(select(Vaccine).where(Vaccine.active.is_(True)).order_by(Vaccine.name_en)).all()
    obs = db.scalars(select(PriceObservation)).all()
    research = {r.vaccine_code: r for r in db.scalars(select(VaccinePriceResearch))}
    by_code: dict[str, list[PriceObservation]] = {}
    for o in obs:
        by_code.setdefault(o.vaccine_code, []).append(o)
    rows = []
    for v in vaccines:
        mine = by_code.get(v.code, [])
        live = [o for o in mine if o.verification != "withdrawn"]
        r = research.get(v.code)
        rows.append(PricingOverviewRow(
            vaccine_code=v.code, vaccine=LocalisedName(en=v.name_en, bn=v.name_bn), catalogue_status=v.status,
            research_status=research_status(mine, r), research_note=r.note if r else None,
            observations=len(live), verified=sum(o.verification == "verified" for o in live),
            unverified=sum(o.verification == "unverified" for o in live),
            disputed=sum(o.verification == "disputed" for o in live),
            mapping_to_verify=sum(o.mapping_status == "to_verify" for o in live)))
    with_obs = sum(1 for r in rows if r.observations)
    return PricingOverviewOut(vaccines=len(rows), with_observations=with_obs, without_observations=len(rows) - with_obs,
                              observations=sum(r.observations for r in rows),
                              verified=sum(r.verified for r in rows), rows=rows)


@router.get("/sources", response_model=list[PriceSourceOut])
def sources(actor: Actor = Depends(pricing_admin), db: Session = Depends(get_db)):
    return [PriceSourceOut(id=str(s.id), name=s.name, url=s.url, kind=s.kind)
            for s in db.scalars(select(PriceSource).order_by(PriceSource.name))]


@router.get("/vaccines/{code}", response_model=VaccinePricesOut)
def vaccine_detail(code: str, actor: Actor = Depends(pricing_admin), db: Session = Depends(get_db)):
    """All observations for one vaccine, withdrawn ones included (history is kept)."""
    v = db.get(Vaccine, code)
    if v is None:
        raise HTTPException(404, "Vaccine not found")
    obs = sorted(db.scalars(select(PriceObservation).where(PriceObservation.vaccine_code == code)).all(), key=sort_key)
    r = db.get(VaccinePriceResearch, code)
    srcs = sources_by_id(db, obs)
    return VaccinePricesOut(vaccine_code=code, vaccine=LocalisedName(en=v.name_en, bn=v.name_bn),
                            research_status=research_status(obs, r), research_note=r.note if r else None,
                            observations=[observation_out(o, srcs) for o in obs])


@router.post("/observations", response_model=PriceObservationOut, status_code=201)
def add_observation(body: PriceObservationIn, actor: Actor = Depends(pricing_admin), db: Session = Depends(get_db)):
    """FR-PRC-01: a new observation from one named provider. Starts unverified; never replaces another row."""
    v = db.get(Vaccine, body.vaccine_code)
    if v is None or not v.active:
        raise HTTPException(422, "Unknown vaccine")
    if body.observed_on > clock.today(db):
        raise HTTPException(422, "The observation date cannot be in the future")
    product_id = None
    if body.product_id:
        p = db.get(VaccineProduct, _uuid(body.product_id, "Product"))
        if p is None or p.vaccine_code != v.code:
            raise HTTPException(422, "The product does not belong to this vaccine")
        product_id = p.id
    source_id = None
    if body.price_source_id:
        s = db.get(PriceSource, _uuid(body.price_source_id, "Price source"))
        if s is None:
            raise HTTPException(422, "Unknown price source")
        source_id = s.id
    o = PriceObservation(
        vaccine_code=v.code, product_id=product_id, brand_label=body.brand_label, formulation_note=body.formulation_note,
        mapping_status=body.mapping_status, price_type=body.price_type, currency="BDT",
        price_min_paisa=int(round(body.price_min * 100)), price_max_paisa=int(round(body.price_max * 100)),
        unit=body.unit, pack_size=body.pack_size, includes_admin_fee=body.includes_admin_fee,
        price_source_id=source_id, source_url=body.source_url, source_note=body.source_note,
        observed_on=body.observed_on, availability=body.availability, verification="unverified",
        valid_from=body.valid_from, valid_until=body.valid_until, created_by=actor.account.id)
    db.add(o)
    db.flush()
    audit(db, actor.label, "pricing.observation.add", f"{v.code}:{o.id}", actor.ip)
    db.commit()
    return observation_out(o, sources_by_id(db, [o]))


def _load(db: Session, obs_id: str) -> PriceObservation:
    o = db.scalar(select(PriceObservation).where(PriceObservation.id == _uuid(obs_id, "Observation"))
                  .with_for_update())
    if o is None:
        raise HTTPException(404, "Observation not found")
    return o


@router.post("/observations/{obs_id}/verify", response_model=PriceObservationOut)
def verify(obs_id: str, body: VerifyIn, actor: Actor = Depends(pricing_admin), db: Session = Depends(get_db)):
    """FR-PRC-03: only a single-provider, classified observation can be verified. A pooled range cannot."""
    o = _load(db, obs_id)
    if o.verification == "withdrawn":
        raise HTTPException(409, "A withdrawn observation cannot be verified")
    if o.price_type == "unclassified" or (o.price_source_id is None and o.source_url is None):
        raise HTTPException(409, "This observation has no single named source or price type. Record a new "
                                 "observation from one provider, then verify that one")
    o.verification = "verified"
    o.verified_by = actor.account.id
    o.verified_at = clock.now(db)
    o.verification_note = body.note
    audit(db, actor.label, "pricing.observation.verify", f"{o.vaccine_code}:{o.id}", actor.ip)
    db.commit()
    return observation_out(o, sources_by_id(db, [o]))


def _mark(db: Session, actor: Actor, obs_id: str, status: str, reason: str) -> PriceObservationOut:
    o = _load(db, obs_id)
    if o.verification == "withdrawn":
        raise HTTPException(409, "Already withdrawn")
    o.verification = status
    o.verified_by = actor.account.id
    o.verified_at = clock.now(db)
    o.verification_note = reason
    audit(db, actor.label, f"pricing.observation.{status}", f"{o.vaccine_code}:{o.id}", actor.ip)
    db.commit()
    return observation_out(o, sources_by_id(db, [o]))


@router.post("/observations/{obs_id}/dispute", response_model=PriceObservationOut)
def dispute(obs_id: str, body: PriceReasonIn, actor: Actor = Depends(pricing_admin), db: Session = Depends(get_db)):
    return _mark(db, actor, obs_id, "disputed", body.reason)


@router.post("/observations/{obs_id}/withdraw", response_model=PriceObservationOut)
def withdraw(obs_id: str, body: PriceReasonIn, actor: Actor = Depends(pricing_admin), db: Session = Depends(get_db)):
    """Hidden from families and clinics; kept for history."""
    return _mark(db, actor, obs_id, "withdrawn", body.reason)


@router.put("/vaccines/{code}/research", response_model=VaccinePricesOut)
def set_research(code: str, body: ResearchIn, actor: Actor = Depends(pricing_admin), db: Session = Depends(get_db)):
    """FR-PRC-04: record what research found for a vaccine with no usable observation (e.g. not marketed in BD)."""
    v = db.get(Vaccine, code)
    if v is None:
        raise HTTPException(404, "Vaccine not found")
    r = db.get(VaccinePriceResearch, code)
    if r is None:
        r = VaccinePriceResearch(vaccine_code=code, status=body.status)
        db.add(r)
    r.status = body.status
    r.note = body.note
    r.checked_on = clock.today(db)
    r.updated_by = actor.account.id
    r.updated_at = clock.now(db)
    audit(db, actor.label, "pricing.research.set", f"{code}:{body.status}", actor.ip)
    db.commit()
    return vaccine_detail(code, actor, db)
