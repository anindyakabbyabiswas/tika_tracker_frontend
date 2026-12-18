"""Builds the billing response models in batches (a few queries per list, never one per row)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Invoice, Organization, Payment, Person, Plan, Subscription
from app.schemas.billing import InvoiceOut, PaymentBriefOut, PaymentOut, PlanOut, SubscriptionOut


def taka(paisa: int) -> float:
    return round(paisa / 100, 2)


def plan_out(p: Plan) -> PlanOut:
    return PlanOut(code=p.code, version=p.version, name=p.name, price=taka(p.price_paisa), unit=p.unit,
                   owner_type=p.owner_type, active=p.active)


def _plan_names(db: Session) -> dict:
    return {(p.code, p.version): p.name for p in db.scalars(select(Plan))}


def subs_out(db: Session, subs: list[Subscription]) -> list[SubscriptionOut]:
    if not subs:
        return []
    names = _plan_names(db)
    pids = {s.owner_person_id for s in subs if s.owner_person_id}
    oids = {s.owner_org_id for s in subs if s.owner_org_id}
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_(pids)))} if pids else {}
    orgs = {o.id: o for o in db.scalars(select(Organization).where(Organization.id.in_(oids)))} if oids else {}
    out = []
    for s in subs:
        if s.owner_person_id:
            p = people[s.owner_person_id]
            kind, name, ref = "person", p.name_en, p.tika_id
        else:
            o = orgs[s.owner_org_id]
            kind, name, ref = "org", o.name, str(o.id)
        out.append(SubscriptionOut(id=str(s.id), owner_kind=kind, owner_name=name, owner_ref=ref, plan_code=s.plan_code,
                                   plan_name=names.get((s.plan_code, s.plan_version), s.plan_code), state=s.state,
                                   source=s.source, period_start=s.period_start, period_end=s.period_end,
                                   grant_reason=s.grant_reason, grant_ends_at=s.grant_ends_at))
    return out


def _brief(p: Payment) -> dict:
    return dict(id=str(p.id), method=p.method, reference_id=p.reference_id, amount=taka(p.amount_paisa), paid_on=p.paid_on,
                status=p.status, reason=p.reason, has_proof=p.proof_mime is not None, created_at=p.created_at)


def invoices_out(db: Session, invoices: list[Invoice]) -> list[InvoiceOut]:
    if not invoices:
        return []
    names = _plan_names(db)
    subs = {s.id: s for s in db.scalars(select(Subscription).where(Subscription.id.in_({i.subscription_id for i in invoices})))}
    owners = {s.id: so.owner_name for s, so in zip(subs.values(), subs_out(db, list(subs.values())))}
    pays: dict = {}
    for p in db.scalars(select(Payment).where(Payment.invoice_id.in_([i.id for i in invoices])).order_by(Payment.created_at.desc())):
        pays.setdefault(p.invoice_id, []).append(PaymentBriefOut(**_brief(p)))
    out = []
    for i in invoices:
        s = subs[i.subscription_id]
        out.append(InvoiceOut(id=str(i.id), number=i.number, owner_name=owners[s.id], plan_code=s.plan_code, plan_name=names.get((s.plan_code, s.plan_version), s.plan_code),
                              quantity=i.quantity, amount=taka(i.amount_paisa), status=i.status, created_at=i.created_at,
                              paid_at=i.paid_at, payments=pays.get(i.id, [])))
    return out


def payments_out(db: Session, payments: list[Payment]) -> list[PaymentOut]:
    if not payments:
        return []
    invs = {i.id: i for i in db.scalars(select(Invoice).where(Invoice.id.in_({p.invoice_id for p in payments})))}
    subs = {s.id: s for s in db.scalars(select(Subscription).where(Subscription.id.in_({i.subscription_id for i in invs.values()})))}
    by_sub = {s.id: so for s, so in zip(subs.values(), subs_out(db, list(subs.values())))}
    out = []
    for p in payments:
        inv = invs[p.invoice_id]
        so = by_sub[inv.subscription_id]
        out.append(PaymentOut(**_brief(p), invoice_id=str(inv.id), invoice_number=inv.number, invoice_amount=taka(inv.amount_paisa),
                              owner_name=so.owner_name, plan_name=so.plan_name))
    return out
