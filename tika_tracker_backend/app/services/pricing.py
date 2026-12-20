"""Reference price helpers (SRS 3.15.6). Observations are shown one by one: never averaged or merged."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PriceObservation, PriceSource, VaccinePriceResearch
from app.schemas.pricing import PriceObservationOut, PriceSourceOut


def research_status(observations: list[PriceObservation], research: VaccinePriceResearch | None) -> str:
    """FR-PRC-04: every vaccine has a pricing research status. Live observations decide it; otherwise the stored
    manual status; otherwise 'not_researched'."""
    live = [o for o in observations if o.verification != "withdrawn"]
    if any(o.verification == "verified" for o in live):
        return "verified"
    if live:
        return "observed_unverified"
    return research.status if research else "not_researched"


def sources_by_id(db: Session, observations: list[PriceObservation]) -> dict:
    ids = {o.price_source_id for o in observations if o.price_source_id}
    if not ids:
        return {}
    return {s.id: s for s in db.scalars(select(PriceSource).where(PriceSource.id.in_(ids)))}


def observation_out(o: PriceObservation, sources: dict) -> PriceObservationOut:
    s = sources.get(o.price_source_id) if o.price_source_id else None
    return PriceObservationOut(
        id=str(o.id), vaccine_code=o.vaccine_code, product_id=str(o.product_id) if o.product_id else None,
        brand_label=o.brand_label, formulation_note=o.formulation_note, mapping_status=o.mapping_status,
        price_type=o.price_type, currency=o.currency,
        price_min=o.price_min_paisa / 100, price_max=o.price_max_paisa / 100, unit=o.unit, pack_size=o.pack_size,
        includes_admin_fee=o.includes_admin_fee,
        source=PriceSourceOut(id=str(s.id), name=s.name, url=s.url, kind=s.kind) if s else None,
        source_url=o.source_url, source_note=o.source_note, observed_on=o.observed_on,
        availability=o.availability, verification=o.verification, verified_at=o.verified_at,
        verification_note=o.verification_note, valid_from=o.valid_from, valid_until=o.valid_until)


def sort_key(o: PriceObservation):
    """Verified first, then unverified, then disputed, then withdrawn; then brand."""
    order = {"verified": 0, "unverified": 1, "disputed": 2, "withdrawn": 3}
    return (order.get(o.verification, 9), o.brand_label.lower(), o.observed_on)
