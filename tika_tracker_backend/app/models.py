"""ORM models. They mirror supabase/migrations/*.sql, which is the source of truth for the schema."""
import uuid
from datetime import date, datetime
from datetime import time as dt_time

from pgvector.sqlalchemy import Vector
from sqlalchemy import (ARRAY, BigInteger, Boolean, Date, DateTime, Float, ForeignKey, ForeignKeyConstraint, Integer,
                        LargeBinary, MetaData, Text, Time, func)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(schema="tika")


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _fk_person(nullable: bool = False) -> Mapped:
    return mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id", ondelete="CASCADE"), nullable=nullable)


class Clinic(Base):
    __tablename__ = "clinic"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    ward: Mapped[str] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    services: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    phone: Mapped[str | None] = mapped_column(Text)
    hours: Mapped[str | None] = mapped_column(Text)


class Agency(Base):
    __tablename__ = "agency"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    licence: Mapped[str | None] = mapped_column(Text)


class Person(Base):
    __tablename__ = "person"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tika_id: Mapped[str] = mapped_column(Text, unique=True)
    name_bn: Mapped[str] = mapped_column(Text)
    name_en: Mapped[str] = mapped_column(Text)
    dob: Mapped[date] = mapped_column(Date)
    sex: Mapped[str] = mapped_column(Text)
    nid_hash: Mapped[str | None] = mapped_column(Text)
    brn_hash: Mapped[str | None] = mapped_column(Text)
    phone_hash: Mapped[str | None] = mapped_column(Text)
    phone_enc: Mapped[str | None] = mapped_column(Text)
    guardian_name: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text, default="bn")
    pregnant: Mapped[bool] = mapped_column(Boolean, default=False)
    area: Mapped[str | None] = mapped_column(Text)
    clinic_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.clinic.id"))
    status: Mapped[str] = mapped_column(Text, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Account(Base):
    __tablename__ = "account"
    id: Mapped[uuid.UUID] = _uuid_pk()
    phone_hash: Mapped[str] = mapped_column(Text, unique=True)
    role: Mapped[str] = mapped_column(Text)
    person_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id"))
    clinic_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.clinic.id"))
    agency_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.agency.id"))
    display_name: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # SRS 3.13: password sign-in, lockout, phone verification, organisation staff link, seeded demo accounts.
    password_hash: Mapped[str | None] = mapped_column(Text)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    org_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.organization.id"))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    phone_enc: Mapped[str | None] = mapped_column(Text)


class Otp(Base):
    __tablename__ = "otp"
    phone_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    code_hash: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)


