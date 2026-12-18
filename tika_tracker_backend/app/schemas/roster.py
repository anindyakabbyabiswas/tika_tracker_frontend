"""Organisation rosters (SRS 3.14, FR-ORG-01..09): employees, clients, clinic patients and sharing requests."""
from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.schemas.common import ApiModel, LocalisedName, PersonStatus, RequestModel, Sex, TikaId
from app.schemas.registration import DuplicateCandidateOut, IdType
from app.schemas.schedule import NextDoseOut
from app.security import normalise_id, normalise_phone

# waiting: request not answered yet; shared: accepted and consent active; declined: said no;
# stopped: accepted earlier, consent withdrawn since.
Sharing = Literal["waiting", "shared", "declined", "stopped"]
Name = Field(min_length=2, max_length=80)


def _phone(v: str) -> str:
    normalise_phone(v)   # raises ValueError with a readable message
    return v


class OrgInfoOut(ApiModel):
    id: str
    name: str
    today: date


# ---------- employer ----------

class EmployeeIn(RequestModel):
    name: str = Name
    phone: str = Field(max_length=20, description="The employee's own mobile; the sharing request goes to it")
    staff_no: str | None = Field(default=None, max_length=40)
    department: str | None = Field(default=None, max_length=60)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _phone(v)


class EmployeeEditIn(RequestModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    staff_no: str | None = Field(default=None, max_length=40)
    department: str | None = Field(default=None, max_length=60)


class EmployeeRowOut(ApiModel):
    id: str
    name: str
    staff_no: str | None
    department: str | None
    phone_masked: str | None
    sharing: Sharing
    added_at: datetime
    # Only while the employee shares (FR-ORG-03): status and next due vaccine, never dose history.
    tika_id: TikaId | None = None
    status: PersonStatus | None = None
    next: NextDoseOut | None = None


class DepartmentOut(ApiModel):
    name: str
    total: int
    shared: int
    up_to_date: int


class EmployeesOut(ApiModel):
    org: OrgInfoOut
    total: int
    shared: int
    waiting: int
    up_to_date: int
    need_action: int
    departments: list[DepartmentOut]
    rows: list[EmployeeRowOut]


# ---------- agency ----------

class GroupIn(RequestModel):
    label: str = Field(min_length=3, max_length=60)
    departs: date
    size: int = Field(ge=1, le=500)


class ClientIn(RequestModel):
    name: str = Name
    phone: str = Field(max_length=20, description="The client's mobile, or the family member who manages their record")
    group_id: str = Field(min_length=1, max_length=40)
    booking_ref: str | None = Field(default=None, max_length=40)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _phone(v)


class ClientEditIn(RequestModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    booking_ref: str | None = Field(default=None, max_length=40)
    group_id: str | None = Field(default=None, min_length=1, max_length=40)


class ClientRowOut(ApiModel):
    id: str
    name: str
    booking_ref: str | None
    group_id: str
    group_label: str
    phone_masked: str | None
    sharing: Sharing
    added_at: datetime
    tika_id: TikaId | None = None


class ClientsOut(ApiModel):
    total: int
    shared: int
    waiting: int
    rows: list[ClientRowOut]


# ---------- clinic ----------

class PatientIn(RequestModel):
    """A walk-in patient registered at the desk (FR-ORG-05)."""
    name_en: str = Name
    name_bn: str = Name
    dob: date
    sex: Sex
    id_type: IdType
    id_number: str | None = Field(default=None, max_length=40)
    phone: str = Field(max_length=20, description="The patient's mobile, or the guardian's for a child")
    guardian_name: str | None = Field(default=None, min_length=2, max_length=80)
    area: str | None = Field(default=None, max_length=60)
    consent_clinic_share: bool = Field(description="The patient (or guardian) agreed at the desk to share with this clinic")
    confirm_new: bool = False

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _phone(v)

    @field_validator("dob")
    @classmethod
    def dob_in_range(cls, v: date) -> date:
        if v > date.today() or v.year < date.today().year - 120:
            raise ValueError("Date of birth is not valid")
        return v

    @model_validator(mode="after")
    def checks(self):
        if not self.consent_clinic_share:
            raise ValueError("The patient must agree to share their record with the clinic")
        if self.id_type == "none":
            if self.id_number:
                raise ValueError("Leave the ID number empty when there is no document")
            return self
        if not self.id_number:
            raise ValueError("Enter the ID number")
        digits = normalise_id(self.id_number)
        ok = len(digits) in (10, 13, 17) if self.id_type == "nid" else len(digits) == 17
        if not digits.isdigit() or not ok:
            raise ValueError("NID has 10, 13 or 17 digits; a birth registration number has 17")
        return self


class PatientEditIn(RequestModel):
    area: str | None = Field(default=None, max_length=60)
    guardian_name: str | None = Field(default=None, min_length=2, max_length=80)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str | None) -> str | None:
        return _phone(v) if v else v


class PatientRequestIn(RequestModel):
    """Ask the holder of an existing record to share it with this clinic (FR-ORG-01/02)."""
    name: str = Name
    phone: str = Field(max_length=20)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _phone(v)


class PatientRowOut(ApiModel):
    tika_id: TikaId
    name: LocalisedName
    age_years: int
    sex: Sex
    area: str | None
    guardian_name: str | None
    phone_masked: str | None
    has_account: bool
    status: PersonStatus
    next: NextDoseOut | None


class PatientRequestOut(ApiModel):
    id: str
    name: str
    phone_masked: str | None
    sharing: Sharing
    added_at: datetime


class PatientsOut(ApiModel):
    clinic: OrgInfoOut
    total: int
    rows: list[PatientRowOut]
    requests: list[PatientRequestOut]


class PatientCreatedOut(ApiModel):
    status: Literal["created", "possible_duplicate"]
    patient: PatientRowOut | None = None
    candidates: list[DuplicateCandidateOut] = []


# ---------- family side ----------

class ShareRequestOut(ApiModel):
    id: str
    org_name: str
    org_type: Literal["clinic", "employer", "agency"]
    kind: Literal["employee", "client", "patient"]
    name_given: str
    group_label: str | None
    departs: date | None
    created_at: datetime
    # Which of my records it could be about: my own and those I manage.
    choices: list["ShareChoiceOut"]


class ShareChoiceOut(ApiModel):
    tika_id: TikaId
    name: LocalisedName
    is_me: bool


class AcceptIn(RequestModel):
    tika_id: TikaId


class ShareAnswerOut(ApiModel):
    id: str
    status: Literal["linked", "declined"]


ShareRequestOut.model_rebuild()
