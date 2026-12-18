"""Organisation rosters (SRS 3.14, FR-ORG-01..09): employees, clients, clinic patients and sharing requests.
Nothing from a record is visible before the person accepts; every route is scoped to the caller's own organisation."""
from datetime import date, timedelta

from sqlalchemy import func, select

from app.models import Account, AuditLog, Consent, Organization, OrgMember, Person, Reminder, TravelMember
from app.security import hash_password, phone_lookup_hash
from seed.seed import MORSHEDA_TIKA, PHONES
from tests.conftest import auth
from tests.test_api_registration import new_account

RINA, RAFI, KARIM = "TT-2048-0312", "TT-2017-0834", "TT-1082-4951"
AG = "baitul-safar"


def db():
    from app.db import SessionLocal
    return SessionLocal()


def employer():
    return auth(PHONES["employer"])


def shapla_id() -> str:
    with db() as s:
        return str(s.scalar(select(Organization.id).where(Organization.name == "Shapla Knitwear Ltd (sample)")))


def employees(client) -> dict:
    r = client.get(f"/employers/{shapla_id()}/employees", headers=employer())
    assert r.status_code == 200, r.text
    return r.json()


def requests_for(client, phone) -> list[dict]:
    r = client.get("/me/share-requests", headers=auth(phone))
    assert r.status_code == 200, r.text
    return r.json()


# ---------- employer ----------

def test_employer_sees_status_only_for_employees_who_share(client, fresh_seed):
    body = employees(client)
    assert (body["total"], body["shared"], body["waiting"]) == (12, 7, 3)
    by_state = {r["sharing"] for r in body["rows"]}
    assert by_state == {"shared", "waiting", "declined", "stopped"}
    for r in body["rows"]:
        if r["sharing"] == "shared":
            assert r["tika_id"] and r["status"] in ("up_to_date", "due_soon", "due", "overdue")
        else:   # nothing from the record before consent, or after it is withdrawn
            assert r["tika_id"] is None and r["status"] is None and r["next"] is None
    overdue = next(r for r in body["rows"] if r["name"] == "Shirin Akhter")
    assert overdue["status"] == "overdue" and overdue["next"]["vaccine_code"] == "TD"
    assert "doses" not in str(body) and "dob" not in str(body)
    with db() as s:
        assert s.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "employer.status_read")) >= 7


def test_add_accept_withdraw_and_remove_an_employee(client, fresh_seed):
    org = shapla_id()
    r = client.post(f"/employers/{org}/employees", headers=employer(),
                    json={"name": "Karim Akter", "phone": PHONES["karim"], "staff_no": "SK-09001", "department": "Cutting"})
    assert r.status_code == 201, r.text
    row = r.json()
    assert row["sharing"] == "waiting" and row["tika_id"] is None and row["phone_masked"].endswith("002")
    # the same number twice is refused; a bad number never reaches the database
    dup = client.post(f"/employers/{org}/employees", headers=employer(), json={"name": "Karim A", "phone": "+880 1700-000002"})
    assert dup.status_code == 409
    assert client.post(f"/employers/{org}/employees", headers=employer(), json={"name": "X Y", "phone": "12345"}).status_code == 422
    with db() as s:   # Karim has an account with a record, so he gets one SMS
        assert s.scalar(select(func.count(Reminder.id)).where(Reminder.kind == "share_request",
                                                              Reminder.dedupe_key == f"share_request:{row['id']}")) == 1

    req = next(x for x in requests_for(client, PHONES["karim"]) if x["org_type"] == "employer")
    assert req["name_given"] == "Karim Akter" and any(c["tika_id"] == KARIM and c["is_me"] for c in req["choices"])
    # someone else's record cannot be offered
    assert client.post(f"/me/share-requests/{req['id']}/accept", json={"tika_id": RINA}, headers=auth(PHONES["karim"])).status_code == 404
    # another account cannot answer it
    assert client.post(f"/me/share-requests/{req['id']}/accept", json={"tika_id": RINA}, headers=auth(PHONES["rina"])).status_code == 404
    ok = client.post(f"/me/share-requests/{req['id']}/accept", json={"tika_id": KARIM}, headers=auth(PHONES["karim"]))
    assert ok.status_code == 200 and ok.json()["status"] == "linked"
    assert client.post(f"/me/share-requests/{req['id']}/accept", json={"tika_id": KARIM}, headers=auth(PHONES["karim"])).status_code == 404

    mine = next(r for r in employees(client)["rows"] if r["id"] == row["id"])
    assert mine["sharing"] == "shared" and mine["tika_id"] == KARIM and mine["status"]

    # Manage access names the employer, and withdrawing there stops the sharing at once (FR-ORG-07)
    consents = client.get(f"/persons/{KARIM}/consents", headers=auth(PHONES["karim"])).json()
    c = next(c for c in consents if c["scope"] == "employer_status" and not c["withdrawn_at"])
    assert c["grantee_name"] == "Shapla Knitwear Ltd (sample)"
    assert client.delete(f"/consents/{c['id']}", headers=auth(PHONES["karim"])).status_code == 204
    mine = next(r for r in employees(client)["rows"] if r["id"] == row["id"])
    assert mine["sharing"] == "stopped" and mine["tika_id"] is None

    edit = client.patch(f"/employers/{org}/employees/{row['id']}", headers=employer(), json={"department": "Finishing"})
    assert edit.status_code == 200 and edit.json()["department"] == "Finishing"
    assert client.delete(f"/employers/{org}/employees/{row['id']}", headers=employer()).status_code == 204
    assert all(r["id"] != row["id"] for r in employees(client)["rows"])
    assert client.delete(f"/employers/{org}/employees/{row['id']}", headers=employer()).status_code == 404


