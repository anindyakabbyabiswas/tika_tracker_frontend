"""Create people, link families and record consent (FR-REG-01..06, FR-FAM-01..03).

Edges in `relationship` read "from is TYPE of to" (Rina --parent--> Rafi). Access lives in `permission`
(owner = the record, viewer = who may open it). A parent's access to a child is source="auto" and ends at 18;
every adult-to-adult link is source="invite" and needs the record owner's consent.
"""
from __future__ import annotations

import secrets
import time
import uuid
from collections import defaultdict, deque

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.deps import Actor
from app.models import Account, Clinic, Consent, Permission, Person, Relationship
from app.schemas.registration import RegisterIn
from app.security import encrypt_phone, hash_identifier, normalise_phone, phone_lookup_hash
from app.services.nid_registry import phone_registered_to
from app.services.duplicate import Candidate, Probe, find_candidates
from app.services.permissions import ADULT_AGE, age_years, permission_valid, visible_owner_ids

# relation of the new person to me -> (edge me->new, edge new->me)
EDGES = {
    "child": ("parent", "child"),
    "spouse": ("spouse", "spouse"),
    "parent": ("child", "parent"),
    "sibling": ("sibling", "sibling"),
    "cared_for": ("caregiver", "cared_for"),
}


# Duplicate checks disclose that a record exists, so each account gets a limited number per hour.
CHECKS_PER_HOUR = 20
_checks: dict[uuid.UUID, deque[float]] = defaultdict(deque)


def _rate_limit(account_id: uuid.UUID) -> None:
    q, now = _checks[account_id], time.monotonic()
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= CHECKS_PER_HOUR:
        raise HTTPException(429, "Too many registrations in an hour. Try again later.")
    q.append(now)


