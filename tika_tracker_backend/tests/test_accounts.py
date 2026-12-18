"""Accounts, sign-in and panels (SRS 3.13: FR-ACC-01..07, NFR-SEC-06). Every seeded demo account is a real account."""
import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import Account, AuditLog
from app.security import phone_lookup_hash
from seed.seed import DEMO_ACCOUNTS, PHONES
from tests.test_admin_billing import db, h, org_id

DEMO_PW = "Tika@2026"


def login(client, key_or_phone, panel, password=DEMO_PW):
    phone = PHONES.get(key_or_phone, key_or_phone)
    return client.post("/auth/login", json={"phone": phone, "password": password, "panel": panel})


def bearer(r):
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.mark.parametrize("key,panel", [(k, role) for k, role, *_ in DEMO_ACCOUNTS])
def test_every_demo_account_signs_in_to_its_own_panel(client, key, panel):
    r = login(client, key, panel)
    assert r.status_code == 200, r.text
    me = client.get("/auth/me", headers=bearer(r)).json()
    assert me["role"] == panel and me["display_name"]


def test_me_shows_organisation_and_admin_role(client):
    ward7 = client.get("/auth/me", headers=bearer(login(client, "clinic", "clinic"))).json()
    assert ward7["org"]["name"] == "Mugda Ward 7 Clinic" and ward7["org"]["status"] == "approved"
    fin = client.get("/auth/me", headers=bearer(login(client, "admin_finance", "admin"))).json()
    assert fin["admin_role"] == "finance_officer" and fin["org"] is None
    assert fin["phone_masked"].endswith("302") and "01700000302" not in str(fin)


def test_wrong_panel_is_refused_with_a_pointer(client):
    r = login(client, "rina", "clinic")
    assert r.status_code == 403 and "Family panel" in r.json()["detail"]


def test_wrong_password_and_unknown_phone_look_the_same(client, fresh_seed):
    a = login(client, "rina", "family", password="not-the-password")
    b = login(client, "01799990000", "family")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_five_wrong_passwords_lock_for_15_minutes_and_are_audited(client, fresh_seed):
    for _ in range(5):
        assert login(client, "karim", "family", password="wrong-pass-0").status_code == 401
    assert login(client, "karim", "family").status_code == 423          # even the right password waits
    with db() as s:
        acc = s.scalar(select(Account).where(Account.phone_hash == phone_lookup_hash(PHONES["karim"])))
        acts = s.scalars(select(AuditLog.action).where(AuditLog.actor == f"family:{acc.id}")).all()
        assert acts.count("auth.login.failed") == 4 and "auth.login.lock" in acts and "auth.login.locked" in acts
        assert not any(DEMO_PW in a or "wrong-pass" in a for a in acts)


def test_register_rules(client, fresh_seed):
    body = {"phone": "01799990001", "password": "synthetic-pass-1", "display_name": "Shila", "role": "family"}
    assert client.post("/auth/register", json={**body, "password": "short"}).status_code == 422
    assert client.post("/auth/register", json={**body, "password": "12345678901"}).status_code == 422
    assert client.post("/auth/register", json={**body, "password": "pw01799990001x"}).status_code == 422   # phone in it
    assert client.post("/auth/register", json={**body, "role": "admin"}).status_code == 422     # no self-made admins
    r = client.post("/auth/register", json=body)
    assert r.status_code == 201
    assert client.post("/auth/register", json=body).status_code == 409
    assert login(client, "01799990001", "family", password="synthetic-pass-1").status_code == 200
    with db() as s:
        acc = s.scalar(select(Account).where(Account.phone_hash == phone_lookup_hash("01799990001")))
        assert acc.password_hash.startswith("scrypt$") and "synthetic-pass-1" not in acc.password_hash
        assert acc.is_demo is False and acc.phone_verified_at is None


def test_password_change_ends_older_sessions(client, fresh_seed):
    old = bearer(login(client, "karim", "family"))
    assert client.post("/auth/password", headers=old, json={"current_password": "nope-nope-1", "new_password": "fresh-pass-22"}).status_code == 403
    r = client.post("/auth/password", headers=old, json={"current_password": DEMO_PW, "new_password": "fresh-pass-22"})
    assert r.status_code == 200
    assert client.get("/auth/me", headers=old).status_code == 401
    assert client.get("/auth/me", headers=bearer(r)).status_code == 200
    assert login(client, "karim", "family").status_code == 401
    assert login(client, "karim", "family", password="fresh-pass-22").status_code == 200