def test_removing_a_sharing_employee_ends_the_consent(client, fresh_seed):
    org = shapla_id()
    row = next(r for r in employees(client)["rows"] if r["name"] == "Rokeya Khatun")
    assert client.delete(f"/employers/{org}/employees/{row['id']}", headers=employer()).status_code == 204
    with db() as s:
        pid = s.scalar(select(Person.id).where(Person.tika_id == row["tika_id"]))
        assert s.scalar(select(Consent.id).where(Consent.person_id == pid, Consent.scope == "employer_status",
                                                 Consent.withdrawn_at.is_(None))) is None
        assert s.scalar(select(AuditLog.id).where(AuditLog.action == "roster.employee.remove")) is not None


def test_decline_leaves_only_the_typed_name(client, fresh_seed):
    req = next(x for x in requests_for(client, PHONES["morsheda"]) if x["org_type"] == "employer")
    r = client.post(f"/me/share-requests/{req['id']}/decline", headers=auth(PHONES["morsheda"]))
    assert r.status_code == 200 and r.json()["status"] == "declined"
    row = next(r for r in employees(client)["rows"] if r["id"] == req["id"])
    assert row["sharing"] == "declined" and row["tika_id"] is None
    assert all(x["id"] != req["id"] for x in requests_for(client, PHONES["morsheda"]))


def _other_employer(client, status="approved") -> dict:
    """A second employer organisation with its own HR account."""
    with db() as s:
        o = Organization(type="employer", name=f"Other Garments ({status})", address="Dhaka", contact_name="HR",
                         licence_no="SAMPLE-X", status=status)
        s.add(o)
        s.flush()
        s.add(Account(phone_hash=phone_lookup_hash("01799990001"), role="employer", display_name="Other HR",
                      password_hash=hash_password("synthetic-pass-1"), org_id=o.id))
        s.commit()
        return {"id": str(o.id), "h": auth("01799990001")}


def test_employers_are_isolated_from_each_other(client, fresh_seed):
    other = _other_employer(client)
    shapla = shapla_id()
    member = employees(client)["rows"][0]["id"]
    assert client.get(f"/employers/{shapla}/employees", headers=other["h"]).status_code == 404
    assert client.patch(f"/employers/{other['id']}/employees/{member}", headers=other["h"], json={"department": "X"}).status_code == 404
    assert client.delete(f"/employers/{other['id']}/employees/{member}", headers=other["h"]).status_code == 404
    assert client.get(f"/employers/{other['id']}/employees", headers=other["h"]).json()["total"] == 0
    # other panels never reach the employer routes
    assert client.get(f"/employers/{shapla}/employees", headers=auth(PHONES["clinic"])).status_code == 403
    assert client.get(f"/employers/{shapla}/employees", headers=auth(PHONES["rina"])).status_code == 403


def test_an_unapproved_employer_sees_nothing(client, fresh_seed):
    other = _other_employer(client, status="pending")
    assert client.get(f"/employers/{other['id']}/employees", headers=other["h"]).status_code == 403
    assert client.post(f"/employers/{other['id']}/employees", headers=other["h"],
                       json={"name": "Someone", "phone": "01799990002"}).status_code == 403


# ---------- agency ----------

def agency():
    return auth(PHONES["agency"])


