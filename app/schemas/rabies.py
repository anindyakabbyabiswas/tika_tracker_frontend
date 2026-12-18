"""Rabies mode (FR-RAB-01/02), the on-screen SMS log (FR-REM-01..04) and the demo clock (UC-3 fast-forward)."""
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import ApiModel, LocalisedName, RequestModel, TikaId
from app.schemas.schedule import ScheduleItemOut


class FacilityOut(ApiModel):
    id: str
    name: str
    ward: str
    services: list[str]
    hours: str | None
    phone: str | None
    distance_km: float | None


class StartPepIn(RequestModel):
    tika_id: TikaId
    bite_date: date | None = Field(default=None, description="Day of the bite (day 0); default today")
    facility_id: str | None = Field(default=None, max_length=40)


class PepCourseOut(ApiModel):
    tika_id: str
    start_date: date
    facility: FacilityOut | None
    doses: list[ScheduleItemOut]
    created: bool


class SmsOut(ApiModel):
    id: str
    kind: Literal["pre3", "pre1", "due", "missed", "escalation", "emergency", "campaign"] | str
    to_name: LocalisedName
    about_name: LocalisedName
    body_en: str
    body_bn: str
    send_at: datetime
    status: str
    channel: str


class ClockOut(ApiModel):
    now: datetime
    today: date
    offset_minutes: int
    sent: int = 0


class AdvanceIn(RequestModel):
    minutes: int = Field(ge=1, le=60 * 24 * 30)
