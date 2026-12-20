"""Card scan (FR-OCR-01..03) and saving doses (POST /doses: scan, self-report or clinic confirmation)."""
import uuid
from datetime import date
from typing import Literal

from pydantic import Field

from app.schemas.common import ApiModel, LocalisedName, RequestModel, TikaId

LOW_CONFIDENCE = 0.8


class VaccineOut(ApiModel):
    code: str
    name: LocalisedName
    min_dose: int = 1
    max_dose: int


class FieldConfidence(ApiModel):
    vaccine: float
    dose: float
    date: float


class ScanRowOut(ApiModel):
    """One dose read from the card. `vaccine_code` is None when the name did not match the rules file:
    the user must pick a vaccine before saving. `low` lists the fields under 0.8 confidence to highlight."""
    vaccine_text: str
    vaccine_code: str | None
    dose_no: int | None
    date: date | None
    place: str
    confidence: FieldConfidence
    low: list[Literal["vaccine", "dose", "date"]]


class ScanOut(ApiModel):
    rows: list[ScanRowOut]
    provider: Literal["gemini", "openrouter", "sample"] = Field(description="'sample' = no AI answered; seeded demo result")
    name_guess: str | None = Field(description="Read from the card header on this server only; never sent to an AI API")
    name_reader: Literal["ollama", "tesseract", "none"]
    low_confidence: float = LOW_CONFIDENCE


DoseSourceIn = Literal["scan", "self_report", "clinic"]


class DoseIn(RequestModel):
    vaccine_code: str = Field(max_length=20)
    dose_no: int = Field(ge=0, le=60, description="0 only where the rules file has a dose 0 (OPV birth dose)")
    date: date
    place: str | None = Field(default=None, max_length=80)
    # Clinic only (FR-CVM-05): the vial given, from the clinic's own stock, and how it was given.
    lot_id: uuid.UUID | None = None
    route: Literal["IM", "SC", "ID", "oral", "intranasal"] | None = None
    site: Literal["left_arm", "right_arm", "left_thigh", "right_thigh", "mouth", "nose"] | None = None


class DosesIn(RequestModel):
    tika_id: TikaId
    source: DoseSourceIn
    doses: list[DoseIn] = Field(min_length=1, max_length=30)


class DoseResultOut(ApiModel):
    vaccine_code: str
    dose_no: int
    outcome: Literal["saved", "updated", "unchanged", "kept_clinic"]


class DosesOut(ApiModel):
    results: list[DoseResultOut]
    saved: int
    kept_clinic: int = Field(description="Doses not changed because a clinic already confirmed them")
