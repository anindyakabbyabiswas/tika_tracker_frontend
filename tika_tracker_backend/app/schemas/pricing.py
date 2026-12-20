"""Reference vaccine prices (SRS 3.15.6, FR-PRC-01..04). Amounts are BDT; stored as paisa."""
from __future__ import annotations
from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import ApiModel, LocalisedName, RequestModel

PriceType = Literal["govt_funded", "govt_procurement", "private_retail", "hospital", "clinic", "wholesale",
                    "manufacturer_listed", "unclassified"]
Verification = Literal["unverified", "verified", "disputed", "withdrawn"]
Availability = Literal["available", "unavailable", "unknown"]
ResearchStatus = Literal["verified", "observed_unverified", "not_researched", "not_found_bd", "not_marketed_bd",
                         "govt_programme_only", "specialised_channel"]
ManualResearchStatus = Literal["not_researched", "not_found_bd", "not_marketed_bd", "govt_programme_only",
                               "specialised_channel"]

DISCLAIMER = ("Reference prices from research, not what a clinic charges. Prices change and may differ by provider; "
              "check with the clinic before you go.")


class PriceSourceOut(ApiModel):
    id: str
    name: str
    url: str | None
    kind: str


class PriceObservationOut(ApiModel):
    id: str
    vaccine_code: str
    product_id: str | None
    brand_label: str
    formulation_note: str | None
    mapping_status: Literal["confirmed", "to_verify"]
    price_type: PriceType
    currency: Literal["BDT"]
    price_min: float
    price_max: float
    unit: Literal["dose", "pack", "unknown"]
    pack_size: int | None
    includes_admin_fee: Literal["yes", "no", "unknown"]
    source: PriceSourceOut | None
    source_url: str | None
    source_note: str | None
    observed_on: date
    availability: Availability
    verification: Verification
    verified_at: datetime | None
    verification_note: str | None
    valid_from: date | None
    valid_until: date | None


class VaccinePricesOut(ApiModel):
    vaccine_code: str
    vaccine: LocalisedName
    research_status: ResearchStatus
    research_note: str | None
    observations: list[PriceObservationOut]
    disclaimer: str = DISCLAIMER


class PricingOverviewRow(ApiModel):
    vaccine_code: str
    vaccine: LocalisedName
    catalogue_status: Literal["draft", "approved", "archived"]
    research_status: ResearchStatus
    research_note: str | None
    observations: int
    verified: int
    unverified: int
    disputed: int
    mapping_to_verify: int


class PricingOverviewOut(ApiModel):
    vaccines: int
    with_observations: int
    without_observations: int
    observations: int
    verified: int
    rows: list[PricingOverviewRow]


class PriceObservationIn(RequestModel):
    """A new observation from one named provider. Pooled ranges are not accepted here: name the source."""
    vaccine_code: str = Field(min_length=1, max_length=40)
    product_id: str | None = None
    brand_label: str = Field(min_length=1, max_length=120)
    formulation_note: str | None = Field(default=None, max_length=120)
    mapping_status: Literal["confirmed", "to_verify"] = "to_verify"
    price_type: PriceType
    price_min: float = Field(ge=0, le=1_000_000)
    price_max: float = Field(ge=0, le=1_000_000)
    unit: Literal["dose", "pack", "unknown"] = "unknown"
    pack_size: int | None = Field(default=None, gt=0, le=1000)
    includes_admin_fee: Literal["yes", "no", "unknown"] = "unknown"
    price_source_id: str | None = None
    source_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    source_note: str | None = Field(default=None, max_length=500)
    observed_on: date
    availability: Availability = "unknown"
    valid_from: date | None = None
    valid_until: date | None = None

    @model_validator(mode="after")
    def check(self):
        if self.price_max < self.price_min:
            raise ValueError("price_max must be at least price_min")
        if not self.price_source_id and not self.source_url:
            raise ValueError("Name the source: choose a price source or give the page URL")
        if self.unit == "pack" and self.pack_size is None:
            raise ValueError("A pack price needs the pack size")
        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("valid_until must be on or after valid_from")
        return self


class VerifyIn(RequestModel):
    note: str | None = Field(default=None, max_length=300)


class PriceReasonIn(RequestModel):
    reason: str = Field(min_length=3, max_length=300)


class ResearchIn(RequestModel):
    status: ManualResearchStatus
    note: str | None = Field(default=None, max_length=300)
