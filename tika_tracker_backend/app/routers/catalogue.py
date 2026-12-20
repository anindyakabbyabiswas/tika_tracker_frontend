"""GET /catalogue/*: the shared vaccine catalogue (SRS 3.15, FR-VAC-10). Public to every signed-in panel.
Only approved entries (status='approved') are listed; drafts stay in the admin review queue. Clinics never create
catalogue vaccines here — see admin_catalogue.py.
"""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import Actor, current_actor
from app.models import (Disease, PriceObservation, Source, Vaccine, VaccineAntigen, VaccinePriceResearch,
                        VaccineProduct, VaccineSource)
from app.schemas.catalogue import (AntigenOut, BdClass, CatalogueOut, Category, DiseaseOut, ProductOut, SourceOut,
                                   VaccineDetailOut, VaccineListOut)
from app.schemas.common import LocalisedName
from app.schemas.pricing import VaccinePricesOut
from app.services.pricing import observation_out, research_status, sort_key, sources_by_id


router = APIRouter(tags=["catalogue"])


def _ln(en: str, bn: str) -> LocalisedName:
    return LocalisedName(en=en, bn=bn)


def _drafts_allowed(actor: Actor, include_drafts: bool) -> bool:
    """Drafts are unreviewed medical content (FR-VAC-06): only admin accounts may see them."""
    return include_drafts and actor.account.role == "admin"


@router.get("/catalogue/vaccines", response_model=CatalogueOut)
def list_vaccines(q: str | None = None,
                  disease: str | None = None,
                  category: Category | None = None,
                  bd_class: BdClass | None = None,
                  include_drafts: bool = False,
                  actor: Actor = Depends(current_actor),
                  db: Session = Depends(get_db)):
    """FR-VAC-10: browse the catalogue. The disease filter accepts a disease code; search runs over English and Bangla
    names and the abbreviation. `include_drafts` is a convenience for admin UIs: non-admins still never see drafts."""
    stmt = select(Vaccine).where(Vaccine.active.is_(True))
    if not _drafts_allowed(actor, include_drafts):
        stmt = stmt.where(Vaccine.status == "approved")
    if category:
        stmt = stmt.where(Vaccine.category == category)
    if bd_class:
        stmt = stmt.where(Vaccine.bd_class == bd_class)
    if q and q.strip():
        needle = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(Vaccine.name_en.ilike(needle), Vaccine.name_bn.ilike(needle),
                              Vaccine.abbreviation.ilike(needle)))
    if disease:
        codes = db.scalars(select(VaccineAntigen.vaccine_code).where(VaccineAntigen.disease_code == disease)).all()
        stmt = stmt.where(Vaccine.code.in_(codes or ["__none__"]))
    vaccines = db.scalars(stmt.order_by(Vaccine.name_en)).all()

    # Disease names in one lookup.
    disease_rows = {d.code: d for d in db.scalars(select(Disease)).all()}
    antigens = db.scalars(select(VaccineAntigen).where(VaccineAntigen.vaccine_code.in_([v.code for v in vaccines]))).all()
    by_vac: dict[str, list[VaccineAntigen]] = {}
    for a in antigens:
        by_vac.setdefault(a.vaccine_code, []).append(a)

    rows = []
    for v in vaccines:
        ds = [disease_rows.get(a.disease_code) for a in by_vac.get(v.code, [])]
        rows.append(VaccineListOut(code=v.code, name=_ln(v.name_en, v.name_bn), abbreviation=v.abbreviation,
                                   category=v.category, bd_class=v.bd_class,
                                   diseases=[_ln(d.name_en, d.name_bn) for d in ds if d is not None]))
    return CatalogueOut(total=len(rows), vaccines=rows)


