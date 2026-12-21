"""A person picks one or several approved clinics at registration; nothing is assumed (no default clinic).
Each chosen clinic gets its own consent and sees the person; unchosen clinics see nothing."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Consent, Person
from seed.seed import PHONES
from tests.conftest import auth
from tests.test_api_registration import new_account

W7, GEN = "mugda-w7", "mugda-gen"
W7_STAFF, GEN_STAFF = PHONES["clinic"], PHONES["clinic2"]
BODY = dict(name_en="Shila Rahman", name_bn="শিলা রহমান", dob="1995-05-05", sex="F", id_type="nid",
            id_number="1995123456789", relation="self", phone="01799999001", consent_family_share=True)


def _sees(client, phone, tika_id):
    return client.get(f"/persons/{tika_id}", headers=auth(phone)).status_code == 200


def _register(client, phone="01799999001", **extra):
    h = new_account(client, phone)
    r = client.post("/persons", json={**BODY, "phone": phone, **extra}, headers=h)
    assert r.status_code == 200, r.text
    return h, r.json()["person"]["tika_id"]


def _clinic_consents(tika_id):
    with SessionLocal() as s:
        p = s.scalar(select(Person).where(Person.tika_id == tika_id))
        rows = s.scalars(select(Consent).where(Consent.person_id == p.id, Consent.scope == "clinic_share",
                                               Consent.withdrawn_at.is_(None))).all()
        return p.clinic_id, sorted(c.granted_to for c in rows)


def test_directory_lists_only_approved_clinics_to_families(client):
    ids = {c["id"] for c in client.get("/clinics", headers=auth(PHONES["rina"])).json()}
    assert {W7, GEN} <= ids
    assert client.get("/clinics", headers=auth(W7_STAFF)).status_code == 403


def test_self_registration_with_two_clinics_shares_with_both(client, fresh_seed):
    _, tid = _register(client, clinic_ids=[GEN, W7])
    home, consents = _clinic_consents(tid)
    assert home == GEN and consents == [f"clinic:{GEN}", f"clinic:{W7}"]
    assert _sees(client, W7_STAFF, tid) and _sees(client, GEN_STAFF, tid)


def test_no_clinic_is_assumed(client, fresh_seed):
    _, tid = _register(client)
    assert _clinic_consents(tid) == (None, [])
    assert not _sees(client, W7_STAFF, tid) and not _sees(client, GEN_STAFF, tid)


def test_only_the_chosen_clinic_sees_the_person(client, fresh_seed):
    _, tid = _register(client, clinic_ids=[GEN])
    assert _sees(client, GEN_STAFF, tid) and not _sees(client, W7_STAFF, tid)


def test_sharing_can_be_declined_while_still_naming_a_clinic(client, fresh_seed):
    _, tid = _register(client, clinic_ids=[W7], consent_clinic_share=False)
    assert _clinic_consents(tid) == (W7, [])
    assert not _sees(client, W7_STAFF, tid)


def test_unknown_or_unapproved_clinic_is_refused(client, fresh_seed):
    h = new_account(client, "01799999002")
    r = client.post("/persons", json={**BODY, "phone": "01799999002", "clinic_ids": ["not-a-clinic"]}, headers=h)
    assert r.status_code == 422
    assert client.get("/me", headers=h).json().get("tika_id") is None   # nothing was created


def test_one_clinic_dropping_the_person_leaves_the_other(client, fresh_seed):
    _, tid = _register(client, clinic_ids=[W7, GEN])
    assert client.delete(f"/clinics/{GEN}/patients/{tid}", headers=auth(GEN_STAFF)).status_code == 204
    assert not _sees(client, GEN_STAFF, tid) and _sees(client, W7_STAFF, tid)
    assert _clinic_consents(tid) == (W7, [f"clinic:{W7}"])


def test_overdue_list_of_each_clinic_includes_a_person_who_shares_with_several(client, fresh_seed):
    _, tid = _register(client, clinic_ids=[W7, GEN])
    for staff, cid in ((W7_STAFF, W7), (GEN_STAFF, GEN)):
        rows = client.get(f"/clinics/{cid}/patients", headers=auth(staff)).json()["rows"]
        assert tid in {r["tika_id"] for r in rows}


def test_a_relative_does_not_inherit_the_registrants_address_abroad(client):
    """Karim works in Dubai (area 'Dubai (abroad)'); his newborn lives with Rina, so she must not show as 'Dubai'."""
    r = client.post("/persons", headers=auth(PHONES["karim"]), json=dict(
        name_en="Test Baby Akter", name_bn="টেস্ট বেবি", dob="2026-12-20", sex="F", id_type="brn", id_number="20261220000000009",
        relation="child", confirm_new=True, consent_family_share=True, clinic_ids=[W7]))
    assert r.status_code == 200, r.text
    assert r.json()["person"]["area"] == "Mugda Ward 7"        # the chosen clinic's ward, not 'Dubai (abroad)'
    r2 = client.post("/persons", headers=auth(PHONES["karim"]), json=dict(
        name_en="Test Baby Two", name_bn="টেস্ট বেবি দুই", dob="2026-12-19", sex="M", id_type="brn", id_number="20261219000000008",
        relation="child", confirm_new=True, consent_family_share=True))
    assert r2.status_code == 200, r2.text
    assert r2.json()["person"]["area"] == "Mugda Ward 7"        # no clinic picked: inherits Karim's clinic (Ward 7), never Dubai
    rina = client.post("/persons", headers=auth(PHONES["rina"]), json=dict(
        name_en="Test Baby Three", name_bn="টেস্ট বেবি তিন", dob="2026-12-18", sex="F", id_type="brn", id_number="20261218000000007",
        relation="child", confirm_new=True, consent_family_share=True))
    assert rina.json()["person"]["area"] not in (None, "Dubai (abroad)")   # a local registrant still passes the address on
