"""Ask Tika (FR-AST-01..04), emergency alert to the closest family member, hand-off to a health worker (FR-NEW-03)."""
import uuid
from typing import Literal

from pydantic import Field

from app.schemas.common import ApiModel, Language, RequestModel, TikaId


class AskIn(RequestModel):
    question: str = Field(min_length=2, max_length=500)
    subject_tika_id: TikaId | None = Field(default=None, description="Who the question is about; default: me")
    language: Language | None = None


class CitationOut(ApiModel):
    n: str
    title: str
    publisher: str | None
    url: str | None
    version_date: str | None


class AlertCandidateOut(ApiModel):
    """The closest family member who would get the emergency SMS (first on the record's alert list)."""
    name_en: str
    name_bn: str
    role: Literal["first", "escalation"]


class EmergencyOut(ApiModel):
    kind: Literal["emergency", "bite"]
    number: str
    helpline: str
    notify: AlertCandidateOut | None
    countdown_seconds: int = 10


class AskOut(ApiModel):
    kind: Literal["answer", "emergency", "off_topic", "no_info", "unavailable", "referral"]
    text: str
    language: Language
    citations: list[CitationOut] = []
    emergency: EmergencyOut | None = None
    handoff_offered: bool = False
    cached: bool = False
    log_id: str | None = None


class EmergencyAlertIn(RequestModel):
    subject_tika_id: TikaId | None = None
    log_id: uuid.UUID = Field(description="The emergency answer this alert follows (from POST /assistant/ask)")


class EmergencyAlertOut(ApiModel):
    status: Literal["sent", "already_sent", "no_recipient"]
    notified: AlertCandidateOut | None


class HandoffIn(RequestModel):
    question: str = Field(min_length=2, max_length=500)
    subject_tika_id: TikaId | None = None
    log_id: uuid.UUID | None = None


class HandoffOut(ApiModel):
    id: str
    clinic: str