class Relationship(Base):
    __tablename__ = "relationship"
    id: Mapped[uuid.UUID] = _uuid_pk()
    from_id: Mapped[uuid.UUID] = _fk_person()
    to_id: Mapped[uuid.UUID] = _fk_person()
    type: Mapped[str] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Permission(Base):
    __tablename__ = "permission"
    id: Mapped[uuid.UUID] = _uuid_pk()
    owner_id: Mapped[uuid.UUID] = _fk_person()
    viewer_id: Mapped[uuid.UUID] = _fk_person()
    level: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="active")
    alert_role: Mapped[str] = mapped_column(Text, default="none")
    requested_relation: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Consent(Base):
    __tablename__ = "consent"
    id: Mapped[uuid.UUID] = _uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk_person()
    scope: Mapped[str] = mapped_column(Text)
    granted_to: Mapped[str] = mapped_column(Text)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Course(Base):
    __tablename__ = "course"
    id: Mapped[uuid.UUID] = _uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk_person()
    type: Mapped[str] = mapped_column(Text)
    start_date: Mapped[date] = mapped_column(Date)
    rules_version: Mapped[str] = mapped_column(Text)
    facility_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.clinic.id"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Dose(Base):
    __tablename__ = "dose"
    id: Mapped[uuid.UUID] = _uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk_person()
    vaccine_code: Mapped[str] = mapped_column(Text)
    dose_no: Mapped[int] = mapped_column(Integer)
    date: Mapped[date] = mapped_column(Date)
    place: Mapped[str | None] = mapped_column(Text)
    batch: Mapped[str | None] = mapped_column(Text)
    product: Mapped[str | None] = mapped_column(Text)  # e.g. conjugate / polysaccharide for ACWY
    course_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.course.id", ondelete="SET NULL"))
    source: Mapped[str] = mapped_column(Text)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    # Added for SRS 3.15 (Release 2). Nullable on old rows.
    product_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.vaccine_product.id", ondelete="SET NULL"))
    lot_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.stock_lot.id", ondelete="SET NULL"))
    clinic_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.clinic.id", ondelete="SET NULL"))
    route: Mapped[str | None] = mapped_column(Text)
    site: Mapped[str | None] = mapped_column(Text)
    administered_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id", ondelete="SET NULL"))
    rules_version: Mapped[str] = mapped_column(Text, default="legacy")
    verification: Mapped[str] = mapped_column(Text, default="verified")   # verified | self_reported | imported
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VaccineDocument(Base):
    """FR-MYV-05: a certificate or card photo on a record, optionally tied to one dose. Never makes a dose verified."""
    __tablename__ = "vaccine_document"
    id: Mapped[uuid.UUID] = _uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk_person()
    dose_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.dose.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(Text)   # certificate | card
    file_name: Mapped[str] = mapped_column(Text)
    mime: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(Integer)
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id", ondelete="SET NULL"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Reminder(Base):
    __tablename__ = "reminder"
    id: Mapped[uuid.UUID] = _uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk_person()
    recipient_id: Mapped[uuid.UUID] = _fk_person()
    channel: Mapped[str] = mapped_column(Text, default="sms")
    kind: Mapped[str] = mapped_column(Text)
    vaccine_code: Mapped[str | None] = mapped_column(Text)
    dose_no: Mapped[int | None] = mapped_column(Integer)
    due_date: Mapped[date | None] = mapped_column(Date)
    send_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, default="queued")
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    body_bn: Mapped[str] = mapped_column(Text)
    body_en: Mapped[str] = mapped_column(Text)
    provider_ref: Mapped[str | None] = mapped_column(Text)
    dedupe_key: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Campaign(Base):
    __tablename__ = "campaign"
    id: Mapped[uuid.UUID] = _uuid_pk()
    vaccine_code: Mapped[str] = mapped_column(Text)
    title_bn: Mapped[str] = mapped_column(Text)
    title_en: Mapped[str] = mapped_column(Text)
    age_min_days: Mapped[int] = mapped_column(Integer)
    age_max_days: Mapped[int] = mapped_column(Integer)
    sex: Mapped[str | None] = mapped_column(Text)
    area: Mapped[str] = mapped_column(Text)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    cancel_reason: Mapped[str | None] = mapped_column(Text)


class CampaignFlag(Base):
    __tablename__ = "campaign_flag"
    campaign_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.campaign.id", ondelete="CASCADE"), primary_key=True)
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id", ondelete="CASCADE"), primary_key=True)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TravelGroup(Base):
    __tablename__ = "travel_group"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    agency_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.agency.id"))
    label: Mapped[str] = mapped_column(Text)
    departs: Mapped[date] = mapped_column(Date)
    size: Mapped[int] = mapped_column(Integer)


class TravelMember(Base):
    __tablename__ = "travel_member"
    group_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.travel_group.id", ondelete="CASCADE"), primary_key=True)
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id", ondelete="CASCADE"), primary_key=True)


class KbDocument(Base):
    __tablename__ = "kb_document"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    publisher: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    version_date: Mapped[date | None] = mapped_column(Date)
    reviewer: Mapped[str | None] = mapped_column(Text)
    checksum: Mapped[str] = mapped_column(Text)


class KbChunk(Base):
    __tablename__ = "kb_chunk"
    id: Mapped[uuid.UUID] = _uuid_pk()
    document_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.kb_document.id"))
    heading: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    embedding = mapped_column(Vector(1536), nullable=True)
    # tsv is a generated column; keyword search queries it with SQL in app/rag/retrieve.py.
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AssistantLog(Base):
    __tablename__ = "assistant_log"
    id: Mapped[uuid.UUID] = _uuid_pk()
    question: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    chunk_ids: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    answer: Mapped[str] = mapped_column(Text)
    route: Mapped[str] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    account_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    subject_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Handoff(Base):
    __tablename__ = "handoff"
    id: Mapped[uuid.UUID] = _uuid_pk()
    question_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.assistant_log.id"))
    person_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id"))
    clinic_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.clinic.id"))
    question: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="open")
    answer: Mapped[str | None] = mapped_column(Text)
    answered_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    target: Mapped[str | None] = mapped_column(Text)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ip: Mapped[str | None] = mapped_column(Text)


class AppSetting(Base):
    __tablename__ = "app_setting"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class DemoSimRegistry(Base):
    """DEMO ONLY: synthetic stand-in for the government phone-to-NID record (see services.nid_registry)."""
    __tablename__ = "demo_sim_registry"
    phone_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    nid_hash: Mapped[str] = mapped_column(Text)


