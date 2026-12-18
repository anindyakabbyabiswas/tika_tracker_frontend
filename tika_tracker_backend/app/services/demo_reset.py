"""Demo only: put the UC-6 stage state back to what the seed creates, so the admin part can be rehearsed again
without a re-seed (which wipes the shared cloud data). Touches only the three things the UC-6 script changes:

1. Kamalapur Community Clinic: back to "pending" with no decisions and no plan (its licence file stays).
2. Mugda General Hospital: approved with no plan, invoice or payment (so "PO 552901" can be submitted again).
3. Rina: no family plan (the Family Plus grant goes). Other people's plans stay.

Other organisations, every person's record, doses, consents, reminders and the audit log are not touched; the audit
log keeps the rehearsal's entries and gets one more for the reset itself.
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Clinic, Invoice, Organization, Payment, Person, Subscription, VerificationDecision

PENDING_ORG = "Kamalapur Community Clinic"
PAYING_ORG = "Mugda General Hospital"
FAMILY_HEAD = "TT-2048-0312"   # Rina Akter (synthetic seed person)


def _drop_plans(db: Session, owner) -> int:
    """Deletes the owner's subscriptions with their invoices and payments (proof slips included)."""
    subs = select(Subscription.id).where(owner)
    invs = select(Invoice.id).where(Invoice.subscription_id.in_(subs))
    db.execute(delete(Payment).where(Payment.invoice_id.in_(invs)))
    db.execute(delete(Invoice).where(Invoice.subscription_id.in_(subs)))
    return db.execute(delete(Subscription).where(owner)).rowcount


def reset_uc6(db: Session) -> dict:
    out = {"pending_org": False, "paying_org": False, "plans_removed": 0, "clinic_row_kept": False}
    orgs = {o.name: o for o in db.scalars(select(Organization).where(Organization.name.in_((PENDING_ORG, PAYING_ORG)))
                                          .with_for_update())}
    kp = orgs.get(PENDING_ORG)
    if kp is not None:
        out["plans_removed"] += _drop_plans(db, Subscription.owner_org_id == kp.id)
        db.execute(delete(VerificationDecision).where(VerificationDecision.org_id == kp.id))
        kp.status = "pending"
        if kp.clinic_id is not None:   # approval created a directory row; drop it unless something now uses it
            cid = kp.clinic_id
            try:
                with db.begin_nested():
                    # The applicant's account got the directory link on approval (FR-ACC-05); it waits again.
                    for staff in db.scalars(select(Account).where(Account.org_id == kp.id, Account.clinic_id == cid)):
                        staff.clinic_id = None
                    kp.clinic_id = None
                    db.flush()
                    db.execute(delete(Clinic).where(Clinic.id == cid))
            except IntegrityError:   # people, staff or hand-offs now point at it: keep it, re-approval reuses it
                kp.clinic_id = cid
                out["clinic_row_kept"] = True
        out["pending_org"] = True
    mg = orgs.get(PAYING_ORG)
    if mg is not None:
        out["plans_removed"] += _drop_plans(db, Subscription.owner_org_id == mg.id)
        mg.status = "approved"
        out["paying_org"] = True
    rina = db.scalar(select(Person.id).where(Person.tika_id == FAMILY_HEAD))
    if rina is not None:   # the Family Plus grant in the script is owned by Rina; nobody else's plan is touched
        out["plans_removed"] += _drop_plans(db, Subscription.owner_person_id == rina)
    db.flush()
    return out
