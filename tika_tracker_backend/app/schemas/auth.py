"""Phone sign-in (FR-REG-02)."""
from typing import Annotated

from pydantic import Field

from app.schemas.common import ApiModel, RequestModel, Role

Phone = Annotated[str, Field(min_length=10, max_length=20, examples=["01700000001"])]


class OtpIn(RequestModel):
    phone: Phone


class OtpOut(ApiModel):
    sent: bool
    demo_code: str | None = None


class VerifyIn(RequestModel):
    phone: Phone
    code: Annotated[str, Field(pattern=r"^\d{6}$")]


class TokenOut(ApiModel):
    token: str
    role: Role
    new_account: bool
    tika_id: str | None = None
    clinic_id: str | None = None
    agency_id: str | None = None