class AssistantCache(Base):
    __tablename__ = "assistant_cache"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    language: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSONB, default=list)
    kb_version: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Organization(Base):
    """A clinic, employer or agency. Its staff see nothing until status is approved (SRS 3.11)."""
    __tablename__ = "organization"
    id: Mapped[uuid.UUID] = _uuid_pk()
    type: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    contact_name: Mapped[str] = mapped_column(Text)
    contact_phone_enc: Mapped[str | None] = mapped_column(Text)
    licence_no: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="pending")
    clinic_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.clinic.id"))
    agency_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.agency.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OrgDocument(Base):
    __tablename__ = "org_document"
    id: Mapped[uuid.UUID] = _uuid_pk()
    org_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.organization.id"))
    kind: Mapped[str] = mapped_column(Text)
    file_path: Mapped[str | None] = mapped_column(Text)
    file_name: Mapped[str | None] = mapped_column(Text)
    mime: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    content: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VerificationDecision(Base):
    __tablename__ = "verification_decision"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    org_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.organization.id"))
    officer_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    decision: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------- admin roles, plans and billing (SRS 3.11, 3.12) ----------

class AdminUser(Base):
    __tablename__ = "admin_user"
    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"), primary_key=True)
    admin_role: Mapped[str] = mapped_column(Text)
    two_factor_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Plan(Base):
    __tablename__ = "plan"
    code: Mapped[str] = mapped_column(Text, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    price_paisa: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str] = mapped_column(Text)
    owner_type: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Subscription(Base):
    __tablename__ = "subscription"
    __table_args__ = (ForeignKeyConstraint(["plan_code", "plan_version"], ["tika.plan.code", "tika.plan.version"]),)
    id: Mapped[uuid.UUID] = _uuid_pk()
    owner_person_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id"))
    owner_org_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.organization.id"))
    plan_code: Mapped[str] = mapped_column(Text)
    plan_version: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    granted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    grant_reason: Mapped[str | None] = mapped_column(Text)
    grant_ends_at: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Invoice(Base):
    __tablename__ = "invoice"
    id: Mapped[uuid.UUID] = _uuid_pk()
    number: Mapped[str] = mapped_column(Text, unique=True)
    subscription_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.subscription.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    amount_paisa: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text, default="open")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Payment(Base):
    __tablename__ = "payment"
    id: Mapped[uuid.UUID] = _uuid_pk()
    invoice_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.invoice.id"))
    method: Mapped[str] = mapped_column(Text)
    reference_id: Mapped[str] = mapped_column(Text)
    amount_paisa: Mapped[int] = mapped_column(Integer)
    paid_on: Mapped[date] = mapped_column(Date)
    proof_mime: Mapped[str | None] = mapped_column(Text)
    proof_content: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    status: Mapped[str] = mapped_column(Text, default="submitted")
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    reason: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OrgMember(Base):
    """SRS 3.14: an organisation's list entry (employee, client) or a clinic's sharing request (patient).
    Linked to a person only after that person accepts; the organisation sees nothing from the record before."""
    __tablename__ = "org_member"
    id: Mapped[uuid.UUID] = _uuid_pk()
    org_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.organization.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(Text)
    ref_no: Mapped[str | None] = mapped_column(Text)
    department: Mapped[str | None] = mapped_column(Text)
    group_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.travel_group.id", ondelete="CASCADE"))
    phone_hash: Mapped[str | None] = mapped_column(Text)
    phone_enc: Mapped[str | None] = mapped_column(Text)
    person_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(Text, default="invited")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    linked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# -------------------------------------------------------------------------- SRS 3.15 vaccine catalogue (R2)

