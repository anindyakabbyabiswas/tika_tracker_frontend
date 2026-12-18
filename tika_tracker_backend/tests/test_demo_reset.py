"""Demo-only UC-6 reset: the stage script can run twice without a re-seed, and nothing outside UC-6 is touched."""
from sqlalchemy import func, select

from app.config import get_settings
from app.models import AuditLog, Clinic, Dose, Organization, Subscription
from tests.test_admin_billing import RAFI, RINA, db, h, live, org_id, pay

RESET = "/admin/demo/reset-uc6"


def run_uc6(client):
    kp = org_id("Kamalapur Community Clinic")
    r = client.post(f"/admin/orgs/{kp}/decision", headers=h("admin_verify"),
                    json={"decision": "approve", "plan": {"plan_code": "clinic", "mode": "complimentary", "days": 30}})
    assert r.status_code == 200, r.text
    r = client.post("/admin/subscriptions/grant", headers=h("admin_finance"), json={"tika_id": RINA, "plan_code": "family_plus", "reason": "pilot"})
    assert r.status_code == 200, r.text
    inv = client.post("/billing/invoices", headers=h("clinic2"), json={"plan_code": "clinic"}).json()
    assert pay(client, inv["id"], "PO 552901").status_code == 200
    waiting = client.get("/admin/payments?status=submitted", headers=h("admin_finance")).json()
    assert client.post(f"/admin/payments/{waiting[0]['id']}/verify", headers=h("admin_finance")).status_code == 200


def overview(client):
    o = client.get("/admin/overview", headers=h("admin")).json()
    return o["pending_orgs"], o["paying"], o["granted"], o["payments_waiting"]


def test_reset_puts_uc6_back_and_the_script_runs_again(client, fresh_seed):
    seeded = overview(client)
    assert seeded == (1, 1, 1, 0)
    with db() as s:
        doses, ward7_plans = s.scalar(select(func.count(Dose.id))), s.scalar(select(func.count(Subscription.id)).where(Subscription.owner_org_id.is_not(None)))
    run_uc6(client)
    assert overview(client) == (0, 2, 3, 0)
    other = client.post("/admin/subscriptions/grant", headers=h("admin_finance"), json={"tika_id": RAFI, "plan_code": "family_plus", "reason": "pilot"})
    assert other.status_code == 200, other.text                                      # not part of UC-6: must survive

    r = client.post(RESET, headers=h("admin"))
    assert r.status_code == 200, r.text
    assert r.json() == {"pending_org": True, "paying_org": True, "plans_removed": 3, "clinic_row_kept": False}
    with db() as s:
        assert live(s, tika_id=RAFI).id.hex == other.json()["id"].replace("-", "")
    client.post(f"/admin/subscriptions/{other.json()['id']}/revoke", headers=h("admin_finance"), json={"reason": "test over"})
    assert overview(client) == seeded
    again = client.post(RESET, headers=h("admin")).json()                              # idempotent
    assert again["plans_removed"] == 0 and overview(client) == seeded
    assert client.get("/billing/me", headers=h("rina")).json()["plan"] is None
    assert client.get("/billing/me", headers=h("clinic2")).json()["plan"] is None
    with db() as s:
        kp = s.scalar(select(Organization).where(Organization.name == "Kamalapur Community Clinic"))
        assert kp.status == "pending" and kp.clinic_id is None
        assert s.scalar(select(func.count(Clinic.id)).where(Clinic.name == kp.name)) == 0
        assert s.scalar(select(func.count(Dose.id))) == doses                          # records untouched
        assert s.scalar(select(func.count(Subscription.id)).where(Subscription.owner_org_id.is_not(None))) == ward7_plans             # Ward 7 + Baitul Safar kept
        assert s.scalars(select(AuditLog.action).where(AuditLog.action.like("demo.reset_uc6%"))).all()
        assert s.scalars(select(AuditLog.action).where(AuditLog.action.like("payment.verify%"))).all()   # history kept
    run_uc6(client)                                                                    # same draft number again
    assert overview(client) == (0, 2, 3, 0)


def test_reset_is_super_admin_only_and_demo_only(client, fresh_seed, monkeypatch):
    for key in ("admin_finance", "admin_verify", "admin_content", "rina", "clinic2"):
        assert client.post(RESET, headers=h(key)).status_code == 403
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    assert client.post(RESET, headers=h("admin")).status_code == 404
