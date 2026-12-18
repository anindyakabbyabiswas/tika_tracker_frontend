"""Shared types for request and response schemas."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

TikaId = Annotated[str, Field(pattern=r"^TT-\d{4}-\d{4}$", examples=["TT-2017-0834"], description="Lifelong Tika ID")]
Sex = Literal["F", "M", "X"]
Language = Literal["bn", "en"]
Role = Literal["family", "clinic", "employer", "agency", "admin"]

# FR-SCH-04 statuses, plus "upcoming" for doses more than a week away.
DoseStatus = Literal["given", "upcoming", "due_soon", "due", "overdue", "missed"]
# Person-level status that drives the family tree colour.
PersonStatus = Literal["up_to_date", "due_soon", "due", "overdue"]
DoseSource = Literal["clinic", "scan", "self_report"]
AlertRole = Literal["first", "escalation"]
AccessLevel = Literal["self", "manage", "view", "clinic"]

# How a family member relates to the signed-in person.
Relation = Literal["self", "husband", "wife", "spouse", "son", "daughter", "child", "father", "mother", "parent",
                   "father_in_law", "mother_in_law", "parent_in_law", "brother", "sister", "sibling", "cared_for",
                   "caregiver", "linked"]


class ApiModel(BaseModel):
    """Base for responses: reads straight from ORM objects."""
    model_config = ConfigDict(from_attributes=True)


class RequestModel(BaseModel):
    """Base for request bodies: unknown fields are rejected."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LocalisedName(ApiModel):
    en: str
    bn: str
