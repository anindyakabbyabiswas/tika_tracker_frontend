"""Plans, subscriptions, invoices and manual payments (SRS 3.12). Every change writes an audit row.

Payment never limits safety: nothing in reminders, rabies tracking or the emergency message reads this module.
Money is stored in paisa (integers); the API speaks Taka."""
from __future__ import annotations

import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.models import Invoice, Organization, Payment, Person, Plan, Subscription

LIVE = ("trial", "pending_payment", "active", "past_due", "suspended")
GRANT_REASONS = ("pilot", "demo", "ngo_sponsor", "telco_sponsor", "hardship", "partner")
METHODS = ("bank_draft", "bank_transfer", "cheque", "mobile_wallet")
ORG_PLAN = {"clinic": "clinic", "employer": "employer", "agency": "agency"}   # organisation type -> plan owner_type

# FR-BIL-01 starting catalogue (prices from the SRS; the finance officer changes them in the admin panel).
CATALOGUE = [
    ("family_plus", "Family Plus", 100_00, "month", "person"),
    ("clinic", "Clinic", 2_000_00, "month", "clinic"),
    ("employer", "Employer", 25_00, "worker_month", "employer"),
    ("pilgrimage", "Pilgrimage", 300_00, "traveller", "agency"),
]


def seed_plans(db: Session) -> int:
    have = set(db.scalars(select(Plan.code)))
    new = [Plan(code=c, version=1, name=n, price_paisa=p, unit=u, owner_type=o, active=True)
           for c, n, p, u, o in CATALOGUE if c not in have]
    db.add_all(new)
    db.flush()
    return len(new)


def active_plan(db: Session, code: str) -> Plan:
    plan = db.scalar(select(Plan).where(Plan.code == code, Plan.active))
    if plan is None:
        raise HTTPException(404, "Unknown plan")
    return plan


@dataclass
class Owner:
    """A person (family plan) or an organisation. `ref` is what the audit log shows: a Tika ID or org:<uuid>."""
    person: Person | None = None
    org: Organization | None = None

    @property
    def ref(self) -> str:
        return self.person.tika_id if self.person else f"org:{self.org.id}"

    @property
    def owner_type(self) -> str:
        return "person" if self.person else ORG_PLAN[self.org.type]

    def where(self):
        return (Subscription.owner_person_id == self.person.id) if self.person else (Subscription.owner_org_id == self.org.id)


def live_subscription(db: Session, owner: Owner, lock: bool = False) -> Subscription | None:
    q = select(Subscription).where(owner.where(), Subscription.state.in_(LIVE))
    return db.scalar(q.with_for_update() if lock else q)


def _check_plan_fits(plan: Plan, owner: Owner) -> None:
    if plan.owner_type != owner.owner_type:
        raise HTTPException(422, f"The {plan.name} plan is not for this kind of account")


def _end(db: Session, sub: Subscription, state: str, actor_label: str, why: str, ip: str | None = None) -> None:
    sub.state = state
    audit(db, actor_label, f"subscription.{state}:{sub.plan_code}:{why}", _ref(db, sub), ip)
    if state == "cancelled":   # nothing can be paid for a plan that has ended
        for inv in db.scalars(select(Invoice).where(Invoice.subscription_id == sub.id,
                                                    Invoice.status.in_(("open", "pending_verification"))).with_for_update()):
            inv.status = "void"
            for pay in db.scalars(select(Payment).where(Payment.invoice_id == inv.id, Payment.status == "submitted")):
                pay.status, pay.reason, pay.verified_at = "rejected", "Plan changed before verification", datetime.now(timezone.utc)
            audit(db, actor_label, f"invoice.void:{inv.number}", _ref(db, sub), ip)


def _ref(db: Session, sub: Subscription) -> str:
    if sub.owner_person_id:
        return db.get(Person, sub.owner_person_id).tika_id
    return f"org:{sub.owner_org_id}"


# ---------- FR-BIL-10/11: direct grant, trial, revoke ----------

def grant(db: Session, actor_label: str, account_id: uuid.UUID, owner: Owner, plan_code: str, reason: str,
          ends_at: date | None, ip: str | None = None, trial: bool = False) -> Subscription:
    """Activate or upgrade a plan with no payment. The previous live plan (if any) is cancelled, never deleted."""
    if reason not in GRANT_REASONS:
        raise HTTPException(422, "Choose a grant reason")
    today = clock.today(db)
    if ends_at is not None and ends_at <= today:
        raise HTTPException(422, "The end date must be after today")
    plan = active_plan(db, plan_code)
    _check_plan_fits(plan, owner)
    old = live_subscription(db, owner, lock=True)
    if old is not None:
        _end(db, old, "cancelled", actor_label, "replaced_by_grant", ip)
        db.flush()
    sub = Subscription(owner_person_id=owner.person.id if owner.person else None, owner_org_id=owner.org.id if owner.org else None,
                       plan_code=plan.code, plan_version=plan.version, state="trial" if trial else "active",
                       source="trial" if trial else "admin_grant", period_start=today, period_end=ends_at,
                       granted_by=account_id, grant_reason=reason, grant_ends_at=ends_at)
    _insert_live(db, sub)
    what = "trial" if trial else "grant"
    audit(db, actor_label, f"subscription.{what}:{plan.code}:{reason}:until={ends_at or 'open'}", owner.ref, ip)
    return sub