def commit_or_409(db: Session) -> None:
    """Two requests racing on a unique key (same NID, same link, same Tika ID): the second one gets a 409."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This was just saved by another request. Refresh and check before trying again.")


def new_tika_id(db: Session) -> str:
    for _ in range(20):
        tid = f"TT-{secrets.randbelow(9000) + 1000:04d}-{secrets.randbelow(10000):04d}"
        if db.scalar(select(Person.id).where(Person.tika_id == tid)) is None:
            return tid
    raise HTTPException(503, "Could not issue a Tika ID; try again")


def link(db: Session, a: Person, b: Person, a_to_b: str, b_to_a: str, account_id: uuid.UUID | None) -> None:
    for f, t, typ in ((a, b, a_to_b), (b, a, b_to_a)):
        exists = db.scalar(select(Relationship.id).where(Relationship.from_id == f.id, Relationship.to_id == t.id,
                                                         Relationship.type == typ))
        if exists is None:
            db.add(Relationship(from_id=f.id, to_id=t.id, type=typ, verified=False, created_by=account_id))


def my_person(db: Session, actor: Actor) -> Person:
    if actor.account.person_id is None:
        raise HTTPException(409, "Register yourself first")
    return db.get(Person, actor.account.person_id)


def candidates_for(db: Session, body: RegisterIn, me: Person | None, id_hash: str | None) -> list[Candidate]:
    parent_names = [me.name_en, me.name_bn] if me is not None and body.relation == "child" else []
    return find_candidates(db, Probe([body.name_en, body.name_bn], body.dob, parent_names, id_hash))


def claimable(db: Session, acc: Account, body: RegisterIn, found: list[Candidate]) -> tuple[Person, str] | None:
    """An adult whose record a relative created takes it over (no copy, no merge). They sign up for themselves with
    the phone they just verified by OTP and their NID, the NID matches the record, the date of birth matches, no
    account owns the record yet, and the phone is vouched for by one of:
      "stored":   it is the mobile the relative saved on the record, or
      "registry": the government phone-to-NID record says this number is registered to this NID (nid_registry).
    Returns (record, route) or None."""
    if acc.phone_verified_at is None:   # SRS 3.13: a password alone does not prove the account owns this phone
        return None
    if body.relation != "self" or body.id_type != "nid" or not body.phone:
        return None
    ids = [c.person for c in found if c.reason == "id"]
    if len(ids) != 1:
        return None
    p = ids[0]
    if p.dob != body.dob or p.status != "active" or p.nid_hash is None:
        return None
    if db.scalar(select(Account.id).where(Account.person_id == p.id)) is not None:
        return None
    if p.phone_hash is not None and p.phone_hash == acc.phone_hash:
        return p, "stored"
    if phone_registered_to(db, body.phone, p.nid_hash):
        return p, "registry"
    return None


def guardian_claimable(db: Session, acc: Account, body: RegisterIn, found: list[Candidate]) -> Person | None:
    """FR-ORG-09: a parent takes over the record of a child a clinic registered. The BRN and date of birth match one
    record, the record's stored mobile is this account's OTP-verified phone, and nobody manages it yet. This links
    the record to the parent; it never copies or merges."""
    if acc.phone_verified_at is None or body.relation != "child" or body.id_type != "brn":
        return None
    ids = [c.person for c in found if c.reason == "id"]
    if len(ids) != 1:
        return None
    p = ids[0]
    if p.dob != body.dob or p.status != "active" or p.phone_hash is None or p.phone_hash != acc.phone_hash:
        return None
    if db.scalar(select(Account.id).where(Account.person_id == p.id)) is not None:
        return None
    if db.scalar(select(Permission.id).where(Permission.owner_id == p.id, Permission.level == "manage",
                                             Permission.status == "active")) is not None:
        return None
    return p


def register(db: Session, actor: Actor, body: RegisterIn) -> tuple[Person | None, list[Candidate], set[uuid.UUID], bool]:
    """Returns (person, candidates, ids already in my family, claimed). Creates nothing when the check flags a match
    and the user has not answered "create a new record"; never creates a second record for the same NID/BRN.
    `claimed` is True when an existing record was handed to its owner instead (see `claimable`)."""
    acc = actor.account
    today = clock.today(db)
    age = age_years(body.dob, today)
    if body.relation == "self":
        if acc.person_id is not None:
            raise HTTPException(409, "You already have a Tika record")
        if not body.phone or phone_lookup_hash(body.phone) != acc.phone_hash:
            raise HTTPException(422, "Use the phone number you signed in with")
        me = None
    else:
        me = my_person(db, actor)
        if body.relation == "child" and age >= ADULT_AGE:
            raise HTTPException(422, "A child must be under 18. Add an adult as a family member instead.")
        if body.relation != "child" and age >= ADULT_AGE and not body.their_consent:
            raise HTTPException(422, "An adult must agree before you manage their record")
        if body.relation != "child" and age < ADULT_AGE:
            raise HTTPException(422, "Add a person under 18 as a child")
        if body.phone and body.relation == "child":
            raise HTTPException(422, "A child's record uses the parent's phone")
    if body.phone:
        try:
            normalise_phone(body.phone)
        except ValueError as e:
            raise HTTPException(422, str(e))

    _rate_limit(acc.id)
    id_hash = hash_identifier(body.id_type, body.id_number) if body.id_type != "none" else None
    found = candidates_for(db, body, me, id_hash)
    mine = {pid for pid, _ in visible_owner_ids(db, me.id)} if me else set()
    if (claim := claimable(db, acc, body, found)) is not None:
        owned, route = claim
        acc.person_id, acc.display_name = owned.id, owned.name_en
        if route == "registry":  # the verified number becomes the record's own contact number
            owned.phone_hash, owned.phone_enc = acc.phone_hash, encrypt_phone(body.phone)
        audit(db, actor.label, f"person.claim.{route}", owned.tika_id, actor.ip)
        commit_or_409(db)
        return owned, [], set(), True
    if me is not None and (child := guardian_claimable(db, acc, body, found)) is not None:
        link(db, me, child, "parent", "child", acc.id)
        db.add(Permission(owner_id=child.id, viewer_id=me.id, level="manage", source="auto", alert_role="first"))
        if body.consent_family_share:
            grant_consent(db, child, "family_share", "linked_family")
        audit(db, actor.label, "person.claim.guardian", child.tika_id, actor.ip)
        commit_or_409(db)
        return child, [], set(), True
    if found and (not body.confirm_new or any(c.reason == "id" for c in found)):
        # Log which records this check pointed at, even when the response shows nothing identifying.
        for c in found:
            audit(db, actor.label, "person.duplicate_match", c.person.tika_id, actor.ip)
        db.commit()
        return None, found, mine, False

    chosen = _chosen_clinics(db, body, me)
    p = Person(id=uuid.uuid4(), tika_id=new_tika_id(db), name_en=body.name_en, name_bn=body.name_bn, dob=body.dob,
               sex=body.sex, nid_hash=id_hash if body.id_type == "nid" else None,
               brn_hash=id_hash if body.id_type == "brn" else None, language="bn",
               guardian_name=me.name_en if me is not None and body.relation == "child" else None,
               area=_relative_area(db, me, chosen), clinic_id=chosen[0] if chosen else None)
    if body.relation == "self":
        p.phone_hash, p.phone_enc = acc.phone_hash, encrypt_phone(body.phone)
        p.area = db.get(Clinic, chosen[0]).ward if chosen else None
    elif body.phone:
        # The adult's own mobile: with their NID it lets them take over this record later (`claimable`).
        p.phone_hash, p.phone_enc = phone_lookup_hash(body.phone), encrypt_phone(body.phone)
    db.add(p)
    db.flush()

    consents: list[tuple[str, str]] = []
    if body.consent_family_share:
        consents.append(("family_share", "linked_family"))
    if body.consent_clinic_share:
        consents += [("clinic_share", f"clinic:{c}") for c in chosen]   # one consent per clinic the person picked
    if body.relation == "self":
        acc.person_id, acc.display_name = p.id, body.name_en
    else:
        mine_edge, theirs_edge = EDGES[body.relation]
        link(db, me, p, mine_edge, theirs_edge, acc.id)
        if body.relation == "child":
            db.add(Permission(owner_id=p.id, viewer_id=me.id, level="manage", source="auto", alert_role="first"))
        else:
            db.add(Permission(owner_id=p.id, viewer_id=me.id, level="manage", source="invite", alert_role="first"))
            consents.append(("manage", f"person:{me.tika_id}"))
    for scope, to in consents:
        grant_consent(db, p, scope, to)
    audit(db, actor.label, "person.create", p.tika_id, actor.ip)
    commit_or_409(db)
    return p, [], mine, False


def _chosen_clinics(db: Session, body, me: Person | None) -> list[str]:
    """The clinics the person picked (approved ones only, first = home clinic). With no pick, a relative added by a
    signed-in member inherits that member's home clinic; a person registering themselves gets none: nothing is assumed."""
    from app.routers.clinic_directory import approved_clinic_ids
    picked = list(dict.fromkeys(body.clinic_ids))
    if picked:
        if not set(picked) <= approved_clinic_ids(db):
            raise HTTPException(422, "Choose a clinic from the list")
        return picked
    if body.relation != "self" and me is not None and me.clinic_id:
        return [me.clinic_id]
    return []