def test_demo_accounts_list_only_in_demo_mode(client, monkeypatch):
    r = client.get("/auth/demo-accounts?panel=clinic").json()
    assert r["password"] == DEMO_PW
    assert {a["display_name"] for a in r["accounts"]} == {"Mugda Ward 7 care team", "Mugda General billing desk", "Kamalapur clinic in-charge"}
    assert all(a["role"] == "clinic" for a in r["accounts"]) and "hash" not in str(r)
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    assert client.get("/auth/demo-accounts").status_code == 404


def test_otp_only_verifies_the_signed_in_accounts_phone(client, fresh_seed):
    assert client.post("/auth/otp", json={"phone": PHONES["rina"]}).status_code == 401       # no longer a sign-in route
    hk = h("karim")
    assert client.post("/auth/otp", headers=hk).status_code == 200
    assert client.post("/auth/verify", headers=hk, json={"code": "123456"}).json() == {"phone_verified": True}
    assert client.get("/auth/me", headers=hk).json()["phone_verified"] is True


def test_applicant_waits_then_gets_the_clinic_after_approval(client, fresh_seed):
    """FR-ACC-05: Kamalapur's in-charge signs in, sees only the pending application; after approval the clinic opens."""
    kp = bearer(login(client, "clinic3", "clinic"))
    me = client.get("/auth/me", headers=kp).json()
    assert me["org"]["status"] == "pending" and me["clinic_id"] is None
    assert client.get("/clinics/anything/overdue", headers=kp).status_code == 403
    r = client.post(f"/admin/orgs/{org_id('Kamalapur Community Clinic')}/decision", headers=h("admin_verify"), json={"decision": "approve"})
    assert r.status_code == 200, r.text
    me = client.get("/auth/me", headers=kp).json()
    assert me["org"]["status"] == "approved" and me["clinic_id"]
    assert client.get(f"/clinics/{me['clinic_id']}/overdue", headers=kp).status_code == 200


def test_employer_panel_account_sees_its_plan(client):
    hr = bearer(login(client, "employer", "employer"))
    me = client.get("/billing/me", headers=hr).json()
    assert me["owner_name"] == "Shapla Knitwear Ltd (sample)"


def test_demo_accounts_cannot_sign_in_outside_demo_mode(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    assert login(client, "admin", "admin").status_code == 401


def test_wrong_current_password_counts_towards_the_lockout(client, fresh_seed):
    hk = bearer(login(client, "karim", "family"))
    for _ in range(5):
        assert client.post("/auth/password", headers=hk, json={"current_password": "nope-nope-1", "new_password": "fresh-pass-22"}).status_code == 403
    assert login(client, "karim", "family").status_code == 423


def test_rejected_applicant_can_apply_again(client, fresh_seed):
    from seed.seed import sample_licence_pdf
    pdf = sample_licence_pdf("SAMPLE", ["test"])
    kp = bearer(login(client, "clinic3", "clinic"))
    form = {"type": "clinic", "name": "Kamalapur Community Clinic (resubmitted)", "address": "Kamalapur", "contact_name": "In-charge",
            "contact_phone": "01700000120", "licence_no": "SAMPLE-FAC-0032", "licence_kind": "facility_licence"}
    files = {"licence": ("l.pdf", pdf, "application/pdf")}
    assert client.post("/orgs/apply", headers=kp, data=form, files=files).status_code == 409     # still pending
    assert client.post(f"/admin/orgs/{org_id('Kamalapur Community Clinic')}/decision", headers=h("admin_verify"),
                       json={"decision": "reject", "reason": "Licence unreadable"}).status_code == 200
    r = client.post("/orgs/apply", headers=kp, data=form, files=files)
    assert r.status_code == 201, r.text
    assert client.get("/auth/me", headers=kp).json()["org"]["name"] == "Kamalapur Community Clinic (resubmitted)"


def test_unknown_phone_probes_are_audited_without_the_phone(client):
    login(client, "01799990099", "family")
    with db() as s:
        rows = s.scalars(select(AuditLog).where(AuditLog.action == "auth.login.failed.unknown")).all()
        assert rows and all("01799990099" not in (r.target or "") for r in rows)
