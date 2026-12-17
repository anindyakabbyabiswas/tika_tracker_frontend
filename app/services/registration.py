"""Create people, link families and record consent (FR-REG-01..06, FR-FAM-01..03).

Edges in `relationship` read "from is TYPE of to" (Rina --parent--> Rafi). Access lives in `permission`
(owner = the record, viewer = who may open it). A parent's access to a child is source="auto" and ends at 18;
every adult-to-adult link is source="invite" and needs the record owner's consent.
"""
from __future__ import annotations

import secrets
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.deps import Actor
from app.models import Account, Consent, Permission, Person, Relationship
from app.schemas.registration import RegisterIn
from app.security import encrypt_phone, hash_identifier, phone_lookup_hash
from app.services.duplicate import Candidate, Probe, find_candidates
from app.services.permissions import ADULT_AGE, age_years, visible_owner_ids

# relation of the new person to me -> (edge me->new, edge new->me)
EDGES = {
    "child": ("parent", "child"),
    "spouse": ("spouse", "spouse"),
    "parent": ("child", "parent"),
    "sibling": ("sibling", "sibling"),
    "cared_for": ("caregiver", "cared_for"),
}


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


def register(db: Session, actor: Actor, body: RegisterIn) -> tuple[Person | None, list[Candidate], set[uuid.UUID]]:
    """Returns (created person, candidates, ids already in my family). Creates nothing when the check flags a match
    and the user has not answered "create a new record"; never creates a second record for the same NID/BRN."""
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

    id_hash = hash_identifier(body.id_type, body.id_number) if body.id_type != "none" else None
    found = candidates_for(db, body, me, id_hash)
    mine = {pid for pid, _ in visible_owner_ids(db, me.id)} if me else set()
    if found and (not body.confirm_new or any(c.reason == "id" for c in found)):
        audit(db, actor.label, "person.duplicate_check", None, actor.ip)
        db.commit()
        return None, found, mine

    p = Person(id=uuid.uuid4(), tika_id=new_tika_id(db), name_en=body.name_en, name_bn=body.name_bn, dob=body.dob,
               sex=body.sex, nid_hash=id_hash if body.id_type == "nid" else None,
               brn_hash=id_hash if body.id_type == "brn" else None, language="bn",
               guardian_name=me.name_en if me is not None and body.relation == "child" else None,
               area=me.area if me is not None else None, clinic_id=me.clinic_id if me is not None else None)
    if body.relation == "self":
        p.phone_hash, p.phone_enc = acc.phone_hash, encrypt_phone(body.phone)
        p.clinic_id = "mugda-w7"  # demo: everyone registers at the one demo clinic
        p.area = "Mugda Ward 7"
    db.add(p)
    db.flush()

    consents: list[tuple[str, str]] = []
    if body.consent_family_share:
        consents.append(("family_share", "linked_family"))
    if body.consent_clinic_share and p.clinic_id:
        consents.append(("clinic_share", f"clinic:{p.clinic_id}"))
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
        db.add(Consent(person_id=p.id, scope=scope, granted_to=to))
    audit(db, actor.label, "person.create", p.tika_id, actor.ip)
    db.commit()
    return p, [], mine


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
                          alert_role="escalation"))
    elif perm.status != "active":
        perm.status, perm.level = "pending", level
    # Remember the relation the requester claimed, as an unverified edge, so acceptance can complete the link.
    mine_edge, theirs_edge = EDGES[relation]
    link(db, me, target, mine_edge, theirs_edge, actor.account.id)
    audit(db, actor.label, "link.request", target.tika_id, actor.ip)
    db.commit()
    return "pending"


def account_person_by_phone(db: Session, phone: str) -> Person | None:
    acc = db.scalars(select(Account).where(Account.phone_hash == phone_lookup_hash(phone))).one_or_none()
    return db.get(Person, acc.person_id) if acc and acc.person_id else None


def pending_requests_for(db: Session, actor: Actor) -> list[tuple[Permission, Person, Person]]:
    """Requests I can answer: for my own record, or for a child whose record I manage. (perm, requester, record)."""
    me = my_person(db, actor)
    managed = [pid for pid, lvl in visible_owner_ids(db, me.id) if lvl in ("self", "manage")]
    rows = db.execute(select(Permission).where(Permission.owner_id.in_(managed), Permission.status == "pending")).scalars().all()
    if not rows:
        return []
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_({r.viewer_id for r in rows} | {r.owner_id for r in rows})))}
    return [(r, people[r.viewer_id], people[r.owner_id]) for r in rows]


def answer_request(db: Session, actor: Actor, request_id: uuid.UUID, accept: bool) -> None:
    mine = {r.id: (r, req, rec) for r, req, rec in pending_requests_for(db, actor)}
    if request_id not in mine:
        raise HTTPException(404, "Request not found")
    perm, requester, record = mine[request_id]
    perm.status = "active" if accept else "revoked"
    if accept:
        db.add(Consent(person_id=record.id, scope=perm.level, granted_to=f"person:{requester.tika_id}"))
        if age_years(record.dob, clock.today(db)) < ADULT_AGE and perm.level == "manage":
            perm.source = "auto"  # a second parent of a minor: ends at 18 like the first
    audit(db, actor.label, "link.accept" if accept else "link.decline", record.tika_id, actor.ip)
    db.commit()


# ---------- consent ----------

def withdraw_consent(db: Session, actor: Actor, consent: Consent, record: Person) -> None:
    """FR-REG-05: withdrawing "manage"/"view" for a person also ends that person's access to the record."""
    consent.withdrawn_at = clock.now(db)
    if consent.scope in ("manage", "view") and consent.granted_to.startswith("person:"):
        viewer = db.scalar(select(Person).where(Person.tika_id == consent.granted_to.removeprefix("person:")))
        if viewer is not None:
            for perm in db.scalars(select(Permission).where(Permission.owner_id == record.id, Permission.viewer_id == viewer.id)):
                perm.status = "revoked"
    audit(db, actor.label, "consent.withdraw", record.tika_id, actor.ip)
    db.commit()