@router.get("/catalogue/vaccines/{code}", response_model=VaccineDetailOut)
def get_vaccine(code: str,
                include_drafts: bool = False,
                actor: Actor = Depends(current_actor),
                db: Session = Depends(get_db)):
    v = db.get(Vaccine, code)
    if v is None or not v.active:
        raise HTTPException(404, "Vaccine not found")
    if v.status != "approved" and not _drafts_allowed(actor, include_drafts):
        raise HTTPException(404, "Vaccine not found")
    antigens = db.scalars(select(VaccineAntigen).where(VaccineAntigen.vaccine_code == code)).all()
    diseases = {d.code: d for d in db.scalars(select(Disease).where(Disease.code.in_([a.disease_code for a in antigens]))).all()}
    products = db.scalars(select(VaccineProduct).where(VaccineProduct.vaccine_code == code,
                                                       VaccineProduct.status != "archived")).all()
    links = db.scalars(select(VaccineSource).where(VaccineSource.vaccine_code == code)).all()
    srcs = {s.id: s for s in db.scalars(select(Source).where(Source.id.in_([l.source_id for l in links]))).all()}

    return VaccineDetailOut(
        code=v.code, name=_ln(v.name_en, v.name_bn), generic_name=v.generic_name, abbreviation=v.abbreviation,
        category=v.category, bd_class=v.bd_class, route=v.route, dose_amount=v.dose_amount, dose_unit=v.dose_unit,
        purpose_en=v.purpose_en, purpose_bn=v.purpose_bn, recommended_age_en=v.recommended_age_en,
        contraindications_en=v.contraindications_en, precautions_en=v.precautions_en,
        common_side_effects_en=v.common_side_effects_en, serious_reactions_en=v.serious_reactions_en,
        pregnancy_note_en=v.pregnancy_note_en, breastfeeding_note_en=v.breastfeeding_note_en,
        storage_en=v.storage_en, eligibility_en=v.eligibility_en, country_notes_en=v.country_notes_en,
        schedule_series=v.schedule_series or [], reviewed_at=v.reviewed_at,
        antigens=[AntigenOut(disease_code=a.disease_code,
                             disease=_ln(diseases[a.disease_code].name_en, diseases[a.disease_code].name_bn),
                             antigen_label=a.antigen_label)
                  for a in antigens if a.disease_code in diseases],
        products=[ProductOut(id=str(p.id), brand=p.brand, manufacturer=p.manufacturer, formulation=p.formulation,
                             presentation=p.presentation, dose_volume=p.dose_volume, licensed_bd=p.licensed_bd)
                  for p in products],
        sources=[SourceOut(organisation=srcs[l.source_id].organisation, title=srcs[l.source_id].title,
                           url=srcs[l.source_id].url, published_on=srcs[l.source_id].published_on,
                           guideline_version=srcs[l.source_id].guideline_version,
                           country=srcs[l.source_id].country, field_group=l.field_group)
                 for l in links if l.source_id in srcs],
    )


@router.get("/catalogue/vaccines/{code}/prices", response_model=VaccinePricesOut)
def vaccine_prices(code: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """FR-PRC-02/03: reference price observations for one vaccine, each with its own source and verification
    status. Same visibility as the vaccine (drafts: admins only). Withdrawn observations are hidden."""
    v = db.get(Vaccine, code)
    if v is None or not v.active or (v.status != "approved" and actor.account.role != "admin"):
        raise HTTPException(404, "Vaccine not found")
    obs = db.scalars(select(PriceObservation).where(PriceObservation.vaccine_code == code)).all()
    research = db.get(VaccinePriceResearch, code)
    live = sorted((o for o in obs if o.verification != "withdrawn"), key=sort_key)
    srcs = sources_by_id(db, live)
    return VaccinePricesOut(vaccine_code=code, vaccine=_ln(v.name_en, v.name_bn),
                            research_status=research_status(list(obs), research),
                            research_note=research.note if research else None,
                            observations=[observation_out(o, srcs) for o in live])


@router.get("/catalogue/diseases", response_model=list[DiseaseOut])
def list_diseases(_: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    rows = db.scalars(select(Disease).order_by(Disease.name_en)).all()
    return [DiseaseOut(code=d.code, name=_ln(d.name_en, d.name_bn)) for d in rows]