# ---------- links and invites ----------

def request_link(db: Session, actor: Actor, target: Person, relation: str) -> str:
    """Ask the record's owner (or the adult managing a child) to let me see it. Never links on its own."""
    me = my_person(db, actor)
    if target.id == me.id or target.id in {pid for pid, _ in visible_owner_ids(db, me.id)}:
        return "already_linked"
    perm = db.scalar(select(Permission).where(Permission.owner_id == target.id, Permission.viewer_id == me.id))
    level = "manage" if relation == "child" else "view"
    if perm is None:
        db.add(Permission(owner_id=target.id, viewer_id=me.id, level=level, source="invite", status="pending",
                          alert_role="escalation", requested_relation=relation))
    elif perm.status == "pending":
        return "pending"  # one open request at a time
    elif perm.status == "revoked" or not permission_valid(perm, target, clock.today(db), clock.now(db)):
        # Declined, withdrawn, or a parent's access that ended at 18: the owner must agree again.
        perm.status, perm.level, perm.source, perm.requested_relation = "pending", level, "invite", relation
    # The claimed relation is stored on the request; family edges are written only when it is accepted.
    audit(db, actor.label, "link.request", target.tika_id, actor.ip)
    commit_or_409(db)
    return "pending"


def account_person_by_phone(db: Session, phone: str) -> Person | None:
    acc = db.scalars(select(Account).where(Account.phone_hash == phone_lookup_hash(phone))).one_or_none()
    return db.get(Person, acc.person_id) if acc and acc.person_id else None


