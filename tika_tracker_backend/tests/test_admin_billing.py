"""UC-6: admin roles, organisation approval with a plan, direct grants, manual payments, expiry, and the rule that
payment never limits safety (FR-ADM-01/02/03/05/07, FR-BIL-01..04/09..13)."""
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app import clock
from app.models import AuditLog, Clinic, Organization, Person, Reminder, Subscription
from app.services import billing
from app.services.reminders import run_cycle
from seed.seed import PHONES, sample_licence_pdf
from tests.conftest import auth

RINA, RAFI = "TT-2048-0312", "TT-2017-0834"


def db():
    from app.db import SessionLocal
    return SessionLocal()


def h(key):
    return auth(PHONES[key])


def org_id(name):
    with db() as s:
        return str(s.scalar(select(Organization.id).where(Organization.name == name)))


def live(s, *, tika_id=None, org=None):
    if tika_id:
        p = s.scalar(select(Person).where(Person.tika_id == tika_id))
        return billing.live_subscription(s, billing.Owner(person=p))
    return billing.live_subscription(s, billing.Owner(org=s.get(Organization, org)))


def actions(s, like):
    return s.scalars(select(AuditLog.action).where(AuditLog.action.like(like))).all()


# ---------- roles (FR-ADM-01) ----------

@pytest.mark.parametrize("key,path,code", [
    ("admin_finance", "/admin/orgs", 200), ("admin_finance", "/admin/orgs/00000000-0000-0000-0000-000000000000", 403), ("admin_verify", "/admin/payments", 403), ("admin_content", "/admin/orgs", 403),
    ("admin_content", "/admin/payments", 403), ("admin_content", "/admin/overview", 200), ("admin_verify", "/admin/orgs", 200),
    ("admin_finance", "/admin/payments", 200), ("admin", "/admin/orgs", 200), ("admin", "/admin/payments", 200),
    ("rina", "/admin/overview", 403), ("clinic", "/admin/overview", 403)])
def test_each_role_reaches_only_its_own_routes(client, key, path, code):
    assert client.get(path, headers=h(key)).status_code == code


def test_admin_me_says_which_role(client):
    assert client.get("/admin/me", headers=h("admin_finance")).json()["admin_role"] == "finance_officer"


# ---------- organisations (FR-ADM-02/03, FR-BIL-11) ----------

def test_approve_with_30_day_pilot_in_one_step(client, fresh_seed):
    kp = org_id("Kamalapur Community Clinic")
    queue = client.get("/admin/orgs?status=pending", headers=h("admin_verify")).json()
    assert [o["name"] for o in queue] == ["Kamalapur Community Clinic"] and queue[0]["documents"]
    r = client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"),
                    json={"decision": "approve", "plan": {"plan_code": "clinic", "mode": "complimentary", "days": 30}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "approved" and body["decisions"][0]["decision"] == "approve"
    plan = body["plan"]
    assert plan["state"] == "active" and plan["source"] == "admin_grant" and plan["grant_reason"] == "pilot"
    with db() as s:
        o = s.get(Organization, body["id"])
        assert o.clinic_id and s.get(Clinic, o.clinic_id) is not None
        assert (plan["grant_ends_at"] == str(clock.today(s) + timedelta(days=30)))
        assert actions(s, "org.approve") and actions(s, "subscription.grant:clinic:pilot%")
    again = client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"), json={"decision": "approve"})
    assert again.status_code == 409


def test_trial_needs_days_and_reject_needs_reason(client, fresh_seed):
    kp = org_id("Kamalapur Community Clinic")
    bad = client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"),
                      json={"decision": "approve", "plan": {"plan_code": "clinic", "mode": "trial"}})
    assert bad.status_code == 422
    assert client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"), json={"decision": "reject"}).status_code == 422
    r = client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"), json={"decision": "request_info", "reason": "Licence photo is blurred"})
    assert r.json()["status"] == "info_requested"
    r = client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"),
                    json={"decision": "approve", "plan": {"plan_code": "clinic", "mode": "trial", "days": 14}})
    assert r.json()["plan"]["state"] == "trial" and r.json()["plan"]["source"] == "trial"