def _insert_live(db: Session, sub: Subscription) -> None:
    """The partial unique index allows one live plan per owner; a double click or a race gets 409, not 500."""
    db.add(sub)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:
        raise HTTPException(409, "This account's plan was just changed; reload and try again") from None


def revoke(db: Session, actor_label: str, sub: Subscription, reason: str, ip: str | None = None) -> Subscription:
    """FR-BIL-10 revoke / FR-BIL-13 fallback: a family goes back to the free core (no live plan); an organisation's
    plan waits for payment. Safety features never depend on this."""
    if sub.state not in LIVE:
        raise HTTPException(409, "This plan is not live")
    if sub.owner_person_id:
        _end(db, sub, "cancelled", actor_label, f"revoked:{reason}", ip)
    else:
        sub.source, sub.granted_by, sub.grant_reason, sub.grant_ends_at = "invoice", None, None, None
        _end(db, sub, "pending_payment", actor_label, f"revoked:{reason}", ip)
    db.flush()
    return sub


def set_state(db: Session, actor_label: str, sub: Subscription, state: str, reason: str, ip: str | None = None) -> None:
    """FR-BIL-02: an admin moves a subscription between states with a logged reason."""
    if sub.state == "cancelled":
        raise HTTPException(409, "A cancelled plan cannot be changed; grant or invoice a new one")
    # Activation only comes from a verified payment, a recorded payment or a grant; here only active <-> past due
    # <-> suspended, or ending the plan.
    allowed = {"active": ("past_due", "suspended"), "past_due": ("active", "suspended"), "suspended": ("active", "past_due"),
               "trial": ("suspended",), "pending_payment": ()}
    if state != "cancelled" and state not in allowed.get(sub.state, ()):
        raise HTTPException(409, f"Cannot move a plan from {sub.state.replace('_', ' ')} to {state.replace('_', ' ')}")
    if state == "cancelled" or sub.state != state:
        _end(db, sub, state, actor_label, f"admin:{reason}", ip)
    db.flush()


def expire(db: Session, today: date | None = None) -> int:
    """FR-BIL-13, run by the scheduler: grants and trials whose end date has passed fall back."""
    today = today or clock.today(db)
    due = db.scalars(select(Subscription).where(Subscription.state.in_(("active", "trial")),
                                                Subscription.source.in_(("admin_grant", "trial")),
                                                Subscription.grant_ends_at.is_not(None),
                                                Subscription.grant_ends_at <= today)
                     .with_for_update(skip_locked=True)).all()   # two API processes never end the same plan twice
    for sub in due:
        revoke(db, "system:billing-job", sub, "ended")
    return len(due)


# ---------- invoices and manual payments (FR-BIL-03/04/09) ----------

def open_invoice(db: Session, actor_label: str, account_id: uuid.UUID, owner: Owner, plan_code: str,
                 quantity: int = 1, ip: str | None = None) -> Invoice:
    """The payer asks for a plan: the subscription waits for payment and gets one open invoice."""
    plan = active_plan(db, plan_code)
    _check_plan_fits(plan, owner)
    sub = live_subscription(db, owner, lock=True)
    if sub is not None and sub.state in ("active", "trial") and sub.plan_code == plan.code:
        raise HTTPException(409, "This plan is already active")
    if sub is not None:
        pending = db.scalar(select(Invoice).where(Invoice.subscription_id == sub.id, Invoice.status.in_(("open", "pending_verification"))))
        if pending is not None and sub.plan_code == plan.code:
            return pending
        if sub.state in ("active", "trial"):
            raise HTTPException(409, "Another plan is active; ask the admin to change it")
        _end(db, sub, "cancelled", actor_label, "replaced_by_invoice", ip)
        db.flush()
    sub = Subscription(owner_person_id=owner.person.id if owner.person else None, owner_org_id=owner.org.id if owner.org else None,
                       plan_code=plan.code, plan_version=plan.version, state="pending_payment", source="invoice")
    _insert_live(db, sub)
    inv = Invoice(number=f"TT-INV-{clock.today(db):%Y%m%d}-{secrets.token_hex(3).upper()}", subscription_id=sub.id,
                  quantity=quantity, amount_paisa=plan.price_paisa * quantity, status="open", created_by=account_id)
    db.add(inv)
    db.flush()
    audit(db, actor_label, f"invoice.create:{inv.number}:{plan.code}", owner.ref, ip)
    return inv


def clean_reference(ref: str) -> str:
    """Draft numbers, bank references, cheque numbers and wallet TrxIDs, compared in one canonical form: capitals,
    letters and digits only, so "TXN-123", "txn 123" and "TXN/123" are the same reference."""
    if re.search(r"[^A-Za-z0-9\s\-/.]", ref):
        raise HTTPException(422, "Enter the transaction or reference ID exactly as printed (letters, digits, - or /)")
    out = re.sub(r"[^A-Za-z0-9]", "", ref).upper()
    if not 3 <= len(out) <= 40:
        raise HTTPException(422, "Enter the transaction or reference ID exactly as printed (letters, digits, - or /)")
    return out


