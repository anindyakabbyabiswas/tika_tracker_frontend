"""Clinic vaccine offers with the clinic's own prices (FR-CVM-01/02, FR-PRC-05/06). Money in BDT (stored as paisa)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import LocalisedName

Availability = Literal["available", "out_of_stock", "paused"]
Money = float | None


class ReferenceSummary(BaseModel):
    """Read-only: the research range for this vaccine, never the clinic's price (FR-PRC-05)."""
    status: str
    observations: int
    verified: int
    min: Money = None
    max: Money = None


class OfferOut(BaseModel):
    availability: Availability
    price: Money = None
    admin_fee: Money = None
    consultation_fee: Money = None
    package_price: Money = None
    discount: Money = None
    epi_free: bool
    active: bool
    updated_at: datetime | None = None


class ClinicVaccineRow(BaseModel):
    code: str
    name: LocalisedName
    category: str
    catalogue_status: str
    reference: ReferenceSummary
    offer: OfferOut | None = None


class ClinicVaccinesOut(BaseModel):
    clinic_id: str
    disclaimer: str
    rows: list[ClinicVaccineRow]


class OfferIn(BaseModel):
    availability: Availability = "available"
    price: float | None = Field(None, ge=0, le=1_000_000)
    admin_fee: float | None = Field(None, ge=0, le=1_000_000)
    consultation_fee: float | None = Field(None, ge=0, le=1_000_000)
    package_price: float | None = Field(None, ge=0, le=1_000_000)
    discount: float | None = Field(None, ge=0, le=1_000_000)
    epi_free: bool = False
    active: bool = True


class PriceHistoryRow(BaseModel):
    price: Money = None
    admin_fee: Money = None
    consultation_fee: Money = None
    package_price: Money = None
    discount: Money = None
    epi_free: bool
    changed_at: datetime


class PriceHistoryOut(BaseModel):
    rows: list[PriceHistoryRow]