class Disease(Base):
    __tablename__ = "disease"
    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name_en: Mapped[str] = mapped_column(Text)
    name_bn: Mapped[str] = mapped_column(Text)
    description_en: Mapped[str | None] = mapped_column(Text)
    description_bn: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Vaccine(Base):
    __tablename__ = "vaccine"
    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name_en: Mapped[str] = mapped_column(Text)
    name_bn: Mapped[str] = mapped_column(Text)
    generic_name: Mapped[str | None] = mapped_column(Text)
    abbreviation: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)
    bd_class: Mapped[str] = mapped_column(Text)
    route: Mapped[str | None] = mapped_column(Text)
    dose_amount: Mapped[float | None] = mapped_column(Float)
    dose_unit: Mapped[str | None] = mapped_column(Text)
    purpose_en: Mapped[str | None] = mapped_column(Text)
    purpose_bn: Mapped[str | None] = mapped_column(Text)
    mechanism_en: Mapped[str | None] = mapped_column(Text)
    mechanism_bn: Mapped[str | None] = mapped_column(Text)
    recommended_age_en: Mapped[str | None] = mapped_column(Text)
    contraindications_en: Mapped[str | None] = mapped_column(Text)
    precautions_en: Mapped[str | None] = mapped_column(Text)
    common_side_effects_en: Mapped[str | None] = mapped_column(Text)
    serious_reactions_en: Mapped[str | None] = mapped_column(Text)
    pregnancy_note_en: Mapped[str | None] = mapped_column(Text)
    breastfeeding_note_en: Mapped[str | None] = mapped_column(Text)
    storage_en: Mapped[str | None] = mapped_column(Text)
    cold_chain_en: Mapped[str | None] = mapped_column(Text)
    eligibility_en: Mapped[str | None] = mapped_column(Text)
    country_notes_en: Mapped[str | None] = mapped_column(Text)
    schedule_series: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    status: Mapped[str] = mapped_column(Text, default="draft")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_checked: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VaccineAntigen(Base):
    __tablename__ = "vaccine_antigen"
    vaccine_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="CASCADE"), primary_key=True)
    disease_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.disease.code", ondelete="RESTRICT"), primary_key=True)
    antigen_label: Mapped[str | None] = mapped_column(Text)


class VaccineProduct(Base):
    __tablename__ = "vaccine_product"
    id: Mapped[uuid.UUID] = _uuid_pk()
    vaccine_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="CASCADE"))
    brand: Mapped[str] = mapped_column(Text)
    manufacturer: Mapped[str | None] = mapped_column(Text)
    formulation: Mapped[str | None] = mapped_column(Text)
    presentation: Mapped[str | None] = mapped_column(Text)
    dose_volume: Mapped[str | None] = mapped_column(Text)
    licensed_bd: Mapped[str] = mapped_column(Text, default="unknown")
    status: Mapped[str] = mapped_column(Text, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Source(Base):
    __tablename__ = "source"
    id: Mapped[uuid.UUID] = _uuid_pk()
    organisation: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    published_on: Mapped[date | None] = mapped_column(Date)
    guideline_version: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str | None] = mapped_column(Text)
    checked_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VaccineSource(Base):
    __tablename__ = "vaccine_source"
    vaccine_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="CASCADE"), primary_key=True)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.source.id", ondelete="CASCADE"), primary_key=True)
    field_group: Mapped[str] = mapped_column(Text, primary_key=True)


