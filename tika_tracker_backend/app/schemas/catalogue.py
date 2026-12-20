"""Schemas for the vaccine catalogue (SRS 3.15, FR-VAC, FR-MYV, FR-NTF)."""
from __future__ import annotations
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import ApiModel, LocalisedName, RequestModel


BdClass = Literal["epi", "recommended", "optional", "risk_based", "travel", "outbreak", "limited", "not_available", "unknown"]
Category = Literal["childhood", "adolescent", "adult", "maternal", "travel", "special_risk", "combination"]
PlanStatus = Literal["interested", "planned", "deferred", "declined", "contraindicated"]


class DiseaseOut(ApiModel):
    code: str
    name: LocalisedName


class AntigenOut(ApiModel):
    disease_code: str
    disease: LocalisedName
    antigen_label: str | None


class ProductOut(ApiModel):
    id: str
    brand: str
    manufacturer: str | None
    formulation: str | None
    presentation: str | None
    dose_volume: str | None
    licensed_bd: Literal["yes", "no", "unknown"]


class SourceOut(ApiModel):
    organisation: str
    title: str
    url: str | None
    published_on: date | None
    guideline_version: str | None
    country: str | None
    field_group: str


class VaccineListOut(ApiModel):
    code: str
    name: LocalisedName
    abbreviation: str | None
    category: Category
    bd_class: BdClass
    diseases: list[LocalisedName]


class VaccineDetailOut(ApiModel):
    code: str
    name: LocalisedName
    generic_name: str | None
    abbreviation: str | None
    category: Category
    bd_class: BdClass
    route: str | None
    dose_amount: float | None
    dose_unit: str | None
    purpose_en: str | None
    purpose_bn: str | None
    recommended_age_en: str | None
    contraindications_en: str | None
    precautions_en: str | None
    common_side_effects_en: str | None
    serious_reactions_en: str | None
    pregnancy_note_en: str | None
    breastfeeding_note_en: str | None
    storage_en: str | None
    eligibility_en: str | None
    country_notes_en: str | None
    schedule_series: list[str]
    antigens: list[AntigenOut]
    products: list[ProductOut]
    sources: list[SourceOut]
    reviewed_at: datetime | None
    disclaimer: str = Field(default="Information only, not medical advice. Ask a health professional.")


class CatalogueOut(ApiModel):
    total: int
    vaccines: list[VaccineListOut]


class PlanItemOut(ApiModel):
    vaccine_code: str
    vaccine: LocalisedName
    status: PlanStatus
    note: str | None
    updated_at: datetime


class PlanOut(ApiModel):
    tika_id: str
    items: list[PlanItemOut]


class PlanIn(RequestModel):
    status: PlanStatus
    note: str | None = Field(default=None, max_length=300)


class NotificationOut(ApiModel):
    id: str
    kind: str
    title: LocalisedName
    body: LocalisedName
    link: str | None
    person_id: str | None
    read_at: datetime | None
    created_at: datetime


class NotificationsOut(ApiModel):
    unread: int
    items: list[NotificationOut]