def test_agency_creates_a_group_and_manages_clients(client, fresh_seed):
    future = (date.today() + timedelta(days=120)).isoformat()
    g = client.post(f"/agencies/{AG}/groups", headers=agency(), json={"label": "Umrah · June", "departs": future, "size": 30})
    assert g.status_code == 201, g.text
    gid = g.json()["id"]
    assert client.post(f"/agencies/{AG}/groups", headers=agency(), json={"label": "umrah · june", "departs": future, "size": 3}).status_code == 409
    assert client.post(f"/agencies/{AG}/groups", headers=agency(),
                       json={"label": "Too late", "departs": "2020-01-01", "size": 3}).status_code == 422

    r = client.post(f"/agencies/{AG}/clients", headers=agency(),
                    json={"name": "Karim Akter", "phone": PHONES["karim"], "group_id": gid, "booking_ref": "BS-27-900"})
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    assert r.json()["sharing"] == "waiting" and r.json()["group_label"] == "Umrah · June"
    assert client.post(f"/agencies/{AG}/clients", headers=agency(),
                       json={"name": "X", "phone": PHONES["karim"], "group_id": "no-such"}).status_code in (404, 422)

    req = next(x for x in requests_for(client, PHONES["karim"]) if x["org_type"] == "agency")
    assert req["group_label"] == "Umrah · June"
    assert client.post(f"/me/share-requests/{req['id']}/accept", json={"tika_id": KARIM}, headers=auth(PHONES["karim"])).status_code == 200
    detail = client.get(f"/agencies/{AG}/groups/{gid}", headers=agency()).json()
    assert [row["tika_id"] for row in detail["rows"]] == [KARIM]   # readiness view, consenting clients only

    listed = client.get(f"/agencies/{AG}/clients?group_id={gid}", headers=agency()).json()
    assert listed["total"] == 1 and listed["rows"][0]["tika_id"] == KARIM

    assert client.delete(f"/agencies/{AG}/clients/{cid}", headers=agency()).status_code == 204
    with db() as s:
        pid = s.scalar(select(Person.id).where(Person.tika_id == KARIM))
        assert s.get(TravelMember, (gid, pid)) is None
        assert s.scalar(select(Consent.id).where(Consent.person_id == pid, Consent.scope == "agency_status",
                                                 Consent.withdrawn_at.is_(None))) is None
    assert client.get(f"/agencies/{AG}/groups/{gid}", headers=agency()).json()["rows"] == []


def test_agency_client_list_and_moving_groups(client, fresh_seed):
    body = client.get(f"/agencies/{AG}/clients", headers=agency()).json()
    assert body["total"] == 13 and body["waiting"] == 3
    hidden = next(r for r in body["rows"] if r["name"] == "Selina Parvin")
    assert hidden["sharing"] == "waiting" and hidden["tika_id"] is None   # in the group, but never shared
    golam = next(r for r in body["rows"] if r["name"] == "Golam Mostafa")
    moved = client.patch(f"/agencies/{AG}/clients/{golam['id']}", headers=agency(), json={"group_id": "umrah-feb"})
    assert moved.status_code == 200 and moved.json()["group_id"] == "umrah-feb"
    umrah = client.get(f"/agencies/{AG}/groups/umrah-feb", headers=agency()).json()
    assert any(r["tika_id"] == golam["tika_id"] for r in umrah["rows"])
    # an employer or another clinic cannot touch the agency's clients
    assert client.get(f"/agencies/{AG}/clients", headers=employer()).status_code == 403
    assert client.delete(f"/agencies/{AG}/clients/{golam['id']}", headers=auth(PHONES["clinic"])).status_code == 403


# ---------- clinic patients ----------

def walk_in(**over) -> dict:
    body = {"name_en": "Hena Rahman", "name_bn": "হেনা রহমান", "dob": "1996-03-14", "sex": "F", "id_type": "nid",
            "id_number": "19962694512345678", "phone": "01799991111", "area": "Mugda Ward 6", "consent_clinic_share": True}
    return {**body, **over}


def mgh():
    return auth(PHONES["clinic2"])


