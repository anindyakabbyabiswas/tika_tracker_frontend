"""Registration (FR-REG-01/04/06), family links and invites (FR-FAM-01/03), consent (FR-REG-05)."""
from datetime import date
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.schemas.common import ApiModel, LocalisedName, RequestModel, Sex, TikaId
from app.schemas.person import PersonOut
from app.security import normalise_id

IdType = Literal["nid", "brn", "none"]
# How the new person relates to the person registering them. "self" is the account holder's own record.
NewRelation = Literal["self", "child", "spouse", "parent", "sibling", "cared_for"]
LinkRelation = Literal["child", "spouse", "parent", "sibling", "cared_for"]


class RegisterIn(RequestModel):
    name_en: str = Field(min_length=2, max_length=80, examples=["Rafi Akter"])
    name_bn: str = Field(min_length=2, max_length=80, examples=["রাফি আক্তার"])
    dob: date
    sex: Sex
    id_type: IdType
    id_number: str | None = Field(default=None, max_length=40, description="NID (10/13/17 digits) or BRN (17 digits)")
    relation: NewRelation
    phone: str | None = Field(default=None, max_length=20,
                              description="relation=self: the phone just verified by OTP. Another adult: their own "
                                          "mobile (optional), so they can later take over the record with it and their NID")
    consent_family_share: bool = Field(description="Share this record with linked family members")
    consent_clinic_share: bool = Field(default=True, description="Let the chosen clinics see this record")
    clinic_ids: list[str] = Field(default_factory=list, max_length=5,
                                  description="Approved clinics (GET /clinics) the person goes to; one or several. The first is the home clinic")
    their_consent: bool = Field(default=False, description="For another adult: they agreed, in person, to be managed by you")
    confirm_new: bool = Field(default=False, description="Create even though the duplicate check found a possible match")

    @field_validator("dob")
    @classmethod
    def dob_in_range(cls, v: date) -> date:
        if v > date.today() or v.year < date.today().year - 120:
            raise ValueError("Date of birth is not valid")
        return v

    @model_validator(mode="after")
    def id_matches_type(self):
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


class DuplicateCandidateOut(ApiModel):
    """For someone already in my family: their name and Tika ID. For anyone else only initials, birth year and area,
    so the check cannot be used to look people up by NID or by name and birth date. An ID match outside my family
    shows nothing identifying at all."""
    tika_id: TikaId | None
    name: LocalisedName
    birth_year: int
    area: str | None
    score: float
    reason: Literal["id", "name_dob"]
    in_my_family: bool


class RegisterOut(ApiModel):
    status: Literal["created", "claimed", "possible_duplicate"]
    person: PersonOut | None = None
    candidates: list[DuplicateCandidateOut] = []


class LinkIn(RequestModel):
    """Ask to link an existing record (the "same person" answer in the duplicate dialog) or invite an adult by phone."""
    tika_id: TikaId | None = None
    phone: str | None = Field(default=None, max_length=20)
    relation: LinkRelation

    @model_validator(mode="after")
    def one_target(self):
        if (self.tika_id is None) == (self.phone is None):
            raise ValueError("Give either a Tika ID or a phone number")
        return self


class LinkOut(ApiModel):
    status: Literal["already_linked", "pending", "invited"]
    message: str


class LinkRequestOut(ApiModel):
    id: str
    from_name: LocalisedName
    for_tika_id: TikaId
    level: Literal["manage", "view"]
    relation: str | None


ConsentScope = Literal["family_share", "clinic_share", "agency_status", "employer_status", "manage", "view"]
# Person-to-person access ("manage"/"view") is granted only by accepting a link request, so Consent and Permission
# never disagree; this endpoint grants sharing with family, a clinic or an agency.
GrantScope = Literal["family_share", "clinic_share", "agency_status"]


class ConsentIn(RequestModel):
    tika_id: TikaId
    scope: GrantScope
    granted_to: str = Field(pattern=r"^(linked_family|clinic:[a-z0-9-]+|agency:[a-z0-9-]+)$")

    @model_validator(mode="after")
    def grantee_fits_scope(self):
        want = {"family_share": "linked_family", "clinic_share": "clinic:", "agency_status": "agency:"}[self.scope]
        if not self.granted_to.startswith(want):
            raise ValueError("This kind of consent cannot be given to that recipient")
        return self


class ConsentOut(ApiModel):
    id: str
    scope: ConsentScope
    granted_to: str
    grantee_name: str | None = None   # the clinic, agency or employer by name (FR-ORG-07)
    granted_at: str
    withdrawn_at: str | None
