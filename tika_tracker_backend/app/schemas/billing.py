"""Admin panel, plans and manual payments (SRS 3.11, 3.12). Money goes out in Taka (float) and comes in as Decimal."""
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import ApiModel, LocalisedName, RequestModel, TikaId

AdminRole = Literal["super_admin", "verification_officer", "finance_officer", "content_reviewer"]
PlanCode = Literal["family_plus", "clinic", "employer", "pilgrimage"]
GrantReason = Literal["pilot", "demo", "ngo_sponsor", "telco_sponsor", "hardship", "partner"]
Method = Literal["bank_draft", "bank_transfer", "cheque", "mobile_wallet"]
SubState = Literal["trial", "pending_payment", "active", "past_due", "suspended", "cancelled"]
Reason = Field(min_length=3, max_length=300)


class AdminMeOut(ApiModel):
    admin_role: AdminRole
    display_name: str


class PlanOut(ApiModel):
    code: PlanCode
    version: int
    name: str
    price: float
    unit: Literal["month", "worker_month", "traveller"]
    owner_type: Literal["person", "clinic", "employer", "agency"]
    active: bool


class PlanPriceIn(RequestModel):
    price: Decimal = Field(ge=0, le=100_000, decimal_places=2)
    name: str | None = Field(default=None, min_length=2, max_length=40)


class SubscriptionOut(ApiModel):
    id: str
    owner_kind: Literal["person", "org"]
    owner_name: str
    owner_ref: str
    plan_code: PlanCode
    plan_name: str
    state: SubState
    source: Literal["payment", "invoice", "admin_grant", "trial"]
    period_start: date | None
    period_end: date | None
    grant_reason: GrantReason | None
    grant_ends_at: date | None


class GrantIn(RequestModel):
    """FR-BIL-10: exactly one owner: a person by Tika ID (family plan) or an organisation."""
    tika_id: TikaId | None = None
    org_id: str | None = Field(default=None, max_length=40)
    plan_code: PlanCode
    reason: GrantReason
    ends_at: date | None = None

    @model_validator(mode="after")
    def one_owner(self):
        if (self.tika_id is None) == (self.org_id is None):
            raise ValueError("Choose one person or one organisation")
        return self


class ReasonIn(RequestModel):
    reason: str = Reason


class StateIn(RequestModel):
    state: SubState
    reason: str = Reason


class DocOut(ApiModel):
    id: str
    kind: str
    file_name: str | None
    mime: str | None
    size_bytes: int | None
    uploaded_at: datetime


class DecisionOut(ApiModel):
    decision: str
    reason: str | None
    at: datetime


class OrgOut(ApiModel):
    id: str
    type: Literal["clinic", "employer", "agency"]
    name: str
    address: str | None
    contact_name: str
    contact_phone_masked: str | None
    licence_no: str | None
    status: Literal["pending", "info_requested", "approved", "rejected", "suspended"]
    created_at: datetime
    plan: SubscriptionOut | None
    documents: list[DocOut] = []
    decisions: list[DecisionOut] = []


class ApprovePlanIn(RequestModel):
    """FR-BIL-11: activate a plan in the same step as the approval, with no payment."""
    plan_code: PlanCode
    mode: Literal["complimentary", "trial"]
    days: int | None = Field(default=None, ge=1, le=365)

    @model_validator(mode="after")
    def trial_needs_days(self):
        if self.mode == "trial" and self.days is None:
            raise ValueError("A trial needs a number of days")
        return self


class DecisionIn(RequestModel):
    decision: Literal["approve", "reject", "request_info", "suspend", "reactivate"]
    reason: str | None = Field(default=None, max_length=300)
    plan: ApprovePlanIn | None = None

    @model_validator(mode="after")
    def rules(self):
        if self.decision in ("reject", "request_info", "suspend") and not (self.reason and len(self.reason.strip()) >= 3):
            raise ValueError("Give a reason")
        if self.plan is not None and self.decision != "approve":
            raise ValueError("A plan can only be started with an approval")
        return self


class PaymentBriefOut(ApiModel):
    id: str
    method: Method
    reference_id: str
    amount: float
    paid_on: date
    status: Literal["submitted", "verified", "rejected"]
    reason: str | None
    has_proof: bool
    created_at: datetime


class InvoiceOut(ApiModel):
    id: str
    number: str
    owner_name: str
    plan_code: PlanCode
    plan_name: str
    quantity: int
    amount: float
    status: Literal["open", "pending_verification", "paid", "void"]
    created_at: datetime
    paid_at: datetime | None
    payments: list[PaymentBriefOut] = []


class PaymentOut(PaymentBriefOut):
    invoice_id: str
    invoice_number: str
    invoice_amount: float
    owner_name: str
    plan_name: str


class MarkPaidIn(RequestModel):
    method: Method
    reference_id: str = Field(min_length=3, max_length=60)
    paid_on: date


class InvoiceIn(RequestModel):
    plan_code: PlanCode


class BillingMeOut(ApiModel):
    owner_kind: Literal["person", "org"]
    owner_name: str
    org_status: str | None
    plan: SubscriptionOut | None
    invoices: list[InvoiceOut]
    plans: list[PlanOut]


class PersonFoundOut(ApiModel):
    """FR-ADM-05 (search part): account facts only. No dose data."""
    tika_id: str
    name: LocalisedName
    birth_year: int
    has_account: bool
    family_links: int
    consents: int
    plan: SubscriptionOut | None


class OverviewOut(ApiModel):
    pending_orgs: int
    info_requested_orgs: int
    active_orgs: dict[str, int]
    paying: int
    granted: int
    trials: int
    mrr: float
    payments_waiting: int
    payments_rejected: int
    sms_sent_30d: int
    sms_cost_30d: float
    open_handoffs: int
    grants_ending_7d: int