def test_clinic_registers_a_walk_in_patient_after_the_duplicate_check(client, fresh_seed):
    r = client.post("/clinics/mugda-gen/patients", headers=mgh(), json=walk_in())
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "created" and out["patient"]["name"]["en"] == "Hena Rahman"
    tid = out["patient"]["tika_id"]
    with db() as s:
        p = s.scalar(select(Person).where(Person.tika_id == tid))
        assert p.clinic_id == "mugda-gen" and p.nid_hash and p.nid_hash != "19962694512345678"
        assert s.scalar(select(Consent.id).where(Consent.person_id == p.id, Consent.scope == "clinic_share",
                                                 Consent.granted_to == "clinic:mugda-gen")) is not None
        assert s.scalar(select(Reminder.id).where(Reminder.kind == "registered", Reminder.person_id == p.id)) is not None
    listed = client.get("/clinics/mugda-gen/patients?q=hena", headers=mgh()).json()
    assert [x["tika_id"] for x in listed["rows"]] == [tid]
    assert client.get(f"/persons/{tid}", headers=mgh()).status_code == 200   # the clinic may open its patient

    # the same NID again: never a second record, and nothing identifying comes back
    again = client.post("/clinics/mugda-gen/patients", headers=mgh(), json=walk_in(name_en="Someone Else", confirm_new=True))
    assert again.json()["status"] == "possible_duplicate"
    cand = again.json()["candidates"][0]
    assert cand["reason"] == "id" and cand["tika_id"] is None and cand["name"]["en"] == ""
    # a name + birth-date match: asked first, created only on "create new"
    near = walk_in(id_type="none", id_number=None, phone="01799991112")
    first = client.post("/clinics/mugda-gen/patients", headers=mgh(), json=near).json()
    assert first["status"] == "possible_duplicate" and first["candidates"][0]["reason"] == "name_dob"
    assert first["candidates"][0]["tika_id"] is None
    made = client.post("/clinics/mugda-gen/patients", headers=mgh(), json={**near, "confirm_new": True}).json()
    assert made["status"] == "created" and made["patient"]["tika_id"] != tid


def test_patient_registration_is_validated(client, fresh_seed):
    assert client.post("/clinics/mugda-gen/patients", headers=mgh(), json=walk_in(consent_clinic_share=False)).status_code == 422
    child = walk_in(dob=(date.today() - timedelta(days=200)).isoformat(), id_type="none", id_number=None, name_en="Baby Rahman")
    assert client.post("/clinics/mugda-gen/patients", headers=mgh(), json=child).status_code == 422   # guardian needed
    assert client.post("/clinics/mugda-gen/patients", headers=mgh(), json=walk_in(id_number="123")).status_code == 422
    assert client.post("/clinics/mugda-gen/patients", headers=mgh(), json=walk_in(phone="999")).status_code == 422
    # only the clinic's own id
    assert client.post("/clinics/mugda-w7/patients", headers=mgh(), json=walk_in()).status_code == 404
    assert client.post("/clinics/mugda-gen/patients", headers=auth(PHONES["clinic3"]), json=walk_in()).status_code == 403


def test_clinic_edits_and_removes_its_own_patients_only(client, fresh_seed):
    w7 = auth(PHONES["clinic"])
    # Rina owns her record: the clinic may not change her mobile, but may update the area
    assert client.patch(f"/clinics/mugda-w7/patients/{RINA}", headers=w7, json={"phone": "01799990009"}).status_code == 409
    ok = client.patch(f"/clinics/mugda-w7/patients/{RINA}", headers=w7, json={"area": "Mugda Ward 7, Block C"})
    assert ok.status_code == 200 and ok.json()["has_account"] is True
    # another clinic's patient is a 404
    assert client.patch(f"/clinics/mugda-gen/patients/{RINA}", headers=mgh(), json={"area": "X"}).status_code == 404
    assert client.delete(f"/clinics/mugda-gen/patients/{RINA}", headers=mgh()).status_code == 404

    tid = client.get("/clinics/mugda-gen/patients", headers=mgh()).json()["rows"][0]["tika_id"]
    assert client.patch(f"/clinics/mugda-gen/patients/{tid}", headers=mgh(), json={"phone": "01799990010"}).status_code == 200
    assert client.delete(f"/clinics/mugda-gen/patients/{tid}", headers=mgh()).status_code == 204
    assert all(r["tika_id"] != tid for r in client.get("/clinics/mugda-gen/patients", headers=mgh()).json()["rows"])
    assert client.get(f"/persons/{tid}", headers=mgh()).status_code == 404   # access ended with the clinic link


