"""Admin panel: who am I, overview, people search, organisation verification (FR-ADM-01/02/03/05/07, FR-BIL-11).
Every route needs an admin role; each role reaches only its own routes (require_admin)."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.config import get_settings
from app.db import get_db
from app.deps import Actor, require_admin
from app.models import (Account, Agency, Clinic, Consent, Handoff, OrgDocument, Organization, Payment, Permission,
                        Person, Plan, Reminder, Subscription, VerificationDecision)
from app.schemas.billing import (AdminMeOut, DecisionIn, DecisionOut, DocOut, OrgOut, OverviewOut, PersonFoundOut)
from app.schemas.common import LocalisedName
from app.security import decrypt_phone, mask_phone, phone_lookup_hash
from app.services import billing
from app.services.billing_views import subs_out, taka

router = APIRouter(prefix="/admin", tags=["admin"])
any_admin = require_admin()
verifier = require_admin("verification_officer")
people_desk = require_admin("verification_officer", "finance_officer")


@router.get("/me", response_model=AdminMeOut)
def admin_me(actor: Actor = Depends(any_admin)):
    return AdminMeOut(admin_role=actor.admin_role, display_name=actor.account.display_name)


@router.get("/overview", response_model=OverviewOut)
def overview(actor: Actor = Depends(any_admin), db: Session = Depends(get_db)):
    """FR-ADM-07: counts only, no personal data."""
    today = clock.today(db)
    by_status = dict(db.execute(select(Organization.status, func.count()).group_by(Organization.status)).all())
    active = dict(db.execute(select(Organization.type, func.count()).where(Organization.status == "approved")
                             .group_by(Organization.type)).all())
    live = db.execute(select(Subscription.source, Subscription.state, Plan.price_paisa, Plan.unit)
                      .join(Plan, (Plan.code == Subscription.plan_code) & (Plan.version == Subscription.plan_version))
                      .where(Subscription.state.in_(("active", "trial", "past_due")))).all()
    paying = [r for r in live if r.source in ("payment", "invoice") and r.state in ("active", "past_due")]
    since = datetime.now(timezone.utc) - timedelta(days=30)
    sms = db.scalar(select(func.count(Reminder.id)).where(Reminder.channel == "sms", Reminder.status == "sent",
                                                         Reminder.send_at >= since)) or 0
    pays = dict(db.execute(select(Payment.status, func.count()).group_by(Payment.status)).all())
    ending = db.scalar(select(func.count(Subscription.id)).where(Subscription.state.in_(("active", "trial")),
                                                                Subscription.grant_ends_at.is_not(None),
                                                                Subscription.grant_ends_at <= today + timedelta(days=7))) or 0
    return OverviewOut(
        pending_orgs=by_status.get("pending", 0), info_requested_orgs=by_status.get("info_requested", 0), active_orgs=active,
        paying=len(paying), granted=sum(r.source == "admin_grant" for r in live), trials=sum(r.source == "trial" for r in live),
        # Monthly recurring revenue: monthly plans only (per-traveller plans are one-off).
        mrr=taka(sum(r.price_paisa for r in paying if r.unit in ("month", "worker_month"))),
        payments_waiting=pays.get("submitted", 0), payments_rejected=pays.get("rejected", 0),
        sms_sent_30d=sms, sms_cost_30d=round(sms * get_settings().sms_cost_bdt, 2),
        open_handoffs=db.scalar(select(func.count(Handoff.id)).where(Handoff.status == "open")) or 0, grants_ending_7d=ending)


_TIKA = re.compile(r"^TT-\d{4}-\d{4}$")


@router.get("/people", response_model=list[PersonFoundOut])
def find_people(query: str = Query(min_length=3, max_length=40), actor: Actor = Depends(people_desk), db: Session = Depends(get_db)):
    """FR-ADM-05 (search): by exact Tika ID or phone number. Account facts only, never dose data."""
    q = query.strip().upper()
    if _TIKA.match(q):
        cond = Person.tika_id == q
    elif re.fullmatch(r"[+\d][\d\s-]{9,16}", query.strip()):
        try:
            cond = Person.phone_hash == phone_lookup_hash(query)
        except ValueError:
            raise HTTPException(422, "Enter a Tika ID (TT-0000-0000) or a phone number") from None
    else:
        raise HTTPException(422, "Enter a Tika ID (TT-0000-0000) or a phone number")
    people = db.scalars(select(Person).where(cond, Person.status == "active").limit(10)).all()
    if not people:
        audit(db, actor.label, "admin.people_search:none", None, actor.ip)
        db.commit()
        return []
    ids = [p.id for p in people]
    links = dict(db.execute(select(Permission.owner_id, func.count()).where(Permission.owner_id.in_(ids), Permission.status == "active")
                            .group_by(Permission.owner_id)).all())
    consents = dict(db.execute(select(Consent.person_id, func.count()).where(Consent.person_id.in_(ids), Consent.withdrawn_at.is_(None))
                               .group_by(Consent.person_id)).all())
    accounts = set(db.scalars(select(Account.person_id).where(Account.person_id.in_(ids))))
    subs = db.scalars(select(Subscription).where(Subscription.owner_person_id.in_(ids), Subscription.state.in_(billing.LIVE))).all()
    plans = {s.owner_ref: s for s in subs_out(db, list(subs))}
    out = []
    for p in people:
        audit(db, actor.label, "admin.people_search", p.tika_id, actor.ip)
        out.append(PersonFoundOut(tika_id=p.tika_id, name=LocalisedName(en=p.name_en, bn=p.name_bn), birth_year=p.dob.year,
                                  has_account=p.id in accounts, family_links=links.get(p.id, 0), consents=consents.get(p.id, 0),
                                  plan=plans.get(p.tika_id)))
    db.commit()
    return out


# ---------- organisations (FR-ADM-02/03/04, FR-BIL-11) ----------

def _org_outs(db: Session, orgs: list[Organization], detail: bool = False) -> list[OrgOut]:
    ids = [o.id for o in orgs]
    subs = db.scalars(select(Subscription).where(Subscription.owner_org_id.in_(ids), Subscription.state.in_(billing.LIVE))).all() if ids else []
    plans = {s.owner_ref: s for s in subs_out(db, list(subs))}
    docs: dict = {}
    for d in db.scalars(select(OrgDocument).where(OrgDocument.org_id.in_(ids))) if ids else []:
        docs.setdefault(d.org_id, []).append(DocOut(id=str(d.id), kind=d.kind, file_name=d.file_name, mime=d.mime,
                                                    size_bytes=d.size_bytes, uploaded_at=d.uploaded_at))
    decisions: dict = {}
    if detail and ids:
        for v in db.scalars(select(VerificationDecision).where(VerificationDecision.org_id.in_(ids)).order_by(VerificationDecision.at.desc())):
            decisions.setdefault(v.org_id, []).append(DecisionOut(decision=v.decision, reason=v.reason, at=v.at))
    out = []
    for o in orgs:
        try:
            phone = mask_phone(decrypt_phone(o.contact_phone_enc)) if o.contact_phone_enc else None
        except Exception:   # wrong key for this row: hide it, keep the queue working
            phone = None
        out.append(OrgOut(id=str(o.id), type=o.type, name=o.name, address=o.address, contact_name=o.contact_name,
                          contact_phone_masked=phone, licence_no=o.licence_no, status=o.status, created_at=o.created_at,
                          plan=plans.get(str(o.id)), documents=docs.get(o.id, []), decisions=decisions.get(o.id, [])))
    return out


@router.get("/orgs", response_model=list[OrgOut])
def list_orgs(status: str | None = Query(default=None, pattern="^(pending|info_requested|approved|rejected|suspended)$"),
              actor: Actor = Depends(people_desk), db: Session = Depends(get_db)):
    """The queue for verification officers; finance reads it to pick an organisation for a grant."""
    q = select(Organization).order_by((Organization.status == "pending").desc(), Organization.created_at.desc())
    if status:
        q = q.where(Organization.status == status)
    return _org_outs(db, list(db.scalars(q.limit(200))))


def _org(db: Session, org_id: str, lock: bool = False) -> Organization:
    try:
        oid = uuid.UUID(org_id)
    except ValueError:
        raise HTTPException(404, "Not found") from None
    q = select(Organization).where(Organization.id == oid)
    org = db.scalar(q.with_for_update() if lock else q)
    if org is None:
        raise HTTPException(404, "Not found")
    return org


@router.get("/orgs/{org_id}", response_model=OrgOut)
def get_org(org_id: str, actor: Actor = Depends(verifier), db: Session = Depends(get_db)):
    return _org_outs(db, [_org(db, org_id)], detail=True)[0]


@router.get("/orgs/{org_id}/documents/{doc_id}")
def get_document(org_id: str, doc_id: uuid.UUID, actor: Actor = Depends(verifier), db: Session = Depends(get_db)):
    """The licence file itself, for the officer to check. Every view is logged."""
    org = _org(db, org_id)
    doc = db.get(OrgDocument, doc_id)
    if doc is None or doc.org_id != org.id or doc.content is None:
        raise HTTPException(404, "Not found")
    audit(db, actor.label, f"admin.org_document_view:{doc.kind}", f"org:{org.id}", actor.ip)
    db.commit()
    return Response(content=doc.content, media_type=doc.mime or "application/octet-stream",
                    headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


_ALLOWED = {"approve": ("pending", "info_requested"), "reject": ("pending", "info_requested"),
            "request_info": ("pending",), "suspend": ("approved",), "reactivate": ("suspended",)}
_STATUS = {"approve": "approved", "reject": "rejected", "request_info": "info_requested", "suspend": "suspended", "reactivate": "approved"}


def _new_id(name: str, org: Organization) -> str:
    """A fresh directory id that never matches an existing clinic or agency (Bangla names have no Latin letters)."""
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or org.type
    return f"{base}-{org.id.hex[:6]}"


def _link_directory(db: Session, org: Organization) -> None:
    """An approved clinic or agency gets its own new row in the facility/agency directory (never an existing one),
    so staff accounts can link to it."""
    if org.type == "clinic" and org.clinic_id is None:
        cid = _new_id(org.name, org)
        db.add(Clinic(id=cid, name=org.name, ward=org.address or "", services=[]))
        db.flush()
        org.clinic_id = cid
    if org.type == "agency" and org.agency_id is None:
        aid = _new_id(org.name, org)
        db.add(Agency(id=aid, name=org.name, licence=org.licence_no))
        db.flush()
        org.agency_id = aid


@router.post("/orgs/{org_id}/decision", response_model=OrgOut)
def decide(org_id: str, body: DecisionIn, actor: Actor = Depends(verifier), db: Session = Depends(get_db)):
    """FR-ADM-03/04: approve (optionally with a complimentary or trial plan, FR-BIL-11, in the same transaction),
    reject or request information with a reason, suspend or reactivate. Every decision is logged."""
    org = _org(db, org_id, lock=True)
    if org.status not in _ALLOWED[body.decision]:
        raise HTTPException(409, f"Cannot {body.decision.replace('_', ' ')} an organisation that is {org.status.replace('_', ' ')}")
    org.status = _STATUS[body.decision]
    reason = body.reason.strip() if body.reason else None
    db.add(VerificationDecision(org_id=org.id, officer_id=actor.account.id, decision=body.decision, reason=reason))
    audit(db, actor.label, f"org.{body.decision}", f"org:{org.id}", actor.ip)
    if body.decision == "approve":
        _link_directory(db, org)
        for staff in db.scalars(select(Account).where(Account.org_id == org.id)):   # FR-ACC-05: the applicant
            staff.clinic_id = org.clinic_id if staff.role == "clinic" else staff.clinic_id
            staff.agency_id = org.agency_id if staff.role == "agency" else staff.agency_id
        if body.plan is not None:
            today = clock.today(db)
            ends = today + timedelta(days=body.plan.days) if body.plan.days else None
            billing.grant(db, actor.label, actor.account.id, billing.Owner(org=org), body.plan.plan_code, "pilot", ends,
                          actor.ip, trial=body.plan.mode == "trial")
    db.commit()
    return _org_outs(db, [org], detail=True)[0]
