"""Campaign creation in the admin panel (FR-NEW-02). The admin sees counts, never who was flagged."""
from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import ApiModel, LocalisedName, RequestModel

MAX_AGE_DAYS = 120 * 366


class PreviewIn(RequestModel):
    """Who a campaign reaches; the same checks apply to the preview and to the campaign itself."""
    area: str = Field(min_length=2, max_length=80)
    age_min_days: int = Field(ge=0, le=MAX_AGE_DAYS)
    age_max_days: int = Field(ge=0, le=MAX_AGE_DAYS)
    sex: Literal["F", "M"] | None = None
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def _band(self):
        if self.age_min_days > self.age_max_days:
            raise ValueError("The lowest age must not be above the highest age")
        if self.end_date < self.start_date:
            raise ValueError("The campaign must end on or after its start date")
        if (self.end_date - self.start_date).days > 90:
            raise ValueError("A campaign can run for at most 90 days")
        return self


class CampaignIn(PreviewIn):
    vaccine_code: str = Field(min_length=2, max_length=20)
    title_en: str = Field(min_length=3, max_length=80)
    title_bn: str = Field(min_length=3, max_length=80)


class PreviewOut(ApiModel):
    eligible: int
    reachable: int = Field(description="Of those, how many have someone we can text")


class AreaOut(ApiModel):
    area: str
    people: int


class CampaignOut(ApiModel):
    id: str
    vaccine_code: str
    vaccine: LocalisedName
    title: LocalisedName
    area: str
    age_min_days: int
    age_max_days: int
    sex: str | None
    start_date: date
    end_date: date
    status: Literal["scheduled", "running", "ended", "cancelled"]
    flagged: int
    notified: int
    created_at: datetime
    cancel_reason: str | None


class CampaignCreatedOut(CampaignOut):
    sms_sent: int
    queued_for_morning: bool = Field(description="Created outside reminder hours: SMS go out at the next morning cycle")


class CancelIn(RequestModel):
    reason: str = Field(min_length=3, max_length=300)
