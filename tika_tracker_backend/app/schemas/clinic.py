"""Clinic dashboard (FR-CLN-01..03) and the health-worker hand-off queue (FR-NEW-03)."""
from datetime import date, datetime

from pydantic import Field

from app.schemas.common import ApiModel, LocalisedName, RequestModel, TikaId


class ClinicInfoOut(ApiModel):
    id: str
    name: str
    ward: str
    today: date


class OverdueRowOut(ApiModel):
    tika_id: str
    name: LocalisedName
    age_years: int
    vaccine_code: str
    vaccine: LocalisedName
    dose_no: int
    label: str
    due_date: date
    days_overdue: int
    phone_masked: str | None
    linked_family: bool = Field(description="Someone in the family manages this record in the app")


class OverviewOut(ApiModel):
    clinic: ClinicInfoOut
    overdue_children: int
    overdue_adults: int
    adults_due_week: int
    confirmed_today: int
    open_handoffs: int
    rows: list[OverdueRowOut]


class NudgeIn(RequestModel):
    tika_ids: list[TikaId] = Field(min_length=1, max_length=200)


class NudgeOut(ApiModel):
    people: int
    sms: int
    no_contact: int
    skipped: int = 0


class HandoffRowOut(ApiModel):
    id: str
    tika_id: str | None
    name: LocalisedName | None
    question: str
    status: str
    answer: str | None
    created_at: datetime


class HandoffAnswerIn(RequestModel):
    answer: str = Field(min_length=2, max_length=320)


class HandoffAnswerOut(ApiModel):
    id: str
    status: str
    sms: int