def _new_payment(db: Session, inv: Invoice, method: str, reference: str, amount_paisa: int, paid_on: date,
                 account_id: uuid.UUID, status: str) -> Payment:
    if method not in METHODS:
        raise HTTPException(422, "Unknown payment method")
    if amount_paisa != inv.amount_paisa:
        raise HTTPException(422, f"The amount must equal the invoice: Tk {inv.amount_paisa / 100:,.2f}")
    if paid_on > clock.today(db) or paid_on < clock.today(db) - timedelta(days=90):
        raise HTTPException(422, "The payment date must be within the last 90 days")
    ref = clean_reference(reference)
    if db.scalar(select(Payment.id).where(Payment.method == method, Payment.reference_id == ref,
                                          Payment.status != "rejected")) is not None:
        raise HTTPException(409, "This transaction ID has already been used")
    pay = Payment(invoice_id=inv.id, method=method, reference_id=ref, amount_paisa=amount_paisa, paid_on=paid_on,
                  status=status, submitted_by=account_id)
    db.add(pay)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:   # two submissions raced on the same reference: the unique index decides
        raise HTTPException(409, "This transaction ID has already been used") from None
    return pay


def submit_payment(db: Session, actor_label: str, account_id: uuid.UUID, inv: Invoice, method: str, reference: str,
                   amount_paisa: int, paid_on: date, proof: tuple[str, bytes] | None, ip: str | None = None) -> Payment:
    if inv.status != "open":
        raise HTTPException(409, "This invoice is already paid or waiting for verification")
    pay = _new_payment(db, inv, method, reference, amount_paisa, paid_on, account_id, "submitted")
    if proof:
        pay.proof_mime, pay.proof_content = proof
    inv.status = "pending_verification"
    audit(db, actor_label, f"payment.submit:{inv.number}:{method}", _ref(db, db.get(Subscription, inv.subscription_id)), ip)
    return pay


def _activate(db: Session, inv: Invoice, source: str) -> Subscription:
    sub = db.get(Subscription, inv.subscription_id, with_for_update=True)
    today = clock.today(db)
    inv.status, inv.paid_at = "paid", datetime.now(timezone.utc)
    if sub.state != "cancelled":
        plan = db.get(Plan, (sub.plan_code, sub.plan_version))
        months = 1 if plan.unit in ("month", "worker_month") else None
        sub.state, sub.source = "active", source
        sub.period_start, sub.period_end = today, (today + timedelta(days=30) if months else None)
    return sub


def verify_payment(db: Session, actor_label: str, account_id: uuid.UUID, pay: Payment, ip: str | None = None) -> Subscription:
    if pay.status != "submitted":
        raise HTTPException(409, "This payment has already been checked")
    inv = db.get(Invoice, pay.invoice_id, with_for_update=True)
    if inv.status != "pending_verification":
        raise HTTPException(409, "This invoice is no longer waiting for payment")
    pay.status, pay.verified_by, pay.verified_at = "verified", account_id, datetime.now(timezone.utc)
    sub = _activate(db, inv, "payment")
    audit(db, actor_label, f"payment.verify:{inv.number}:{pay.method}", _ref(db, sub), ip)
    return sub


def reject_payment(db: Session, actor_label: str, account_id: uuid.UUID, pay: Payment, reason: str, ip: str | None = None) -> None:
    if pay.status != "submitted":
        raise HTTPException(409, "This payment has already been checked")
    inv = db.get(Invoice, pay.invoice_id, with_for_update=True)
    pay.status, pay.verified_by, pay.verified_at, pay.reason = "rejected", account_id, datetime.now(timezone.utc), reason
    if inv.status == "pending_verification":
        inv.status = "open"   # the payer can submit a correct reference
    audit(db, actor_label, f"payment.reject:{inv.number}:{pay.method}", _ref(db, db.get(Subscription, inv.subscription_id)), ip)


def mark_paid(db: Session, actor_label: str, account_id: uuid.UUID, inv: Invoice, method: str, reference: str,
              paid_on: date, ip: str | None = None) -> Subscription:
    """FR-BIL-04: finance records a payment received directly (e.g. a cheque handed in); same reference rules."""
    if inv.status not in ("open", "pending_verification"):
        raise HTTPException(409, "This invoice is not waiting for payment")
    if inv.status == "pending_verification":
        raise HTTPException(409, "A payment for this invoice is waiting for verification: verify or reject it first")
    pay = _new_payment(db, inv, method, reference, inv.amount_paisa, paid_on, account_id, "verified")
    pay.verified_by, pay.verified_at = account_id, datetime.now(timezone.utc)
    sub = _activate(db, inv, "invoice")
    audit(db, actor_label, f"invoice.mark_paid:{inv.number}:{method}", _ref(db, sub), ip)
    return sub