def test_wrong_plan_for_org_type_is_refused(client, fresh_seed):
    kp = org_id("Kamalapur Community Clinic")
    r = client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"),
                    json={"decision": "approve", "plan": {"plan_code": "family_plus", "mode": "complimentary"}})
    assert r.status_code == 422
    with db() as s:   # nothing half-done: the approval rolled back with the plan
        assert s.get(Organization, kp).status == "pending"


def test_licence_document_is_served_to_the_officer_and_logged(client):
    kp = org_id("Kamalapur Community Clinic")
    doc = client.get(f"/admin/orgs/{kp}", headers=h("admin_verify")).json()["documents"][0]
    r = client.get(f"/admin/orgs/{kp}/documents/{doc['id']}", headers=h("admin_verify"))
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"
    assert client.get(f"/admin/orgs/{kp}/documents/{doc['id']}", headers=h("admin_finance")).status_code == 403
    with db() as s:
        assert actions(s, "admin.org_document_view%")


def test_apply_as_organisation(client, fresh_seed):
    pdf = sample_licence_pdf("SAMPLE", ["test"])
    form = {"type": "employer", "name": "Sample Garments Ltd", "address": "Gazipur", "contact_name": "HR lead",
            "contact_phone": "01700000555", "licence_no": "SAMPLE-TRADE-1", "licence_kind": "trade_licence"}
    # A family account cannot apply; an Employer panel account can (FR-ACC-05).
    assert client.post("/orgs/apply", headers=h("karim"), data=form, files={"licence": ("l.pdf", pdf, "application/pdf")}).status_code == 403
    hr = {"Authorization": "Bearer " + client.post("/auth/register", json={"phone": "01700000556", "password": "synthetic-pass-1",
                                                                          "display_name": "HR lead", "role": "employer"}).json()["token"]}
    exe = client.post("/orgs/apply", headers=hr, data=form, files={"licence": ("x.pdf", b"MZ\x90\x00", "application/pdf")})
    assert exe.status_code == 415
    r = client.post("/orgs/apply", headers=hr, data=form, files={"licence": ("l.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "pending" and "XX-XXX" in r.json()["contact_phone_masked"]
    assert client.get("/auth/me", headers=hr).json()["org"]["status"] == "pending"
    again = client.post("/orgs/apply", headers=hr, data={**form, "name": "Other Ltd"}, files={"licence": ("l.pdf", pdf, "application/pdf")})
    assert again.status_code == 409                                                   # one organisation per account


# ---------- direct grant / revoke (FR-BIL-10) ----------

def test_grant_family_plus_to_rina_then_revoke(client, fresh_seed):
    before = client.get("/admin/overview", headers=h("admin")).json()
    r = client.post("/admin/subscriptions/grant", headers=h("admin_finance"), json={"tika_id": RINA, "plan_code": "family_plus", "reason": "pilot"})
    assert r.status_code == 200, r.text
    sub = r.json()
    assert sub["owner_name"] == "Rina Akter" and sub["source"] == "admin_grant" and sub["state"] == "active"
    assert client.get("/admin/overview", headers=h("admin")).json()["granted"] == before["granted"] + 1
    assert client.get("/billing/me", headers=h("rina")).json()["plan"]["plan_code"] == "family_plus"
    # The verification officer cannot grant.
    assert client.post("/admin/subscriptions/grant", headers=h("admin_verify"), json={"tika_id": RINA, "plan_code": "family_plus", "reason": "pilot"}).status_code == 403
    r = client.post(f"/admin/subscriptions/{sub['id']}/revoke", headers=h("admin_finance"), json={"reason": "Pilot ended early"})
    assert r.json()["state"] == "cancelled"
    assert client.get("/billing/me", headers=h("rina")).json()["plan"] is None   # back to the free core
    with db() as s:
        assert actions(s, "subscription.grant:family_plus:pilot%") and actions(s, "subscription.cancelled:family_plus:revoked%")


def test_grant_rejects_unknown_owner_and_wrong_plan(client, fresh_seed):
    assert client.post("/admin/subscriptions/grant", headers=h("admin"), json={"tika_id": "TT-0000-0000", "plan_code": "family_plus", "reason": "demo"}).status_code == 404
    assert client.post("/admin/subscriptions/grant", headers=h("admin"), json={"tika_id": RINA, "plan_code": "clinic", "reason": "demo"}).status_code == 422
    kp = org_id("Kamalapur Community Clinic")   # still pending
    assert client.post("/admin/subscriptions/grant", headers=h("admin"), json={"org_id": kp, "plan_code": "clinic", "reason": "demo"}).status_code == 409


def test_state_change_needs_reason(client, fresh_seed):
    w7 = org_id("Mugda Ward 7 Clinic")
    with db() as s:
        sid = str(live(s, org=w7).id)
    assert client.post(f"/admin/subscriptions/{sid}/state", headers=h("admin_finance"), json={"state": "past_due"}).status_code == 422
    r = client.post(f"/admin/subscriptions/{sid}/state", headers=h("admin_finance"), json={"state": "past_due", "reason": "Draft bounced"})
    assert r.json()["state"] == "past_due"


# ---------- manual payment (FR-BIL-03/04/09) ----------

def pay(client, inv_id, ref, amount="2000", method="bank_draft", key="clinic2"):
    return client.post("/billing/manual-payments", headers=h(key), data={
        "invoice_id": inv_id, "method": method, "reference_id": ref, "amount": amount, "paid_on": str(clock_today())})


def clock_today():
    with db() as s:
        return clock.today(s)


def test_bank_draft_submitted_then_verified(client, fresh_seed):
    me = client.get("/billing/me", headers=h("clinic2")).json()
    assert me["owner_name"] == "Mugda General Hospital" and me["plan"] is None
    inv = client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()
    assert inv["amount"] == 2000.0 and inv["status"] == "open"
    assert client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()["id"] == inv["id"]
    assert pay(client, inv["id"], "PO-552901", amount="200").status_code == 422          # amount must equal the invoice
    r = pay(client, inv["id"], " po 552901 ")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending_verification" and r.json()["payments"][0]["reference_id"] == "PO552901"
    assert client.get("/billing/me", headers=h("clinic2")).json()["plan"]["state"] == "pending_payment"
    waiting = client.get("/admin/payments?status=submitted", headers=h("admin_finance")).json()
    assert [p["owner_name"] for p in waiting] == ["Mugda General Hospital"]
    assert client.get("/admin/overview", headers=h("admin")).json()["payments_waiting"] == 1
    r = client.post(f"/admin/payments/{waiting[0]['id']}/verify", headers=h("admin_finance"))
    assert r.status_code == 200 and r.json()["status"] == "verified"
    plan = client.get("/billing/me", headers=h("clinic2")).json()["plan"]
    assert plan["state"] == "active" and plan["source"] == "payment"
    assert client.post(f"/admin/payments/{waiting[0]['id']}/verify", headers=h("admin_finance")).status_code == 409
    with db() as s:
        assert actions(s, "payment.submit%") and actions(s, "payment.verify%")


def test_same_draft_number_is_accepted_once_only(client, fresh_seed):
    inv = client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()
    assert pay(client, inv["id"], "PO-552901").status_code == 200
    # Ward 7 can't reuse it either (a fresh invoice after its plan lapses), whatever the spacing or case.
    with db() as s:
        sub = live(s, org=org_id("Mugda Ward 7 Clinic"))
        sub.state = "cancelled"
        s.commit()
    inv2 = client.post("/billing/invoices", headers=h("clinic"), json={"plan_code": "clinic"}).json()
    r = pay(client, inv2["id"], "po-552901", key="clinic")
    assert r.status_code == 409
    # The same number under another method is a different reference.
    assert pay(client, inv2["id"], "PO-552901", method="cheque", key="clinic").status_code == 200


def test_rejected_payment_reopens_invoice(client, fresh_seed):
    inv = client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()
    pay(client, inv["id"], "TRX-FAKE-1")
    pid = client.get("/admin/payments?status=submitted", headers=h("admin_finance")).json()[0]["id"]
    assert client.post(f"/admin/payments/{pid}/reject", headers=h("admin_finance"), json={"reason": ""}).status_code == 422
    r = client.post(f"/admin/payments/{pid}/reject", headers=h("admin_finance"), json={"reason": "Not on the bank statement"})
    assert r.json()["status"] == "rejected"
    me = client.get("/billing/me", headers=h("clinic2")).json()
    assert me["invoices"][0]["status"] == "open" and me["plan"]["state"] == "pending_payment"
    # A rejected reference was never accepted, so it may be submitted again (e.g. "not on the statement yet").
    assert pay(client, inv["id"], "TRX-FAKE-1").status_code == 200
    assert client.get("/admin/overview", headers=h("admin")).json()["payments_rejected"] == 1


def test_finance_marks_a_cheque_paid(client, fresh_seed):
    inv = client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()
    r = client.post(f"/admin/invoices/{inv['id']}/mark-paid", headers=h("admin_finance"),
                    json={"method": "cheque", "reference_id": "CHQ-004512", "paid_on": str(clock_today())})
    assert r.status_code == 200 and r.json()["status"] == "paid"
    assert client.get("/billing/me", headers=h("clinic2")).json()["plan"]["source"] == "invoice"


def test_payer_cannot_touch_someone_elses_invoice_or_pay_unapproved(client, fresh_seed):
    inv = client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()
    assert pay(client, inv["id"], "PO-1234", key="clinic").status_code == 404
    with db() as s:
        s.execute(update(Organization).where(Organization.clinic_id == "mugda-gen").values(status="suspended"))
        s.commit()
    assert client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).status_code == 403
    assert pay(client, inv["id"], "PO-1234").status_code == 403


def test_price_change_is_a_new_version(client, fresh_seed):
    r = client.put("/admin/plans/clinic", headers=h("admin_finance"), json={"price": "2500"})
    assert r.json()["version"] == 2 and r.json()["price"] == 2500.0
    plans = client.get("/admin/plans", headers=h("admin")).json()
    assert [(p["version"], p["active"]) for p in plans if p["code"] == "clinic"] == [(2, True), (1, False)]
    with db() as s:   # Ward 7 keeps the version it bought until renewal
        assert live(s, org=org_id("Mugda Ward 7 Clinic")).plan_version == 1
    assert client.put("/admin/plans/clinic", headers=h("admin_verify"), json={"price": "1"}).status_code == 403


# ---------- expiry and safety (FR-BIL-13) ----------

def test_grants_end_families_free_core_orgs_pending_payment(client, fresh_seed):
    client.post("/admin/subscriptions/grant", headers=h("admin"), json={"tika_id": RINA, "plan_code": "family_plus", "reason": "pilot",
                                                                      "ends_at": str(clock_today() + timedelta(days=1))})
    with db() as s:
        bs = org_id("Baitul Safar Hajj & Umrah")
        assert billing.expire(s, clock.today(s)) == 0
        assert billing.expire(s, clock.today(s) + timedelta(days=61)) == 2
        s.commit()
        assert live(s, tika_id=RINA) is None
        assert live(s, org=bs).state == "pending_payment"


def test_a_suspended_family_still_gets_reminders(client, fresh_seed):
    """Payment never limits safety: Rafi's rabies reminder goes out whatever Rina's plan state."""
    r = client.post("/admin/subscriptions/grant", headers=h("admin"), json={"tika_id": RINA, "plan_code": "family_plus", "reason": "demo"})
    client.post(f"/admin/subscriptions/{r.json()['id']}/state", headers=h("admin"), json={"state": "suspended", "reason": "Unpaid"})
    with db() as s:
        assert live(s, tika_id=RINA).state == "suspended"
        run_cycle(s)
        s.commit()
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        assert s.scalar(select(Reminder).where(Reminder.person_id == rafi.id, Reminder.kind == "pre1")) is not None


# ---------- overview and people (FR-ADM-05/07) ----------

def test_overview_separates_paying_and_granted(client, fresh_seed):
    o = client.get("/admin/overview", headers=h("admin_content")).json()
    assert o["pending_orgs"] == 1 and o["paying"] == 1 and o["granted"] == 1 and o["mrr"] == 2000.0
    assert o["active_orgs"] == {"clinic": 2, "agency": 1, "employer": 1}


def test_people_search_shows_no_dose_data(client):
    r = client.get(f"/admin/people?query={RINA}", headers=h("admin_finance")).json()
    assert r[0]["name"]["en"] == "Rina Akter" and r[0]["has_account"] and r[0]["family_links"] >= 1
    assert not {"doses", "schedule", "dob", "phone"} & set(r[0])
    by_phone = client.get(f"/admin/people?query={PHONES['rina']}", headers=h("admin_finance")).json()
    assert RINA in [p["tika_id"] for p in by_phone]   # the newborn carries her number as guardian phone too
    assert client.get("/admin/people?query=Rina", headers=h("admin_finance")).status_code == 422
    assert client.get(f"/admin/people?query={RINA}", headers=h("admin_content")).status_code == 403


def test_reference_compared_without_punctuation_and_nan_refused(client, fresh_seed):
    inv = client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()
    assert pay(client, inv["id"], "TXN 1", amount="NaN").status_code == 422
    assert pay(client, inv["id"], "TXN/552-901").status_code == 200
    with db() as s:
        sub = live(s, org=org_id("Mugda Ward 7 Clinic"))
        sub.state = "cancelled"
        s.commit()
    inv2 = client.post("/billing/invoices", headers=h("clinic"), json={"plan_code": "clinic"}).json()
    assert pay(client, inv2["id"], "txn552901", key="clinic").status_code == 409


def test_a_grant_voids_the_waiting_invoice_so_it_cannot_be_verified(client, fresh_seed):
    inv = client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()
    pay(client, inv["id"], "PO-777001")
    pid = client.get("/admin/payments?status=submitted", headers=h("admin_finance")).json()[0]["id"]
    mg = org_id("Mugda General Hospital")
    assert client.post("/admin/subscriptions/grant", headers=h("admin_finance"), json={"org_id": mg, "plan_code": "clinic", "reason": "pilot"}).status_code == 200
    assert client.post(f"/admin/payments/{pid}/verify", headers=h("admin_finance")).status_code == 409
    me = client.get("/billing/me", headers=h("clinic2")).json()
    assert me["plan"]["source"] == "admin_grant" and me["invoices"][0]["status"] == "void"
    assert me["invoices"][0]["payments"][0]["status"] == "rejected"


def test_state_change_cannot_activate_an_unpaid_plan(client, fresh_seed):
    client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"})
    with db() as s:
        sid = str(live(s, org=org_id("Mugda General Hospital")).id)
    r = client.post(f"/admin/subscriptions/{sid}/state", headers=h("admin_finance"), json={"state": "active", "reason": "Trust me"})
    assert r.status_code == 409


def test_approved_org_gets_its_own_new_directory_row(client, fresh_seed):
    kp = org_id("Kamalapur Community Clinic")
    client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"), json={"decision": "approve"})
    with db() as s:
        o = s.get(Organization, kp)
        assert o.clinic_id.startswith("kamalapur-community-clinic-") and o.clinic_id.endswith(o.id.hex[:6])
