"""Organisation rosters and sharing requests (SRS 3.14, FR-ORG-01..08).

An organisation adds a person by name + mobile. That creates an `org_member` row in status "invited" and shows the
organisation nothing from any record. The family account whose phone matches sees the request, picks one of its own
records (self or managed) and accepts: the row links to that person and one scoped consent is granted. Removal ends
the sharing. Nothing here merges people; a request only ever links one existing record.
"""
from __future__ import annotations

import logging
import uuid

from cryptography.fernet import InvalidToken
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.deps import Actor
from app.models import Account, Agency, Clinic, Consent, OrgMember, Organization, Person, Reminder, TravelGroup, TravelMember
from app.security import decrypt_phone, encrypt_phone, mask_phone, phone_lookup_hash
from app.services.permissions import visible_owner_ids

log = logging.getLogger(__name__)
KIND_FOR = {"employer": "employee", "agency": "client", "clinic": "patient"}


# ---------- the caller's organisation ----------

def my_org(db: Session, actor: Actor) -> Organization:
    """The approved organisation of a clinic, employer or agency account (require_org_approved ran already)."""
    acc = actor.account
    org = db.get(Organization, acc.org_id) if acc.org_id else None
    if org is None and acc.role == "clinic" and acc.clinic_id:
        org = db.scalar(select(Organization).where(Organization.clinic_id == acc.clinic_id))
    if org is None and acc.role == "agency" and acc.agency_id:
        org = db.scalar(select(Organization).where(Organization.agency_id == acc.agency_id))
    if org is None or org.type != acc.role or org.status != "approved":
        raise HTTPException(403, "Your organisation is not approved yet")
    return org


def grantee(org: Organization) -> tuple[str, str]:
    """The consent an accepted request grants: (scope, granted_to)."""
    if org.type == "employer":
        return "employer_status", f"employer:{org.id}"
    if org.type == "agency":
        return "agency_status", f"agency:{org.agency_id}"
    return "clinic_share", f"clinic:{org.clinic_id}"


def member_of(db: Session, org: Organization, member_id: uuid.UUID, kind: str) -> OrgMember:
    """Same 404 for "no such entry" and "another organisation's entry" (FR-ORG-08)."""
    m = db.get(OrgMember, member_id)
    if m is None or m.org_id != org.id or m.kind != kind or m.status == "removed":
        raise HTTPException(404, "Not found")
    return m


# ---------- shared helpers ----------

def masked(phone_enc: str | None, label: str = "") -> str | None:
    if not phone_enc:
        return None
    try:
        return mask_phone(decrypt_phone(phone_enc))
    except InvalidToken:   # wrong PHONE_FERNET_KEY for this row: hide the number, keep the list working
        log.warning("phone of roster entry %s cannot be decrypted with the current key", label)
        return None


def sharing_states(db: Session, org: Organization, rows: list[OrgMember]) -> dict[uuid.UUID, str]:
    """waiting / shared / declined / stopped for each row, with one consent query."""
    scope, to = grantee(org)
    linked = [m.person_id for m in rows if m.status == "linked" and m.person_id]
    active = set(db.scalars(select(Consent.person_id).where(Consent.person_id.in_(linked), Consent.scope == scope,
                                                             Consent.granted_to == to, Consent.withdrawn_at.is_(None)))) if linked else set()
    out = {}
    for m in rows:
        if m.status == "invited":
            out[m.id] = "waiting"
        elif m.status == "declined":
            out[m.id] = "declined"
        else:
            out[m.id] = "shared" if m.person_id in active else "stopped"
    return out


