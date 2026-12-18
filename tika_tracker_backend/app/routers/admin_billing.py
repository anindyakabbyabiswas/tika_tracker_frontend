"""Admin: plan catalogue, grants, subscription states, payment verification (FR-BIL-01/02/03/04/10).
Finance officers (and the super admin) only; the verification officer starts plans through an approval instead."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_admin
from app.models import Invoice, Organization, Payment, Person, Plan, Subscription
from app.schemas.billing import (GrantIn, InvoiceOut, MarkPaidIn, PaymentOut, PlanOut, PlanPriceIn, ReasonIn, StateIn,
                                 SubscriptionOut)
from app.services import billing
from app.services.billing_views import invoices_out, payments_out, plan_out, subs_out

router = APIRouter(prefix="/admin", tags=["admin billing"])
finance = require_admin("finance_officer")
any_admin = require_admin()


@router.get("/plans", response_model=list[PlanOut])
def plans(actor: Actor = Depends(any_admin), db: Session = Depends(get_db)):
    return [plan_out(p) for p in db.scalars(select(Plan).order_by(Plan.code, Plan.version.desc()))]


@router.put("/plans/{code}", response_model=PlanOut)
def change_plan(code: str, body: PlanPriceIn, actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    """FR-BIL-01: a price change is a new version. Live subscriptions keep their version until renewal."""
    cur = db.scalar(select(Plan).where(Plan.code == code, Plan.active).with_for_update())
    if cur is None:
        raise HTTPException(404, "Unknown plan")
    db.execute(update(Plan).where(Plan.code == code).values(active=False))
    db.flush()
    new = Plan(code=code, version=cur.version + 1, name=body.name or cur.name, price_paisa=int(body.price * 100),
               unit=cur.unit, owner_type=cur.owner_type, active=True, created_by=actor.account.id)
    db.add(new)
    audit(db, actor.label, f"plan.version:{code}:v{new.version}:{new.price_paisa}", None, actor.ip)
    db.commit()
    return plan_out(new)


@router.get("/subscriptions", response_model=list[SubscriptionOut])
def subscriptions(source: str | None = Query(default=None, pattern="^(payment|invoice|admin_grant|trial)$"),
                  actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    q = select(Subscription).where(Subscription.state.in_(billing.LIVE)).order_by(Subscription.updated_at.desc()).limit(200)
    if source:
        q = q.where(Subscription.source == source)
    return subs_out(db, list(db.scalars(q)))


def _owner(db: Session, tika_id: str | None, org_id: str | None) -> billing.Owner:
    if tika_id:
        p = db.scalar(select(Person).where(Person.tika_id == tika_id, Person.status == "active"))
        if p is None:
            raise HTTPException(404, "No person with this Tika ID")
        return billing.Owner(person=p)
    try:
        org = db.get(Organization, uuid.UUID(org_id))
    except ValueError:
        org = None
    if org is None:
        raise HTTPException(404, "No such organisation")
    if org.status != "approved":
        raise HTTPException(409, "Approve the organisation before giving it a plan")
    return billing.Owner(org=org)


@router.post("/subscriptions/grant", response_model=SubscriptionOut)
def grant(body: GrantIn, actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    """FR-BIL-10: activate or upgrade a plan with no payment; shown as "Granted by admin"; can be revoked."""
    owner = _owner(db, body.tika_id, body.org_id)
    sub = billing.grant(db, actor.label, actor.account.id, owner, body.plan_code, body.reason, body.ends_at, actor.ip)
    db.commit()
    return subs_out(db, [sub])[0]


def _sub(db: Session, sub_id: uuid.UUID) -> Subscription:
    sub = db.get(Subscription, sub_id, with_for_update=True)
    if sub is None:
        raise HTTPException(404, "Not found")
    return sub


@router.post("/subscriptions/{sub_id}/revoke", response_model=SubscriptionOut)
def revoke(sub_id: uuid.UUID, body: ReasonIn, actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    sub = billing.revoke(db, actor.label, _sub(db, sub_id), body.reason, actor.ip)
    db.commit()
    return subs_out(db, [sub])[0]


@router.post("/subscriptions/{sub_id}/state", response_model=SubscriptionOut)
def change_state(sub_id: uuid.UUID, body: StateIn, actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    """FR-BIL-02: any state change by an admin needs a reason and is logged."""
    sub = _sub(db, sub_id)
    billing.set_state(db, actor.label, sub, body.state, body.reason, actor.ip)
    db.commit()
    return subs_out(db, [sub])[0]


@router.get("/payments", response_model=list[PaymentOut])
def payments(status: str | None = Query(default=None, pattern="^(submitted|verified|rejected)$"),
             actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    q = select(Payment).order_by((Payment.status == "submitted").desc(), Payment.created_at.desc()).limit(200)
    if status:
        q = q.where(Payment.status == status)
    return payments_out(db, list(db.scalars(q)))


def _payment(db: Session, pay_id: uuid.UUID) -> Payment:
    pay = db.get(Payment, pay_id, with_for_update=True)
    if pay is None:
        raise HTTPException(404, "Not found")
    return pay


@router.get("/payments/{pay_id}/proof")
def proof(pay_id: uuid.UUID, actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    pay = db.get(Payment, pay_id)
    if pay is None or pay.proof_content is None:
        raise HTTPException(404, "Not found")
    audit(db, actor.label, "payment.proof_view", f"payment:{pay.id}", actor.ip)
    db.commit()
    return Response(content=pay.proof_content, media_type=pay.proof_mime,
                    headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


@router.post("/payments/{pay_id}/verify", response_model=PaymentOut)
def verify(pay_id: uuid.UUID, actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    """FR-BIL-03: checked against the bank statement or wallet record; the plan turns Active."""
    pay = _payment(db, pay_id)
    billing.verify_payment(db, actor.label, actor.account.id, pay, actor.ip)
    db.commit()
    return payments_out(db, [pay])[0]


@router.post("/payments/{pay_id}/reject", response_model=PaymentOut)
def reject(pay_id: uuid.UUID, body: ReasonIn, actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    pay = _payment(db, pay_id)
    billing.reject_payment(db, actor.label, actor.account.id, pay, body.reason, actor.ip)
    db.commit()
    return payments_out(db, [pay])[0]


@router.get("/invoices", response_model=list[InvoiceOut])
def invoices(status: str | None = Query(default=None, pattern="^(open|pending_verification|paid|void)$"),
             actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    q = select(Invoice).order_by(Invoice.created_at.desc()).limit(200)
    if status:
        q = q.where(Invoice.status == status)
    return invoices_out(db, list(db.scalars(q)))


@router.post("/invoices/{inv_id}/mark-paid", response_model=InvoiceOut)
def mark_paid(inv_id: uuid.UUID, body: MarkPaidIn, actor: Actor = Depends(finance), db: Session = Depends(get_db)):
    """FR-BIL-04: a payment received directly (e.g. a cheque at the office), same reference rules."""
    inv = db.get(Invoice, inv_id, with_for_update=True)
    if inv is None:
        raise HTTPException(404, "Not found")
    billing.mark_paid(db, actor.label, actor.account.id, inv, body.method, body.reference_id, body.paid_on, actor.ip)
    db.commit()
    return invoices_out(db, [inv])[0]