def pending_requests_for(db: Session, actor: Actor) -> list[tuple[Permission, Person, Person]]:
    """Requests I can answer: for my own record, or for a child whose record I manage. (perm, requester, record)."""
    me = my_person(db, actor)
    today = clock.today(db)
    levels = dict(visible_owner_ids(db, me.id))
    rows = db.execute(select(Permission).where(Permission.owner_id.in_([pid for pid, lvl in levels.items() if lvl in ("self", "manage")]),
                                               Permission.status == "pending")).scalars().all()
    if not rows:
        return []
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_({r.viewer_id for r in rows} | {r.owner_id for r in rows})))}
    # An adult answers for their own record; only a minor's record can be answered by the parent managing it.
    return [(r, people[r.viewer_id], people[r.owner_id]) for r in rows
            if levels[r.owner_id] == "self" or age_years(people[r.owner_id].dob, today) < ADULT_AGE]


def answer_request(db: Session, actor: Actor, request_id: uuid.UUID, accept: bool) -> None:
    mine = {r.id: (r, req, rec) for r, req, rec in pending_requests_for(db, actor)}
    if request_id not in mine:
        raise HTTPException(404, "Request not found")
    perm, requester, record = mine[request_id]
    perm.status = "active" if accept else "revoked"
    if accept:
        grant_consent(db, record, perm.level, f"person:{requester.tika_id}")
        if age_years(record.dob, clock.today(db)) < ADULT_AGE:
            perm.source = "auto"  # given on a minor's behalf: ends at 18, then the young adult decides (FR-FAM-02)
        if perm.requested_relation:
            mine_edge, theirs_edge = EDGES[perm.requested_relation]
            link(db, requester, record, mine_edge, theirs_edge, actor.account.id)
    audit(db, actor.label, "link.accept" if accept else "link.decline", record.tika_id, actor.ip)
    commit_or_409(db)


def _relative_area(db: Session, me: Person | None, chosen: list[str]) -> str | None:
    """Where a person registered by someone else lives. Taken from the registrant, except an address abroad: a son or
    daughter registered by a father working in Dubai does not live in Dubai, so that is never inherited. Then the
    ward of the first chosen clinic, else unknown (shown as nothing)."""
    if me is not None and me.area and "abroad" not in me.area.lower():
        return me.area
    clinic = db.get(Clinic, chosen[0]) if chosen else None
    return clinic.ward if clinic else None


# ---------- consent ----------

def grant_consent(db: Session, record: Person, scope: str, granted_to: str) -> Consent:
    """Idempotent: at most one active consent per (person, scope, grantee), so one withdrawal really ends it."""
    existing = db.scalar(select(Consent).where(Consent.person_id == record.id, Consent.scope == scope,
                                              Consent.granted_to == granted_to, Consent.withdrawn_at.is_(None)))
    if existing is not None:
        return existing
    c = Consent(person_id=record.id, scope=scope, granted_to=granted_to)
    db.add(c)
    return c


def withdraw_consent(db: Session, actor: Actor, consent: Consent, record: Person) -> None:
    """FR-REG-05: withdrawing "manage"/"view" for a person also ends that person's access to the record.
    Every active row with the same scope and grantee is withdrawn, so no duplicate keeps the sharing alive."""
    now = clock.now(db)
    for c in db.scalars(select(Consent).where(Consent.person_id == record.id, Consent.scope == consent.scope,
                                             Consent.granted_to == consent.granted_to, Consent.withdrawn_at.is_(None))):
        c.withdrawn_at = now
    if consent.scope in ("manage", "view") and consent.granted_to.startswith("person:"):
        viewer = db.scalar(select(Person).where(Person.tika_id == consent.granted_to.removeprefix("person:")))
        if viewer is not None:
            for perm in db.scalars(select(Permission).where(Permission.owner_id == record.id, Permission.viewer_id == viewer.id)):
                perm.status = "revoked"
    audit(db, actor.label, "consent.withdraw", record.tika_id, actor.ip)
    db.commit()
