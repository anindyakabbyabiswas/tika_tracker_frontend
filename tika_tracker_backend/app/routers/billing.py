"""The payer's side: apply as an organisation, see my plan, ask for an invoice, submit a manual payment
(FR-ADM-02, FR-BIL-03, FR-BIL-09). A family pays for its own plan; an organisation's staff pay for theirs, once the
organisation is approved."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.db import get_db
from app.deps import Actor, current_actor, require_role
from app.models import Account, Invoice, OrgDocument, Organization, Person, Plan, Subscription
from app.schemas.billing import BillingMeOut, InvoiceIn, InvoiceOut, OrgOut
from app.security import encrypt_phone, mask_phone, normalise_phone
from app.services import billing
from app.services.billing_views import invoices_out, plan_out, subs_out
from app.services.uploads import read_document

router = APIRouter(tags=["billing"])
payer = require_role("family", "clinic", "employer", "agency")


def _owner(db: Session, actor: Actor) -> billing.Owner:
    acc = actor.account
    if acc.role == "family":
        if acc.person_id is None:
            raise HTTPException(409, "Finish registering first")
        return billing.Owner(person=db.get(Person, acc.person_id))
    if acc.org_id is not None:
        org = db.get(Organization, acc.org_id)
        if org is None:
            raise HTTPException(404, "No organisation is linked to this account")
        return billing.Owner(org=org)
    if acc.role == "employer":
        raise HTTPException(404, "No organisation is linked to this account")
    link = acc.clinic_id if acc.role == "clinic" else acc.agency_id
    if link is None:   # never compare with NULL: that would match every unlinked organisation
        raise HTTPException(404, "No organisation is linked to this account")
    col = Organization.clinic_id if acc.role == "clinic" else Organization.agency_id
    org = db.scalar(select(Organization).where(col == link))
    if org is None:
        raise HTTPException(404, "No organisation is linked to this account")
    return billing.Owner(org=org)


def _require_approved(owner: billing.Owner) -> None:
    if owner.org is not None and owner.org.status != "approved":
        raise HTTPException(403, "Your organisation is not approved yet")


@router.get("/billing/me", response_model=BillingMeOut)
def billing_me(actor: Actor = Depends(payer), db: Session = Depends(get_db)):
    owner = _owner(db, actor)
    sub = billing.live_subscription(db, owner)
    subs = db.scalars(select(Subscription.id).where(owner.where())).all()
    invs = db.scalars(select(Invoice).where(Invoice.subscription_id.in_(subs)).order_by(Invoice.created_at.desc()).limit(20)).all() if subs else []
    plans = db.scalars(select(Plan).where(Plan.active, Plan.owner_type == owner.owner_type)).all()
    return BillingMeOut(owner_kind="person" if owner.person else "org",
                        owner_name=owner.person.name_en if owner.person else owner.org.name,
                        org_status=owner.org.status if owner.org else None, plan=subs_out(db, [sub])[0] if sub else None,
                        invoices=invoices_out(db, list(invs)), plans=[plan_out(p) for p in plans])


@router.post("/billing/invoices", response_model=InvoiceOut)
def ask_invoice(body: InvoiceIn, actor: Actor = Depends(payer), db: Session = Depends(get_db)):
    """The payer chooses a plan; an invoice with manual payment instructions comes back (or the open one)."""
    owner = _owner(db, actor)
    _require_approved(owner)
    inv = billing.open_invoice(db, actor.label, actor.account.id, owner, body.plan_code, ip=actor.ip)
    db.commit()
    return invoices_out(db, [inv])[0]


def _taka(raw: str) -> int:
    try:
        value = Decimal(raw.strip().replace(",", ""))
    except InvalidOperation:
        raise HTTPException(422, "Enter the amount in Taka, for example 2000") from None
    if not value.is_finite() or value <= 0 or value > 10_000_000 or value != value.quantize(Decimal("0.01")):
        raise HTTPException(422, "Enter the amount in Taka, for example 2000")
    return int(value * 100)


@router.post("/billing/manual-payments", response_model=InvoiceOut)
async def manual_payment(invoice_id: uuid.UUID = Form(), method: str = Form(pattern="^(bank_draft|bank_transfer|cheque|mobile_wallet)$"),
                         reference_id: str = Form(min_length=3, max_length=60), amount: str = Form(max_length=20),
                         paid_on: date = Form(), slip: UploadFile | None = File(None),
                         actor: Actor = Depends(payer), db: Session = Depends(get_db)):
    """FR-BIL-03: method + transaction/reference ID + amount + date (+ optional slip photo). The plan turns Active
    only when a finance officer verifies it. Only the reference ID is stored: never account numbers or PINs."""
    proof = await read_document(slip)
    owner = _owner(db, actor)
    _require_approved(owner)
    inv = db.get(Invoice, invoice_id, with_for_update=True)
    sub = db.get(Subscription, inv.subscription_id) if inv else None
    mine = sub is not None and (sub.owner_person_id == owner.person.id if owner.person else sub.owner_org_id == owner.org.id)
    if not mine:
        raise HTTPException(404, "Not found")
    billing.submit_payment(db, actor.label, actor.account.id, inv, method, reference_id, _taka(amount), paid_on, proof, actor.ip)
    db.commit()
    return invoices_out(db, [inv])[0]


@router.post("/orgs/apply", response_model=OrgOut, status_code=201)
async def apply(type: str = Form(pattern="^(clinic|employer|agency)$"), name: str = Form(min_length=3, max_length=120),
                address: str = Form(min_length=3, max_length=200), contact_name: str = Form(min_length=2, max_length=80),
                contact_phone: str = Form(min_length=10, max_length=20), licence_no: str = Form(min_length=3, max_length=60),
                licence_kind: str = Form(pattern="^(facility_licence|trade_licence|hajj_licence|other)$"),
                licence: UploadFile = File(), actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """FR-ADM-02 / FR-ACC-05: a Clinic, Employer or Agency panel account applies for an organisation of its own type.
    The application starts Pending and is linked to that account, which sees only its status until approval."""
    acc = db.scalars(select(Account).where(Account.id == actor.account.id).with_for_update()).one()   # one apply at a time
    if acc.role != type:
        raise HTTPException(403, f"Apply from the {type} panel with a {type} account")
    previous = db.get(Organization, acc.org_id) if acc.org_id else None
    if acc.clinic_id or acc.agency_id or (previous is not None and previous.status != "rejected"):
        raise HTTPException(409, "This account already belongs to an organisation")
    doc = await read_document(licence)
    if doc is None:
        raise HTTPException(422, "Attach the licence document")
    try:
        phone = normalise_phone(contact_phone)
    except ValueError:
        raise HTTPException(422, "Enter a Bangladesh mobile number") from None
    if db.scalar(select(Organization.id).where(Organization.name == name.strip(), Organization.type == type)) is not None:
        raise HTTPException(409, "An organisation with this name has already applied")
    org = Organization(type=type, name=name.strip(), address=address.strip(), contact_name=contact_name.strip(),
                       contact_phone_enc=encrypt_phone(phone), licence_no=licence_no.strip(), status="pending")
    db.add(org)
    db.flush()
    acc.org_id = org.id   # a rejected earlier application stays on record; the account now follows this one
    mime, data = doc
    db.add(OrgDocument(org_id=org.id, kind=licence_kind, file_name=(licence.filename or "licence")[:100], mime=mime,
                       size_bytes=len(data), content=data))
    audit(db, actor.label, f"org.apply:{type}", f"org:{org.id}", actor.ip)
    db.commit()
    return OrgOut(id=str(org.id), type=org.type, name=org.name, address=org.address, contact_name=org.contact_name,
                  contact_phone_masked=mask_phone(phone), licence_no=org.licence_no, status=org.status,
                  created_at=org.created_at, plan=None)
