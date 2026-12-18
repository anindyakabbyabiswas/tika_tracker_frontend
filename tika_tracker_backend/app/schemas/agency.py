"""Pilgrimage agency portal (FR-REC-02): travel groups and each consenting pilgrim's Hajj/Umrah vaccine status."""
from datetime import date

from pydantic import Field

from app.schemas.common import ApiModel, LocalisedName, RequestModel, TikaId


class AgencyInfoOut(ApiModel):
    id: str
    name: str
    licence: str | None
    today: date


class GroupOut(ApiModel):
    id: str
    label: str
    departs: date
    size: int = Field(description="Pilgrims booked in the group (the agency's own count)")
    deadline: date = Field(description="Last day a dose still counts (rules file: days before arrival)")
    days_left: int
    on_record: int = Field(description="Pilgrims in the group who have a Tika record")
    shared: int = Field(description="Of those, how many shared their status with this agency")


class HajjRuleOut(ApiModel):
    """The figures the policy card shows, read from the versioned rules file (never typed into the app)."""
    rules_version: str
    conjugate_years: int
    polysaccharide_years: int
    min_days_before_arrival: int


class AgencyOverviewOut(ApiModel):
    agency: AgencyInfoOut
    rule: HajjRuleOut
    groups: list[GroupOut]


class TravellerRowOut(ApiModel):
    tika_id: str
    name: LocalisedName
    age_years: int
    status: str = Field(description="ready | missing | expired | late (rules engine check_hajj)")
    acwy_given: date | None
    acwy_product: str | None
    valid_until: date | None
    flu_recent: bool = Field(description="A flu dose recorded within the rules file's yearly interval before departure")


class GroupDetailOut(ApiModel):
    group: GroupOut
    ready: int
    not_ready: int
    not_shared: int = Field(description="Pilgrims with a record who have not shared it; never named")
    rows: list[TravellerRowOut]


class TravelNudgeIn(RequestModel):
    tika_ids: list[TikaId] = Field(min_length=1, max_length=500)


class TravelNudgeOut(ApiModel):
    people: int
    sms: int
    no_contact: int
    skipped: int = Field(description="Ids not sent: not in the group, not shared, or already ready")
