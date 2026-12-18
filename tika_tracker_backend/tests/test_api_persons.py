"""API tests for profile, schedule and family endpoints, including every permission denial
(SRS section 10: "no record readable without permission"; NFR-SEC-03, NFR-SEC-04, FR-FAM-01, FR-FAM-02)."""
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.models import AuditLog, Consent, Permission, Person
from seed.seed import PHONES
from tests.conftest import auth

RINA, KARIM, ABDUL, RAFI, NUSRAT, BABY = ("TT-2048-0312", "TT-1082-4951", "TT-7701-6204", "TT-2017-0834",
                                          "TT-2012-7716", "TT-2026-1201")
TRAVELLER = "TT-6512-1180"  # agency traveller, not registered at Ward 7
NOT_FOUND = "Record not found or not shared with you"


def db():
    from app.db import SessionLocal
    return SessionLocal()


# ---------------- authentication ----------------

@pytest.mark.parametrize("path", ["/me", "/me/family", f"/persons/{RAFI}", f"/persons/{RAFI}/schedule"])
def test_requires_sign_in(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_sign_in_returns_tika_id_not_internal_id(client):
    r = client.post("/auth/login", json={"phone": PHONES["rina"], "password": "Tika@2026", "panel": "family"})
    assert r.status_code == 200, r.text
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()
    assert me["tika_id"] == RINA and me["role"] == "family" and "person_id" not in me and "password_hash" not in me


def test_sign_in_rejects_unknown_fields_and_bad_phone(client):
    body = {"phone": PHONES["rina"], "password": "Tika@2026", "panel": "family"}
    assert client.post("/auth/login", json={**body, "role": "admin"}).status_code == 422
    assert client.post("/auth/login", json={**body, "phone": "12345678901"}).status_code == 401


# ---------------- family view (FR-FAM-01) ----------------

def test_rina_sees_whole_household_with_relations_and_generations(client):
    r = client.get("/me/family", headers=auth(PHONES["rina"]))
    assert r.status_code == 200
    body = r.json()
    m = {x["tika_id"]: x for x in body["members"]}
    assert body["total"] == 6 and body["members"][0]["tika_id"] == RINA
    assert {k: v["relation"] for k, v in m.items()} == {
        RINA: "self", KARIM: "husband", ABDUL: "father_in_law", RAFI: "son", NUSRAT: "daughter", BABY: "daughter"}
    assert (m[ABDUL]["generation"], m[RINA]["generation"], m[KARIM]["generation"], m[RAFI]["generation"]) == (0, 1, 1, 2)
    assert sorted(m[RAFI]["parents"]) == sorted([RINA, KARIM])
    assert m[KARIM]["parents"] == [ABDUL] and m[RINA]["spouse"] == KARIM
    assert m[ABDUL]["i_am_caregiver"] is True


def test_household_statuses_match_the_demo_story(client):
    m = {x["tika_id"]: x for x in client.get("/me/family", headers=auth(PHONES["rina"])).json()["members"]}
    assert m[RAFI]["status"] == "due_soon"
    assert (m[RAFI]["next"]["vaccine_code"], m[RAFI]["next"]["dose_no"]) == ("RABIES", 3)
    assert m[BABY]["status"] == "due" and m[BABY]["next"]["vaccine_code"] in ("BCG", "OPV")
    assert m[ABDUL]["status"] == "due_soon" and m[ABDUL]["next"]["vaccine_code"] == "FLU"
    assert {m[x]["status"] for x in (RINA, KARIM, NUSRAT)} == {"up_to_date"}


def test_karim_sees_relations_from_his_side(client):
    m = {x["tika_id"]: x for x in client.get("/me/family", headers=auth(PHONES["karim"])).json()["members"]}
    assert m[ABDUL]["relation"] == "father" and m[RINA]["relation"] == "wife"
    assert m[RINA]["access"] == "view" and m[RAFI]["access"] == "manage"


def test_family_endpoint_is_family_only(client):
    assert client.get("/me/family", headers=auth(PHONES["clinic"])).status_code == 403


# ---------------- profile and schedule ----------------

def test_parent_reads_child_profile_with_alert_recipients(client):
    r = client.get(f"/persons/{RAFI}", headers=auth(PHONES["rina"]))
    assert r.status_code == 200
    p = r.json()
    assert p["access"] == "manage"
    assert [(a["tika_id"], a["role"]) for a in p["alert_recipients"]] == [(RINA, "first"), (KARIM, "escalation")]
    given = [(d["vaccine_code"], d["dose_no"]) for d in p["doses"] if d["status"] == "given"]
    assert given == [("RABIES", 1), ("RABIES", 2)]


def test_adult_gets_own_reminders_and_caregiver_too(client):
    p = client.get(f"/persons/{ABDUL}", headers=auth(PHONES["rina"])).json()
    assert [(a["tika_id"], a["role"]) for a in p["alert_recipients"]] == [(ABDUL, "first"), (RINA, "first"), (KARIM, "escalation")]


def test_schedule_endpoint_reports_rules_version_and_review_state(client):
    s = client.get(f"/persons/{RAFI}/schedule", headers=auth(PHONES["rina"])).json()
    assert s["rules_version"] and s["rules_reviewed"] is False
    assert s["next"]["due_date"] == (__import__("datetime").date.fromisoformat(s["today"]) + timedelta(days=1)).isoformat()


def test_men_td_history_is_shown_as_given(client):
    p = client.get(f"/persons/{KARIM}", headers=auth(PHONES["karim"])).json()
    assert [(d["vaccine_code"], d["status"]) for d in p["doses"]] == [("TD", "given")]


def test_responses_never_expose_identifiers(client):
    text = client.get(f"/persons/{RINA}", headers=auth(PHONES["rina"])).text + \
        client.get("/me/family", headers=auth(PHONES["rina"])).text
    for leak in ("nid_hash", "brn_hash", "phone", "01700000001", "1700000001", "person_id"):
        assert leak not in text


# ---------------- denials (NFR-SEC-03) ----------------

def test_tika_id_format_is_validated(client):
    assert client.get("/persons/DROP-TABLE", headers=auth(PHONES["rina"])).status_code == 422


def test_unknown_and_unshared_records_look_the_same(client):
    unknown = client.get("/persons/TT-0000-0000", headers=auth(PHONES["rina"]))
    unshared = client.get(f"/persons/{TRAVELLER}", headers=auth(PHONES["rina"]))
    assert unknown.status_code == unshared.status_code == 404
    assert unknown.json() == unshared.json() == {"detail": NOT_FOUND}


def test_new_account_without_record_sees_nothing(client):
    tok = client.post("/auth/register", json={"phone": "01799999999", "password": "synthetic-pass-1", "display_name": "New",
                                               "role": "family"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get(f"/persons/{RAFI}", headers=h).status_code == 404
    assert client.get("/me/family", headers=h).status_code == 409


@pytest.mark.parametrize("role", ["agency", "admin"])
def test_agency_and_admin_cannot_open_health_records(client, role):
    # Abdul consented to share his Hajj status with the agency, not his full record.
    for tid in (ABDUL, RAFI):
        assert client.get(f"/persons/{tid}", headers=auth(PHONES[role])).status_code == 404


def test_clinic_reads_consented_ward_patient_but_not_others(client):
    r = client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"]))
    assert r.status_code == 200 and r.json()["access"] == "clinic"
    assert client.get(f"/persons/{TRAVELLER}", headers=auth(PHONES["clinic"])).status_code == 404


def test_withdrawn_clinic_consent_blocks_clinic(client, fresh_seed):
    with db() as s:
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        s.execute(update(Consent).where(Consent.person_id == rafi.id, Consent.scope == "clinic_share")
                  .values(withdrawn_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc)))
        s.commit()
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).status_code == 404


def test_parent_access_ends_at_18(client, fresh_seed):
    """FR-FAM-02: management by a parent stops automatically at 18; she then chooses who keeps access."""
    from app import clock
    with db() as s:
        today = clock.today(s)
        s.execute(update(Person).where(Person.tika_id == NUSRAT).values(dob=today.replace(year=today.year - 18)))
        s.commit()
    assert client.get(f"/persons/{NUSRAT}", headers=auth(PHONES["rina"])).status_code == 404
    members = [m["tika_id"] for m in client.get("/me/family", headers=auth(PHONES["rina"])).json()["members"]]
    assert NUSRAT not in members and len(members) == 5


def test_revoked_and_expired_permissions_block(client, fresh_seed):
    import datetime as dt
    with db() as s:
        abdul = s.scalar(select(Person).where(Person.tika_id == ABDUL))
        s.execute(update(Permission).where(Permission.owner_id == abdul.id).values(status="revoked"))
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        s.execute(update(Permission).where(Permission.owner_id == rafi.id)
                  .values(expires_at=dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)))
        s.commit()
    assert client.get(f"/persons/{ABDUL}", headers=auth(PHONES["rina"])).status_code == 404
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["rina"])).status_code == 404


# ---------------- audit (NFR-SEC-04) ----------------

def test_reads_and_denials_are_audited_without_personal_data(client):
    client.get(f"/persons/{RAFI}", headers=auth(PHONES["rina"]))
    client.get(f"/persons/{TRAVELLER}", headers=auth(PHONES["rina"]))
    with db() as s:
        rows = s.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(2)).all()
    assert (rows[1].action, rows[1].target) == ("person.read", RAFI)
    assert (rows[0].action, rows[0].target) == ("person.read.denied", TRAVELLER)
    assert all(r.actor.startswith("family:") and "Rina" not in r.actor for r in rows)
