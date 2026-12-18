"""Accounts and sign-in (SRS 3.13, FR-ACC-01..07) and phone verification by OTP (FR-REG-02)."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.common import ApiModel, RequestModel, Role

Phone = Annotated[str, Field(min_length=10, max_length=20, examples=["01700000001"])]
Password = Annotated[str, Field(min_length=1, max_length=128)]
# Accounts anyone can create from a panel. Admin accounts are created only by the seed or another admin.
OpenRole = Literal["family", "clinic", "employer", "agency"]


class RegisterIn(RequestModel):
    phone: Phone
    password: Password
    display_name: Annotated[str, Field(min_length=2, max_length=80)]
    role: OpenRole


class LoginIn(RequestModel):
    phone: Phone
    password: Password
    panel: Role


class PasswordIn(RequestModel):
    current_password: Password
    new_password: Password


class TokenOut(ApiModel):
    token: str
    role: Role


class OrgBrief(ApiModel):
    id: str
    type: str
    name: str
    status: str


class MeAccountOut(ApiModel):
    display_name: str
    role: Role
    phone_masked: str | None = None
    phone_verified: bool
    tika_id: str | None = None
    clinic_id: str | None = None
    agency_id: str | None = None
    admin_role: str | None = None
    org: OrgBrief | None = None
    created_at: datetime


class DemoAccountOut(ApiModel):
    phone: str
    display_name: str
    role: Role
    detail: str | None = None


class DemoAccountsOut(ApiModel):
    password: str
    accounts: list[DemoAccountOut]


class OtpOut(ApiModel):
    sent: bool
    demo_code: str | None = None


class VerifyIn(RequestModel):
    code: Annotated[str, Field(pattern=r"^\d{6}$")]


class VerifiedOut(ApiModel):
    phone_verified: bool