class CatalogueChange(Base):
    __tablename__ = "catalogue_change"
    id: Mapped[uuid.UUID] = _uuid_pk()
    entity: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[str] = mapped_column(Text)
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, default="draft")
    drafted_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class VaccinePlan(Base):
    __tablename__ = "vaccine_plan"
    id: Mapped[uuid.UUID] = _uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk_person()
    vaccine_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(Text)   # interested | planned | deferred | declined | contraindicated
    set_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    note: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Notification(Base):
    __tablename__ = "notification"
    id: Mapped[uuid.UUID] = _uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id", ondelete="CASCADE"))
    person_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.person.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    title_en: Mapped[str] = mapped_column(Text)
    title_bn: Mapped[str] = mapped_column(Text)
    body_en: Mapped[str] = mapped_column(Text)
    body_bn: Mapped[str] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(Text)
    dedupe_key: Mapped[str] = mapped_column(Text, unique=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClinicVaccine(Base):
    __tablename__ = "clinic_vaccine"
    id: Mapped[uuid.UUID] = _uuid_pk()
    clinic_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.clinic.id", ondelete="CASCADE"))
    vaccine_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="RESTRICT"))
    availability: Mapped[str] = mapped_column(Text, default="available")
    price_paisa: Mapped[int | None] = mapped_column(Integer)
    admin_fee_paisa: Mapped[int | None] = mapped_column(Integer)
    epi_free: Mapped[bool] = mapped_column(Boolean, default=False)
    consultation_fee_paisa: Mapped[int | None] = mapped_column(Integer)
    package_price_paisa: Mapped[int | None] = mapped_column(Integer)
    discount_paisa: Mapped[int | None] = mapped_column(Integer)
    low_stock_threshold: Mapped[int] = mapped_column(Integer, default=10)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PriceSource(Base):
    __tablename__ = "price_source"
    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text, unique=True)
    url: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PriceObservation(Base):
    __tablename__ = "price_observation"
    id: Mapped[uuid.UUID] = _uuid_pk()
    vaccine_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="RESTRICT"))
    product_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.vaccine_product.id", ondelete="SET NULL"))
    brand_label: Mapped[str] = mapped_column(Text)
    formulation_note: Mapped[str | None] = mapped_column(Text)
    mapping_status: Mapped[str] = mapped_column(Text, default="to_verify")
    price_type: Mapped[str] = mapped_column(Text)
    currency: Mapped[str] = mapped_column(Text, default="BDT")
    price_min_paisa: Mapped[int] = mapped_column(Integer)
    price_max_paisa: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str] = mapped_column(Text, default="unknown")
    pack_size: Mapped[int | None] = mapped_column(Integer)
    includes_admin_fee: Mapped[str] = mapped_column(Text, default="unknown")
    price_source_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.price_source.id", ondelete="RESTRICT"))
    source_url: Mapped[str | None] = mapped_column(Text)
    source_note: Mapped[str | None] = mapped_column(Text)
    observed_on: Mapped[date] = mapped_column(Date)
    availability: Mapped[str] = mapped_column(Text, default="unknown")
    verification: Mapped[str] = mapped_column(Text, default="unverified")
    verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_note: Mapped[str | None] = mapped_column(Text)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VaccinePriceResearch(Base):
    __tablename__ = "vaccine_price_research"
    vaccine_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    checked_on: Mapped[date | None] = mapped_column(Date)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClinicPriceHistory(Base):
    __tablename__ = "clinic_price_history"
    id: Mapped[uuid.UUID] = _uuid_pk()
    clinic_vaccine_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.clinic_vaccine.id", ondelete="CASCADE"))
    price_paisa: Mapped[int | None] = mapped_column(Integer)
    admin_fee_paisa: Mapped[int | None] = mapped_column(Integer)
    consultation_fee_paisa: Mapped[int | None] = mapped_column(Integer)
    package_price_paisa: Mapped[int | None] = mapped_column(Integer)
    discount_paisa: Mapped[int | None] = mapped_column(Integer)
    epi_free: Mapped[bool] = mapped_column(Boolean)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClinicVaccineProduct(Base):
    __tablename__ = "clinic_vaccine_product"
    clinic_vaccine_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.clinic_vaccine.id", ondelete="CASCADE"), primary_key=True)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.vaccine_product.id", ondelete="CASCADE"), primary_key=True)


class StockLot(Base):
    __tablename__ = "stock_lot"
    id: Mapped[uuid.UUID] = _uuid_pk()
    clinic_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.clinic.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.vaccine_product.id", ondelete="RESTRICT"))
    lot_no: Mapped[str] = mapped_column(Text)
    manufactured_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date] = mapped_column(Date)
    supplier: Mapped[str | None] = mapped_column(Text)
    storage_note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="usable")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))


class StockTxn(Base):
    __tablename__ = "stock_txn"
    id: Mapped[uuid.UUID] = _uuid_pk()
    lot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.stock_lot.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)   # received, reserved, released, administered, wasted, adjusted, recalled
    quantity: Mapped[int] = mapped_column(Integer)
    dose_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.dose.id", ondelete="SET NULL"))
    reason: Mapped[str | None] = mapped_column(Text)
    actor: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClinicSession(Base):
    __tablename__ = "clinic_session"
    id: Mapped[uuid.UUID] = _uuid_pk()
    clinic_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.clinic.id", ondelete="CASCADE"))
    vaccine_code: Mapped[str | None] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="SET NULL"))
    date: Mapped[date | None] = mapped_column(Date)
    weekday: Mapped[int | None] = mapped_column(Integer)
    opens: Mapped[dt_time] = mapped_column(Time)
    closes: Mapped[dt_time] = mapped_column(Time)
    slot_minutes: Mapped[int] = mapped_column(Integer)
    capacity: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Appointment(Base):
    __tablename__ = "appointment"
    id: Mapped[uuid.UUID] = _uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk_person()
    clinic_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.clinic.id", ondelete="CASCADE"))
    vaccine_code: Mapped[str] = mapped_column(Text, ForeignKey("tika.vaccine.code", ondelete="RESTRICT"))
    slot_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    slot_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, default="booked")
    booked_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    reason: Mapped[str | None] = mapped_column(Text)
    dose_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.dose.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VaccineRequest(Base):
    __tablename__ = "vaccine_request"
    id: Mapped[uuid.UUID] = _uuid_pk()
    clinic_id: Mapped[str] = mapped_column(Text, ForeignKey("tika.clinic.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="pending")
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tika.account.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
