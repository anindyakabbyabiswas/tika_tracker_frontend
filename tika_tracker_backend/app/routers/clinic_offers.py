"""Clinic > Vaccines (FR-CVM-01/02, FR-PRC-05/06). A clinic links catalogue vaccines to its own offer and sets its own
price and fees; it never creates catalogue vaccines and never writes reference prices. Reference ranges are shown
read-only beside the clinic's price. Every price change appends a history row and an audit entry."""
from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_org_approved
from app.models import ClinicPriceHistory, ClinicVaccine, PriceObservation, Vaccine, VaccinePriceResearch
from app.schemas.clinic_offers import (ClinicVaccineRow, ClinicVaccinesOut, OfferIn, OfferOut, PriceHistoryOut,
                                       PriceHistoryRow, ReferenceSummary)
from app.schemas.common import LocalisedName
from app.schemas.pricing import DISCLAIMER
from app.services.pricing import research_status

router = APIRouter(tags=["clinic-offers"])
staff = require_org_approved("clinic")
MONEY = ("price", "admin_fee", "consultation_fee", "package_price", "discount")


def _own(actor: Actor, clinic_id: str) -> None:
    if clinic_id != actor.account.clinic_id:
        raise HTTPException(404, "Not found")


def _bdt(paisa: int | None) -> float | None:
    return None if paisa is None else paisa / 100


def _paisa(bdt: float | None) -> int | None:
    return None if bdt is None else round(bdt * 100)


def _offer_out(cv: ClinicVaccine) -> OfferOut:
    return OfferOut(availability=cv.availability, epi_free=cv.epi_free, active=cv.active, updated_at=cv.updated_at,
                    **{k: _bdt(getattr(cv, f"{k}_paisa")) for k in MONEY})


@router.get("/clinics/{clinic_id}/vaccines", response_model=ClinicVaccinesOut)
def list_vaccines(clinic_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """Every active catalogue vaccine, with this clinic's offer (if any) and the read-only reference range."""
    _own(actor, clinic_id)
    vaccines = db.scalars(select(Vaccine).where(Vaccine.active.is_(True)).order_by(Vaccine.name_en)).all()
    offers = {cv.vaccine_code: cv for cv in db.scalars(select(ClinicVaccine).where(ClinicVaccine.clinic_id == clinic_id))}
    obs = defaultdict(list)
    for o in db.scalars(select(PriceObservation).where(PriceObservation.verification != "withdrawn")):
        obs[o.vaccine_code].append(o)
    research = {r.vaccine_code: r for r in db.scalars(select(VaccinePriceResearch))}
    rows = []
    for v in vaccines:
        live = obs.get(v.code, [])
        ref = ReferenceSummary(
            status=research_status(live, research.get(v.code)), observations=len(live),
            verified=sum(o.verification == "verified" for o in live),
            min=_bdt(min((o.price_min_paisa for o in live), default=None)),
            max=_bdt(max((o.price_max_paisa for o in live), default=None)))
        cv = offers.get(v.code)
        rows.append(ClinicVaccineRow(code=v.code, name=LocalisedName(en=v.name_en, bn=v.name_bn), category=v.category,
                                     catalogue_status=v.status, reference=ref, offer=_offer_out(cv) if cv else None))
    return ClinicVaccinesOut(clinic_id=clinic_id, disclaimer=DISCLAIMER, rows=rows)


@router.put("/clinics/{clinic_id}/vaccines/{code}", response_model=OfferOut)
def set_offer(clinic_id: str, code: str, body: OfferIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-CVM-01/02: create or change this clinic's offer. A price/fee change appends clinic_price_history."""
    _own(actor, clinic_id)
    v = db.get(Vaccine, code)
    if v is None or not v.active:
        raise HTTPException(404, "Vaccine not in the catalogue")
    if body.discount is not None and body.price is not None and body.discount > body.price:
        raise HTTPException(422, "Discount cannot exceed the price")
    cv = db.scalar(select(ClinicVaccine).where(ClinicVaccine.clinic_id == clinic_id, ClinicVaccine.vaccine_code == code))
    new_money = {f"{k}_paisa": _paisa(getattr(body, k)) for k in MONEY}
    created = cv is None
    if created:
        cv = ClinicVaccine(clinic_id=clinic_id, vaccine_code=code)
        db.add(cv)
    changed = created or any(getattr(cv, k) != val for k, val in new_money.items()) or cv.epi_free != body.epi_free
    for k, val in new_money.items():
        setattr(cv, k, val)
    cv.availability, cv.epi_free, cv.active = body.availability, body.epi_free, body.active
    cv.updated_at = clock.now(db)
    db.flush()
    if changed:
        db.add(ClinicPriceHistory(clinic_vaccine_id=cv.id, epi_free=body.epi_free, changed_by=actor.account.id,
                                  changed_at=cv.updated_at, **new_money))
    audit(db, actor.label, "clinic.offer.create" if created else "clinic.offer.update", f"clinic_vaccine:{cv.id}", actor.ip)
    db.commit()
    db.refresh(cv)
    return _offer_out(cv)


@router.get("/clinics/{clinic_id}/vaccines/{code}/history", response_model=PriceHistoryOut)
def price_history(clinic_id: str, code: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-PRC-06: this clinic's own price changes, newest first."""
    _own(actor, clinic_id)
    cv = db.scalar(select(ClinicVaccine).where(ClinicVaccine.clinic_id == clinic_id, ClinicVaccine.vaccine_code == code))
    if cv is None:
        return PriceHistoryOut(rows=[])
    hist = db.scalars(select(ClinicPriceHistory).where(ClinicPriceHistory.clinic_vaccine_id == cv.id)
                      .order_by(ClinicPriceHistory.changed_at.desc())).all()
    return PriceHistoryOut(rows=[PriceHistoryRow(epi_free=h.epi_free, changed_at=h.changed_at,
                                                 **{k: _bdt(getattr(h, f"{k}_paisa")) for k in MONEY}) for h in hist])
