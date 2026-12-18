"""Person profile responses. Never include NID/BRN hashes or the phone number."""
from datetime import date

from app.schemas.common import AccessLevel, AlertRole, ApiModel, PersonStatus, Sex, TikaId
from app.schemas.schedule import NextDoseOut, ScheduleItemOut


class AlertRecipientOut(ApiModel):
    """Names are only filled for family viewers; a clinic sees the roles, not the relatives."""
    tika_id: TikaId | None = None
    name_en: str | None = None
    name_bn: str | None = None
    role: AlertRole


class PersonOut(ApiModel):
    tika_id: TikaId
    name_en: str
    name_bn: str
    dob: date
    age_years: int
    age_days: int
    sex: Sex
    area: str | None


class ProfileOut(PersonOut):
    """GET /persons/{tika_id}: who the person is, their doses, and who gets alerts (section 6.1 Person profile)."""
    status: PersonStatus
    next: NextDoseOut | None
    doses: list[ScheduleItemOut]
    alert_recipients: list[AlertRecipientOut]
    access: AccessLevel
    today: date  # demo clock's date