def add_member(db: Session, actor: Actor, org: Organization, kind: str, name: str, phone: str, *, ref_no: str | None = None,
               department: str | None = None, group_id: str | None = None) -> OrgMember:
    """FR-ORG-01: a new entry waiting for the person's answer. The same mobile once per list (per group for clients)."""
    ph = phone_lookup_hash(phone)
    clash = select(OrgMember.id).where(OrgMember.org_id == org.id, OrgMember.kind == kind, OrgMember.phone_hash == ph,
                                       OrgMember.status.in_(("invited", "linked")))
    if group_id is not None:
        clash = clash.where(OrgMember.group_id == group_id)
    if db.scalar(clash) is not None:
        raise HTTPException(409, "This mobile number is already on your list")
    m = OrgMember(id=uuid.uuid4(), org_id=org.id, kind=kind, display_name=name.strip(), ref_no=(ref_no or None),
                  department=(department or None), group_id=group_id, phone_hash=ph, phone_enc=encrypt_phone(phone),
                  status="invited", created_by=actor.account.id)
    db.add(m)
    try:
        db.flush()
    except IntegrityError:   # a parallel request added the same number first
        db.rollback()
        raise HTTPException(409, "This mobile number is already on your list")
    audit(db, actor.label, f"roster.{kind}.add", str(m.id), actor.ip)
    mid, org_name = m.id, org.name
    db.commit()
    notify_request(db, mid, ph, org_name)
    return db.get(OrgMember, mid)


def notify_request(db: Session, member_id: uuid.UUID, phone_hash: str, org_name: str) -> int:
    """One SMS (and SMS-log line) when the number belongs to an account that has a record; otherwise the request
    simply waits until someone signs up with that number."""
    from app.services.reminders import send_once
    acc = db.scalar(select(Account).where(Account.phone_hash == phone_hash, Account.role == "family"))
    me = db.get(Person, acc.person_id) if acc and acc.person_id else None
    if me is None:
        return 0
    en = f"Tika Tracker: {org_name} asks you to share your vaccine status. Open the app to accept or decline."
    bn = f"টিকা ট্র্যাকার: {org_name} আপনার টিকার অবস্থা দেখতে চায়। অ্যাপ খুলে গ্রহণ বা প্রত্যাখ্যান করুন।"
    return int(send_once(db, Reminder(person_id=me.id, recipient_id=me.id, channel="sms", kind="share_request",
                                      send_at=clock.now(db), body_en=en, body_bn=bn, dedupe_key=f"share_request:{member_id}")))


def end_sharing(db: Session, org: Organization, m: OrgMember) -> None:
    """Removal ends what the entry unlocked: the consent (unless the person is still on another of this agency's
    groups) and, for a client, the travel-group membership."""
    now = clock.now(db)
    if m.kind == "client" and m.person_id:
        tm = db.get(TravelMember, (m.group_id, m.person_id))
        if tm is not None:
            db.delete(tm)
    if m.person_id and m.status == "linked":
        still = db.scalar(select(OrgMember.id).where(OrgMember.org_id == org.id, OrgMember.kind == m.kind,
                                                     OrgMember.person_id == m.person_id, OrgMember.status == "linked",
                                                     OrgMember.id != m.id))
        if still is None:
            scope, to = grantee(org)
            for c in db.scalars(select(Consent).where(Consent.person_id == m.person_id, Consent.scope == scope,
                                                     Consent.granted_to == to, Consent.withdrawn_at.is_(None))):
                c.withdrawn_at = now
    m.status, m.removed_at = "removed", now


def remove_member(db: Session, actor: Actor, org: Organization, m: OrgMember) -> None:
    end_sharing(db, org, m)
    audit(db, actor.label, f"roster.{m.kind}.remove", str(m.id), actor.ip)
    db.commit()


# ---------- family side: requests for my phone ----------

def _requests(db: Session, actor: Actor) -> list[tuple[OrgMember, Organization, TravelGroup | None]]:
    rows = db.execute(select(OrgMember, Organization, TravelGroup)
                      .join(Organization, Organization.id == OrgMember.org_id)
                      .outerjoin(TravelGroup, TravelGroup.id == OrgMember.group_id)
                      .where(OrgMember.phone_hash == actor.account.phone_hash, OrgMember.status == "invited",
                             Organization.status == "approved")
                      .order_by(OrgMember.created_at)).all()
    return [tuple(r) for r in rows]


