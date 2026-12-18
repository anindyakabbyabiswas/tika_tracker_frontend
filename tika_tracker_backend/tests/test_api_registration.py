"""Registration, duplicate check, family links and consent (UC-1: FR-REG-01..06, FR-FAM-01..03, NFR-PRV-01)."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, Permission, Person
from seed.seed import PHONES
from tests.conftest import auth

RINA, KARIM, RAFI, NUSRAT = "TT-2048-0312", "TT-1082-4951", "TT-2017-0834", "TT-2012-7716"
RAFI_BRN = "20172694511023456"
RINA_NID = "4612049871"


def db():
    from app.db import SessionLocal
    return SessionLocal()


@pytest.fixture(autouse=True)
def _no_rate_limit_carryover():
    from app.services import registration
    registration._checks.clear()


def child(**kw):
    body = dict(name_en="Tuhin Akter", name_bn="তুহিন আক্তার", dob=str(date.today() - timedelta(days=800)), sex="M",
                id_type="brn", id_number="20242694511099999", relation="child", consent_family_share=True)
    body.update(kw)
    return body


def new_account(client, phone="01799999001", verify=True) -> dict:
    """A self sign-up (SRS 3.13): phone + password, then (by default) the phone verified by OTP, which a record
    takeover needs."""
    r = client.post("/auth/register", json={"phone": phone, "password": "synthetic-pass-1", "display_name": "New user", "role": "family"})
    assert r.status_code == 201, r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    if verify:
        assert client.post("/auth/otp", headers=h).json()["demo_code"] == "123456"
        assert client.post("/auth/verify", json={"code": "123456"}, headers=h).json() == {"phone_verified": True}
    return h


def test_add_child_creates_record_link_and_parent_access(client, fresh_seed):
    r = client.post("/persons", json=child(), headers=auth(PHONES["rina"]))
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "created" and out["person"]["tika_id"].startswith("TT-")
    fam = client.get("/me/family", headers=auth(PHONES["rina"])).json()
    new = next(m for m in fam["members"] if m["tika_id"] == out["person"]["tika_id"])
    assert new["relation"] == "son" and new["access"] == "manage"
    with db() as s:
        p = s.scalar(select(Person).where(Person.tika_id == out["person"]["tika_id"]))
        assert p.brn_hash and len(p.brn_hash) == 64 and "2024269451" not in p.brn_hash  # stored only as a hash
        assert s.scalar(select(AuditLog).where(AuditLog.action == "person.create", AuditLog.target == p.tika_id))


def test_same_brn_is_flagged_and_never_created_twice(client, fresh_seed):
    body = child(name_en="Rafi Akter", name_bn="রাফি আক্তার", id_number=RAFI_BRN)
    r = client.post("/persons", json=body, headers=auth(PHONES["rina"])).json()
    assert r["status"] == "possible_duplicate"
    c = r["candidates"][0]
    assert c["tika_id"] == RAFI and c["reason"] == "id" and c["in_my_family"] is True
    assert set(c) == {"tika_id", "name", "birth_year", "area", "score", "reason", "in_my_family"}  # no dob, no ids
    # confirm_new cannot override an ID match
    r = client.post("/persons", json={**body, "confirm_new": True}, headers=auth(PHONES["rina"])).json()
    assert r["status"] == "possible_duplicate"


def test_spelling_variant_without_id_asks_then_creates_on_confirm(client, fresh_seed):
    with db() as s:
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        dob = str(rafi.dob)
    body = child(name_en="Rafee Akhter", name_bn="রাফি আক্তার", dob=dob, id_type="none", id_number=None)
    r = client.post("/persons", json=body, headers=auth(PHONES["rina"])).json()
    assert r["status"] == "possible_duplicate" and r["candidates"][0]["tika_id"] == RAFI
    assert r["candidates"][0]["reason"] == "name_dob"
    r = client.post("/persons", json={**body, "confirm_new": True}, headers=auth(PHONES["rina"])).json()
    assert r["status"] == "created" and r["person"]["tika_id"] != RAFI  # never merged


def test_child_must_be_under_18_and_adult_needs_their_consent(client, fresh_seed):
    adult_dob = str(date.today() - timedelta(days=365 * 40))
    r = client.post("/persons", json=child(dob=adult_dob, id_type="nid", id_number="1234567890"), headers=auth(PHONES["rina"]))
    assert r.status_code == 422
    body = child(name_en="Jamila Begum", name_bn="জামিলা বেগম", dob=adult_dob, sex="F", id_type="nid",
                 id_number="1234567890", relation="cared_for")
    assert client.post("/persons", json=body, headers=auth(PHONES["rina"])).status_code == 422
    r = client.post("/persons", json={**body, "their_consent": True}, headers=auth(PHONES["rina"]))
    assert r.json()["status"] == "created"


@pytest.mark.parametrize("bad", [{"id_number": "123"}, {"id_type": "brn", "id_number": "12345678901"},
                                 {"id_type": "none", "id_number": "20242694511099999"}, {"dob": "2099-01-01"},
                                 {"sex": "Q"}, {"extra": 1}])
def test_invalid_input_rejected(client, bad):
    assert client.post("/persons", json=child(**bad), headers=auth(PHONES["rina"])).status_code == 422


def test_clinic_and_agency_cannot_register(client):
    for who in ("clinic", "agency"):
        assert client.post("/persons", json=child(), headers=auth(PHONES[who])).status_code == 403


def test_self_registration_for_new_account(client, fresh_seed):
    h = new_account(client)
    body = dict(name_en="Shila Rahman", name_bn="শিলা রহমান", dob="1995-05-05", sex="F", id_type="nid",
                id_number="1995123456789", relation="self", phone="01799999001", consent_family_share=True)
    assert client.post("/persons", json={**body, "phone": "01799999002"}, headers=h).status_code == 422
    r = client.post("/persons", json=body, headers=h).json()
    assert r["status"] == "created"
    me = client.get("/me", headers=h).json()
    assert me["tika_id"] == r["person"]["tika_id"]
    assert client.post("/persons", json=body, headers=h).status_code == 409


def test_self_registration_with_existing_nid_is_flagged(client, fresh_seed):
    h = new_account(client, "01799999003")
    body = dict(name_en="Rina Akter", name_bn="রিনা আক্তার", dob="1994-04-12", sex="F", id_type="nid",
                id_number=RINA_NID, relation="self", phone="01799999003", consent_family_share=True)
    r = client.post("/persons", json=body, headers=h).json()
    assert r["status"] == "possible_duplicate" and r["candidates"][0]["reason"] == "id"
    c = r["candidates"][0]
    # Someone else's NID reveals nothing about who holds it (review finding C1).
    assert c["in_my_family"] is False and c["tika_id"] is None and c["name"] == {"en": "", "bn": ""}
    assert c["birth_year"] == 0 and c["area"] is None


def test_link_request_needs_owner_acceptance(client, fresh_seed):
    h = new_account(client, "01799999004")
    client.post("/persons", json=dict(name_en="Habib Kabir", name_bn="হাবিব কবির", dob="1990-01-01", sex="M",
                                      id_type="none", relation="self", phone="01799999004",
                                      consent_family_share=True), headers=h)
    r = client.post("/relationships", json={"tika_id": RINA, "relation": "sibling"}, headers=h).json()
    assert r["status"] == "pending"
    assert client.get(f"/persons/{RINA}", headers=h).status_code == 404  # not before Rina accepts
    reqs = client.get("/relationships/requests", headers=auth(PHONES["rina"])).json()
    assert len(reqs) == 1 and reqs[0]["from_name"]["en"] == "Habib Kabir"
    assert client.post(f"/relationships/requests/{reqs[0]['id']}/accept", headers=auth(PHONES["rina"])).status_code == 204
    assert client.get(f"/persons/{RINA}", headers=h).status_code == 200


def test_link_to_unknown_or_existing_gives_no_lookup(client, fresh_seed):
    r = client.post("/relationships", json={"phone": "01711111111", "relation": "spouse"}, headers=auth(PHONES["rina"]))
    assert r.json()["status"] == "invited"
    r = client.post("/relationships", json={"tika_id": RAFI, "relation": "child"}, headers=auth(PHONES["rina"]))
    assert r.json()["status"] == "already_linked"


def test_stranger_cannot_answer_someone_elses_request(client, fresh_seed):
    h = new_account(client, "01799999005")
    client.post("/persons", json=dict(name_en="Arif Islam", name_bn="আরিফ ইসলাম", dob="1991-01-01", sex="M",
                                      id_type="none", relation="self", phone="01799999005",
                                      consent_family_share=True), headers=h)
    client.post("/relationships", json={"tika_id": NUSRAT, "relation": "child"}, headers=h)
    req_id = client.get("/relationships/requests", headers=auth(PHONES["rina"])).json()[0]["id"]
    assert client.post(f"/relationships/requests/{req_id}/accept", headers=h).status_code == 404


def test_withdraw_manage_consent_revokes_access(client, fresh_seed):
    rina = auth(PHONES["rina"])
    body = child(name_en="Jamila Begum", name_bn="জামিলা বেগম", dob=str(date.today() - timedelta(days=365 * 60)), sex="F",
                 id_type="none", id_number=None, relation="cared_for", their_consent=True)
    tid = client.post("/persons", json=body, headers=rina).json()["person"]["tika_id"]
    consents = client.get(f"/persons/{tid}/consents", headers=rina).json()
    manage = next(c for c in consents if c["scope"] == "manage")
    assert manage["granted_to"] == f"person:{RINA}"
    assert client.delete(f"/consents/{manage['id']}", headers=rina).status_code == 204
    assert client.get(f"/persons/{tid}", headers=rina).status_code == 404
    with db() as s:
        p = s.scalar(select(Person).where(Person.tika_id == tid))
        assert s.scalar(select(Permission.status).where(Permission.owner_id == p.id)) == "revoked"


def test_consents_need_manage_access(client, fresh_seed):
    # Karim only views Rina's record: he may not read or change her consents (same 404 as "not shared").
    assert client.get(f"/persons/{RINA}/consents", headers=auth(PHONES["karim"])).status_code == 404
    r = client.post("/consents", json={"tika_id": RINA, "scope": "clinic_share", "granted_to": "clinic:mugda-w7"},
                    headers=auth(PHONES["karim"]))
    assert r.status_code == 404
    r = client.post("/consents", json={"tika_id": RINA, "scope": "clinic_share", "granted_to": "anyone"},
                    headers=auth(PHONES["rina"]))
    assert r.status_code == 422


def test_name_match_outside_family_shows_only_initials(client, fresh_seed):
    h = new_account(client, "01799999006")
    with db() as s:
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        dob = str(rafi.dob)
    body = dict(name_en="Rafi Akter", name_bn="রাফি আক্তার", dob=dob, sex="M", id_type="none", relation="self",
                phone="01799999006", consent_family_share=True)
    c = client.post("/persons", json=body, headers=h).json()["candidates"][0]
    assert c["tika_id"] is None and c["name"]["en"] == "R. A."
    with db() as s:  # the disclosure is audited against the matched record
        assert s.scalar(select(AuditLog).where(AuditLog.action == "person.duplicate_match", AuditLog.target == RAFI))


def test_duplicate_checks_are_rate_limited(client, fresh_seed, monkeypatch):
    from app.services import registration
    monkeypatch.setattr(registration, "CHECKS_PER_HOUR", 2)
    body = child(name_en="Rafi Akter", name_bn="রাফি আক্তার", id_number=RAFI_BRN)
    codes = [client.post("/persons", json=body, headers=auth(PHONES["rina"])).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_phone_invite_does_not_reveal_registration(client, fresh_seed):
    known = client.post("/relationships", json={"phone": PHONES["abdul"], "relation": "parent"}, headers=auth(PHONES["karim"])).json()
    unknown = client.post("/relationships", json={"phone": "01711111112", "relation": "parent"}, headers=auth(PHONES["karim"])).json()
    assert known == unknown


def test_grant_is_idempotent_and_withdraw_really_ends_sharing(client, fresh_seed):
    rina = auth(PHONES["rina"])
    body = {"tika_id": RAFI, "scope": "clinic_share", "granted_to": "clinic:mugda-w7"}
    a = client.post("/consents", json=body, headers=rina).json()
    b = client.post("/consents", json=body, headers=rina).json()
    assert a["id"] == b["id"]
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).status_code == 200
    assert client.delete(f"/consents/{a['id']}", headers=rina).status_code == 204
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).status_code == 404


def test_person_access_cannot_be_granted_by_consent_endpoint(client):
    r = client.post("/consents", json={"tika_id": RINA, "scope": "manage", "granted_to": f"person:{KARIM}"},
                    headers=auth(PHONES["rina"]))
    assert r.status_code == 422
    r = client.post("/consents", json={"tika_id": RINA, "scope": "clinic_share", "granted_to": "agency:baitul-safar"},
                    headers=auth(PHONES["rina"]))
    assert r.status_code == 422


def test_link_edges_written_only_on_accept_and_adult_answers_for_self(client, fresh_seed):
    from app.models import Relationship
    h = new_account(client, "01799999007")
    client.post("/persons", json=dict(name_en="Imran Ahmed", name_bn="ইমরান আহমেদ", dob="1980-01-01", sex="M",
                                      id_type="none", relation="self", phone="01799999007",
                                      consent_family_share=True), headers=h)
    # Ask to link to Abdul (an adult Rina manages): only Abdul could answer, not Rina.
    client.post("/relationships", json={"tika_id": "TT-7701-6204", "relation": "sibling"}, headers=h)
    assert client.get("/relationships/requests", headers=auth(PHONES["rina"])).json() == []
    # Ask to link to Rafi (a minor): Rina answers; no edge exists until she accepts.
    client.post("/relationships", json={"tika_id": RAFI, "relation": "child"}, headers=h)
    with db() as s:
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        imran = s.scalar(select(Person).where(Person.name_en == "Imran Ahmed"))
        edges = lambda: s.scalars(select(Relationship).where(Relationship.from_id == imran.id)).all()
        assert edges() == []
        req = client.get("/relationships/requests", headers=auth(PHONES["rina"])).json()
        assert req[0]["relation"] == "child"
        client.post(f"/relationships/requests/{req[0]['id']}/decline", headers=auth(PHONES["rina"]))
        s.expire_all()
        assert edges() == []
        perm = s.scalar(select(Permission).where(Permission.owner_id == rafi.id, Permission.viewer_id == imran.id))
        assert perm.status == "revoked"


def _relative_registers_adult(client, phone: str | None):
    body = dict(name_en="Jamila Begum", name_bn="জামিলা বেগম", dob="1960-02-02", sex="F", id_type="nid",
                id_number="1960269451234", relation="cared_for", their_consent=True, consent_family_share=True,
                phone=phone)
    return client.post("/persons", json=body, headers=auth(PHONES["rina"])).json()["person"]["tika_id"]


def _self_signup(client, h, phone, **kw):
    body = dict(name_en="Jamila Begum", name_bn="জামিলা বেগম", dob="1960-02-02", sex="F", id_type="nid",
                id_number="1960269451234", relation="self", phone=phone, consent_family_share=True)
    body.update(kw)
    return client.post("/persons", json=body, headers=h).json()


def test_adult_claims_record_with_same_nid_and_phone(client, fresh_seed):
    tid = _relative_registers_adult(client, "01799999010")
    h = new_account(client, "01799999010")
    r = _self_signup(client, h, "01799999010")
    assert r["status"] == "claimed" and r["person"]["tika_id"] == tid
    assert client.get("/me", headers=h).json()["tika_id"] == tid
    # She now sees and controls Rina's access to her record (FR-FAM-03), and Rina keeps it until withdrawn.
    consents = client.get(f"/persons/{tid}/consents", headers=h).json()
    assert any(c["scope"] == "manage" and c["granted_to"] == f"person:{RINA}" for c in consents)
    assert client.get(f"/persons/{tid}", headers=auth(PHONES["rina"])).status_code == 200
    with db() as s:
        assert s.scalar(select(AuditLog).where(AuditLog.action == "person.claim.stored", AuditLog.target == tid))


def test_claim_needs_an_otp_verified_phone_not_just_a_password(client, fresh_seed):
    """SRS 3.13: a password account does not prove it owns the phone, so it cannot take a record over."""
    _relative_registers_adult(client, "01799999014")
    h = new_account(client, "01799999014", verify=False)
    assert _self_signup(client, h, "01799999014")["status"] != "claimed"


def test_claim_needs_matching_phone_and_dob_and_happens_once(client, fresh_seed):
    _relative_registers_adult(client, "01799999011")
    other = new_account(client, "01799999012")   # knows the NID but not her phone
    r = _self_signup(client, other, "01799999012")
    assert r["status"] == "possible_duplicate" and r["candidates"][0]["tika_id"] is None
    h = new_account(client, "01799999011")
    assert _self_signup(client, h, "01799999011", dob="1960-02-03")["status"] == "possible_duplicate"
    assert _self_signup(client, h, "01799999011")["status"] == "claimed"


def test_record_without_phone_cannot_be_claimed(client, fresh_seed):
    _relative_registers_adult(client, None)
    h = new_account(client, "01799999013")
    assert _self_signup(client, h, "01799999013")["status"] == "possible_duplicate"


def test_child_record_takes_no_phone(client, fresh_seed):
    r = client.post("/persons", json=child(phone="01799999014"), headers=auth(PHONES["rina"]))
    assert r.status_code == 422


def test_claim_via_government_phone_nid_record_without_stored_phone(client, fresh_seed):
    from app.models import DemoSimRegistry
    from app.security import hash_identifier, phone_lookup_hash
    tid = _relative_registers_adult(client, None)          # the relative did not add her phone
    with db() as s:                                         # synthetic "government" record: phone -> her NID
        s.add(DemoSimRegistry(phone_hash=phone_lookup_hash("01799999020"), nid_hash=hash_identifier("nid", "1960269451234")))
        s.commit()
    h = new_account(client, "01799999020")
    r = _self_signup(client, h, "01799999020")
    assert r["status"] == "claimed" and r["person"]["tika_id"] == tid
    with db() as s:
        p = s.scalar(select(Person).where(Person.tika_id == tid))
        assert p.phone_hash == phone_lookup_hash("01799999020")
        assert s.scalar(select(AuditLog).where(AuditLog.action == "person.claim.registry", AuditLog.target == tid))


def test_registry_number_for_another_nid_cannot_claim(client, fresh_seed):
    from app.models import DemoSimRegistry
    from app.security import hash_identifier, phone_lookup_hash
    _relative_registers_adult(client, None)
    with db() as s:
        s.add(DemoSimRegistry(phone_hash=phone_lookup_hash("01799999021"), nid_hash=hash_identifier("nid", "1111111111")))
        s.commit()
    h = new_account(client, "01799999021")
    assert _self_signup(client, h, "01799999021")["status"] == "possible_duplicate"


def test_registry_off_means_stored_phone_only(client, fresh_seed, monkeypatch):
    from app.config import get_settings
    from app.models import DemoSimRegistry
    from app.security import hash_identifier, phone_lookup_hash
    _relative_registers_adult(client, None)
    with db() as s:
        s.add(DemoSimRegistry(phone_hash=phone_lookup_hash("01799999022"), nid_hash=hash_identifier("nid", "1960269451234")))
        s.commit()
    monkeypatch.setattr(get_settings(), "nid_registry", "none")
    h = new_account(client, "01799999022")
    assert _self_signup(client, h, "01799999022")["status"] == "possible_duplicate"
