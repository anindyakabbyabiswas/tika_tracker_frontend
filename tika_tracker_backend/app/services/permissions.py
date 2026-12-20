"""Who may see or manage a person's record (NFR-SEC-03, NFR-PRV-01, FR-FAM-02, FR-FAM-03).

Rules:
  family  - their own record;
          - a Permission row (owner = the record, viewer = them) that is active and not expired;
          - parent-to-minor rows (source "auto") stop working at 18: the young adult must invite again (FR-FAM-02).
  clinic  - people who have an active "clinic_share" consent for that clinic (a person may share with several clinics).
  agency  - never the full record; agencies only see a vaccination status through the agency endpoints.
  admin   - no access to health records (rules and knowledge base only).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.deps import Actor
from app.models import Consent, Organization, Permission, Person

ADULT_AGE = 18


@dataclass(frozen=True)
class Access:
    level: str  # self | manage | view | clinic | none

    @property
    def can_view(self) -> bool:
        return self.level != "none"

    @property
    def can_manage(self) -> bool:
        return self.level in ("self", "manage")


NONE = Access("none")


def age_years(dob: date, on: date) -> int:
    return on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))


def permission_valid(perm: Permission, owner: Person, today: date, now: datetime) -> bool:
    if perm.status != "active":
        return False
    if perm.expires_at is not None and perm.expires_at <= now:
        return False
    if perm.source == "auto" and age_years(owner.dob, today) >= ADULT_AGE:
        return False  # parental management ends at 18 (FR-FAM-02)
    return True


def has_consent(db: Session, person_id: uuid.UUID, scope: str, granted_to: str) -> bool:
    return db.scalar(select(Consent.id).where(Consent.person_id == person_id, Consent.scope == scope,
                                              Consent.granted_to == granted_to, Consent.withdrawn_at.is_(None))
                     .limit(1)) is not None


def org_approved(db: Session, account) -> bool:
    """Clinic, employer and agency staff act only for an organisation an admin has approved (SRS 3.11, FR-ADM-03).
    Suspension takes effect at once because this is checked on every request."""
    if account.org_id is not None:
        org = db.get(Organization, account.org_id)
        return org is not None and org.type == account.role and org.status == "approved"
    if account.role == "clinic" and account.clinic_id:
        cond = Organization.clinic_id == account.clinic_id
    elif account.role == "agency" and account.agency_id:
        cond = Organization.agency_id == account.agency_id
    else:
        return False
    return db.scalar(select(Organization.status).where(cond)) == "approved"


def access_for(db: Session, actor: Actor, person: Person) -> Access:
    acc = actor.account
    if acc.role == "family":
        if acc.person_id is None:
            return NONE
        if acc.person_id == person.id:
            return Access("self")
        perm = db.scalar(select(Permission).where(Permission.owner_id == person.id, Permission.viewer_id == acc.person_id))
        if perm and permission_valid(perm, person, clock.today(db), clock.now(db)):
            return Access(perm.level)
        return NONE
    if acc.role == "clinic":
        if org_approved(db, acc) and person.status == "active" and has_consent(db, person.id, "clinic_share", f"clinic:{acc.clinic_id}"):
            return Access("clinic")
        return NONE
    return NONE


def visible_owner_ids(db: Session, viewer_person_id: uuid.UUID) -> list[tuple[uuid.UUID, str]]:
    """(person id, level) of every record this family member can currently open, themselves included."""
    today, now = clock.today(db), clock.now(db)
    rows = db.execute(select(Permission, Person).join(Person, Person.id == Permission.owner_id)
                      .where(Permission.viewer_id == viewer_person_id)).all()
    out = [(viewer_person_id, "self")]
    out += [(person.id, perm.level) for perm, person in rows if permission_valid(perm, person, today, now)]
    return out