def test_clinic_asks_an_existing_record_holder_to_share(client, fresh_seed):
    r = client.post("/clinics/mugda-gen/patient-requests", headers=mgh(), json={"name": "Morsheda Begum", "phone": PHONES["morsheda"]})
    assert r.status_code == 201 and r.json()["sharing"] == "waiting"
    assert client.get(f"/persons/{MORSHEDA_TIKA}", headers=mgh()).status_code == 404   # nothing before she accepts
    req = next(x for x in requests_for(client, PHONES["morsheda"]) if x["org_type"] == "clinic")
    assert client.post(f"/me/share-requests/{req['id']}/accept", json={"tika_id": MORSHEDA_TIKA},
                       headers=auth(PHONES["morsheda"])).status_code == 200
    rows = client.get("/clinics/mugda-gen/patients", headers=mgh()).json()["rows"]
    assert any(x["tika_id"] == MORSHEDA_TIKA for x in rows)
    assert client.get(f"/persons/{MORSHEDA_TIKA}", headers=mgh()).status_code == 200
    # a waiting request can be cancelled; an accepted one cannot (the person is a patient now)
    other = client.post("/clinics/mugda-gen/patient-requests", headers=mgh(), json={"name": "Somebody", "phone": "01799990100"}).json()
    assert client.delete(f"/clinics/mugda-gen/patient-requests/{other['id']}", headers=mgh()).status_code == 204
    assert client.delete(f"/clinics/mugda-gen/patient-requests/{req['id']}", headers=mgh()).status_code == 409
    # When she withdraws, the clinic sees a "stopped" request, can clear it and ask again.
    consents = client.get(f"/persons/{MORSHEDA_TIKA}/consents", headers=auth(PHONES["morsheda"])).json()
    c = next(c for c in consents if c["scope"] == "clinic_share" and not c["withdrawn_at"])
    assert client.delete(f"/consents/{c['id']}", headers=auth(PHONES["morsheda"])).status_code == 204
    out = client.get("/clinics/mugda-gen/patients", headers=mgh()).json()
    assert not any(x["tika_id"] == MORSHEDA_TIKA for x in out["rows"])
    stopped = next(x for x in out["requests"] if x["id"] == req["id"])
    assert stopped["sharing"] == "stopped"
    assert client.delete(f"/clinics/mugda-gen/patient-requests/{req['id']}", headers=mgh()).status_code == 204
    again = client.post("/clinics/mugda-gen/patient-requests", headers=mgh(), json={"name": "Morsheda Begum", "phone": PHONES["morsheda"]})
    assert again.status_code == 201 and again.json()["sharing"] == "waiting"


def test_a_parent_takes_over_a_child_record_the_clinic_registered(client, fresh_seed):
    """FR-ORG-09: BRN + date of birth match and the record's mobile is the parent's verified phone: a link, no merge."""
    dob = (date.today() - timedelta(days=400)).isoformat()
    brn = "20252694511099999"
    made = client.post("/clinics/mugda-gen/patients", headers=mgh(), json=walk_in(
        name_en="Tuba Islam", name_bn="তুবা ইসলাম", dob=dob, id_type="brn", id_number=brn, phone="01799992222",
        guardian_name="Jui Islam")).json()
    tid = made["patient"]["tika_id"]
    parent = {"name_en": "Jui Islam", "name_bn": "জুই ইসলাম", "dob": "1995-02-02", "sex": "F", "id_type": "nid",
              "id_number": "19952694512300001", "relation": "self", "phone": "01799992222", "consent_family_share": True}
    child = {"name_en": "Tuba Islam", "name_bn": "তুবা ইসলাম", "dob": dob, "sex": "F", "id_type": "brn", "id_number": brn,
             "relation": "child", "consent_family_share": True}
    unverified = new_account(client, "01799992222", verify=False)
    assert client.post("/persons", json=parent, headers=unverified).json()["status"] == "created"
    blocked = client.post("/persons", json=child, headers=unverified).json()
    assert blocked["status"] == "possible_duplicate"   # a password alone does not prove the phone
    assert client.post("/auth/otp", headers=unverified).status_code == 200
    assert client.post("/auth/verify", json={"code": "123456"}, headers=unverified).status_code == 200
    out = client.post("/persons", json=child, headers=unverified).json()
    assert out["status"] == "claimed" and out["person"]["tika_id"] == tid
    with db() as s:
        assert s.scalar(select(func.count(Person.id)).where(Person.name_en == "Tuba Islam")) == 1   # never merged or copied
    fam = client.get("/me/family", headers=unverified).json()
    assert any(m["tika_id"] == tid for m in fam["members"])
    # The parent manages it now, so the clinic can no longer change the record's mobile.
    edit = client.patch(f"/clinics/mugda-gen/patients/{tid}", headers=mgh(), json={"phone": "01799993333"})
    assert edit.status_code == 409


def test_sharing_requests_only_reach_their_own_number(client, fresh_seed):
    assert {r["org_type"] for r in requests_for(client, PHONES["morsheda"])} == {"employer", "agency"}
    assert requests_for(client, PHONES["rina"]) == []
    assert client.get("/me/share-requests", headers=employer()).status_code == 403
    with db() as s:
        mid = s.scalar(select(OrgMember.id).where(OrgMember.phone_hash == phone_lookup_hash(PHONES["morsheda"])).limit(1))
    assert client.post(f"/me/share-requests/{mid}/decline", headers=auth(PHONES["rina"])).status_code == 404
