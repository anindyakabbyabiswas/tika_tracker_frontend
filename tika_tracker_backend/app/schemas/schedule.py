"""Schedule and dose responses (FR-SCH-01, FR-SCH-04)."""
from datetime import date

from app.schemas.common import ApiModel, DoseSource, DoseStatus, LocalisedName, PersonStatus, TikaId


class GivenDoseOut(ApiModel):
    date: date
    place: str | None
    source: DoseSource
    product: str | None = None


class ScheduleItemOut(ApiModel):
    vaccine_code: str
    vaccine: LocalisedName
    dose_no: int
    label: str
    due_date: date | None
    status: DoseStatus
    days_overdue: int = 0
    given: GivenDoseOut | None = None


class NextDoseOut(ApiModel):
    vaccine_code: str
    vaccine: LocalisedName
    dose_no: int
    label: str
    due_date: date
    status: DoseStatus


class ScheduleOut(ApiModel):
    tika_id: TikaId
    rules_version: str
    rules_reviewed: bool
    today: date
    status: PersonStatus
    next: NextDoseOut | None
    items: list[ScheduleItemOut]