def my_choices(db: Session, actor: Actor) -> list[Person]:
    """My own record and every record I manage (the ones I may share on someone's behalf)."""
    if actor.account.person_id is None:
        return []
    ids = [pid for pid, level in visible_owner_ids(db, actor.account.person_id) if level in ("self", "manage")]
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_(ids), Person.status == "active"))}
    return [people[i] for i in ids if i in people]


def requests_for(db: Session, actor: Actor):
    return _requests(db, actor), my_choices(db, actor)


def _pending(db: Session, actor: Actor, member_id: uuid.UUID) -> tuple[OrgMember, Organization]:
    m = db.scalar(select(OrgMember).where(OrgMember.id == member_id).with_for_update())
    org = db.get(Organization, m.org_id) if m else None
    if (m is None or m.status != "invited" or m.phone_hash != actor.account.phone_hash
            or org is None or org.status != "approved"):
        raise HTTPException(404, "Not found")
    return m, org


def accept(db: Session, actor: Actor, member_id: uuid.UUID, tika_id: str) -> OrgMember:
    """FR-ORG-02: link the request to one of my records and grant the scoped consent."""
    m, org = _pending(db, actor, member_id)
    person = next((p for p in my_choices(db, actor) if p.tika_id == tika_id), None)
    if person is None:
        raise HTTPException(404, "Record not found or not shared with you")
    dup = select(OrgMember.id).where(OrgMember.org_id == org.id, OrgMember.kind == m.kind, OrgMember.person_id == person.id,
                                     OrgMember.status == "linked")
    if m.group_id is not None:
        dup = dup.where(OrgMember.group_id == m.group_id)
    if db.scalar(dup) is not None:
        raise HTTPException(409, "This record is already on their list")
    scope, to = grantee(org)
    existing = db.scalar(select(Consent).where(Consent.person_id == person.id, Consent.scope == scope,
                                               Consent.granted_to == to, Consent.withdrawn_at.is_(None)))
    if existing is None:
        db.add(Consent(person_id=person.id, scope=scope, granted_to=to))
    if m.kind == "client" and db.get(TravelMember, (m.group_id, person.id)) is None:
        db.add(TravelMember(group_id=m.group_id, person_id=person.id))
    if m.kind == "patient":
        if person.clinic_id is None:   # the first clinic becomes the home clinic; a second one only adds its consent
            person.clinic_id = org.clinic_id
    m.person_id, m.status, m.linked_at = person.id, "linked", clock.now(db)
    audit(db, actor.label, f"share_request.accept.{m.kind}", person.tika_id, actor.ip)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This record is already on their list")
    return m


def decline(db: Session, actor: Actor, member_id: uuid.UUID) -> OrgMember:
    m, _ = _pending(db, actor, member_id)
    m.status = "declined"
    audit(db, actor.label, f"share_request.decline.{m.kind}", str(m.id), actor.ip)
    db.commit()
    return m


def grantee_names(db: Session, granted: list[str]) -> dict[str, str]:
    """Readable names for consent grantees (clinic:…, agency:…, employer:…), for Manage access (FR-ORG-07)."""
    out: dict[str, str] = {}
    clinics = [g.split(":", 1)[1] for g in granted if g.startswith("clinic:")]
    agencies = [g.split(":", 1)[1] for g in granted if g.startswith("agency:")]
    employers = []
    for g in granted:
        if g.startswith("employer:"):
            try:
                employers.append(uuid.UUID(g.split(":", 1)[1]))
            except ValueError:
                pass
    if clinics:
        out.update({f"clinic:{c.id}": c.name for c in db.scalars(select(Clinic).where(Clinic.id.in_(clinics)))})
    if agencies:
        out.update({f"agency:{a.id}": a.name for a in db.scalars(select(Agency).where(Agency.id.in_(agencies)))})
    if employers:
        out.update({f"employer:{o.id}": o.name for o in db.scalars(select(Organization).where(Organization.id.in_(employers)))})
    return out
