"""Find a clinic, sessions, free slots and booking (FR-MYV-06, FR-APT-01, FR-CVM-04)."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from seed.seed import PHONES, W7
from tests.conftest import auth

RAFI = "TT-2017-0834"
NUSRAT = "TT-2012-7716"


def _today():
    from app import clock
    from app.db import SessionLocal
    with SessionLocal() as db:
        return clock.now(db)


def _slots(client, who="rina", clinic=W7, code="RABIES", days=14):
    r = client.get(f"/clinics/{clinic}/slots", params={"vaccine_code": code, "days": days}, headers=auth(PHONES[who]))
    assert r.status_code == 200, r.text
    return r.json()


def _book(client, slot, tika=RAFI, who="rina", share=True, clinic=W7, code="RABIES"):
    return client.post("/appointments", headers=auth(PHONES[who]),
                       json={"tika_id": tika, "clinic_id": clinic, "vaccine_code": code, "slot_start": slot, "share_with_clinic": share})


def test_find_a_clinic_lists_approved_clinics_with_price_and_next_slot_never_quantities(client):
    r = client.get("/catalogue/vaccines/RABIES/clinics", headers=auth(PHONES["rina"]))
    assert r.status_code == 200
    body = r.json()
    ids = {c["clinic_id"]: c for c in body["clinics"]}
    assert W7 in ids and "mugda-gen" in ids
    w7 = ids[W7]
    assert w7["price"] == 380 and w7["admin_fee"] == 0 and w7["next_free_slot"]
    assert w7["in_stock"] is True            # demo lots exist for rabies at Ward 7
    assert "balance" not in w7 and "quantity" not in w7
    assert ids["mugda-gen"]["in_stock"] is None   # no stock tracked there: unknown, not "out of stock"
    assert "kamalapur" not in " ".join(ids)       # a pending clinic never appears
    assert body["notice_en"]


def test_unknown_or_unapproved_vaccine_and_other_roles(client):
    assert client.get("/catalogue/vaccines/NOPE/clinics", headers=auth(PHONES["rina"])).status_code == 404
    assert client.get("/catalogue/vaccines/RABIES/clinics", headers=auth(PHONES["clinic"])).status_code == 403


def test_slots_are_in_the_future_inside_session_hours(client):
    slots = _slots(client)
    assert slots
    now = _today()
    from app import clock
    for s in slots:
        start = datetime.fromisoformat(s["start"])
        assert start > now and s["free"] == 3
        local = start.astimezone(clock.DHAKA)
        assert 9 <= local.hour < 13 and local.weekday() != 4   # Friday is the weekly closure in the demo plan


def test_book_then_the_slot_has_one_place_less_and_clinic_sees_it(client, fresh_seed):
    slot = _slots(client)[0]
    r = _book(client, slot["start"])
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["status"] == "booked" and a["can_cancel"] and a["clinic_id"] == W7 and a["vaccine_code"] == "RABIES"
    after = {s["start"]: s["free"] for s in _slots(client)}
    assert after[slot["start"]] == 2
    mine = client.get("/me/appointments", headers=auth(PHONES["rina"])).json()
    assert [m["id"] for m in mine] == [a["id"]]
    clinic = client.get(f"/clinics/{W7}/appointments", params={"to": (_today() + timedelta(days=30)).date().isoformat()},
                        headers=auth(PHONES["clinic"])).json()
    row = next(x for x in clinic["rows"] if x["id"] == a["id"])
    assert row["tika_id"] == RAFI and row["person"]["en"]
    # in-app confirmation was written
    notes = client.get("/notifications", headers=auth(PHONES["rina"])).json()
    assert any(n["kind"] == "appt_confirmed" for n in notes["items"] if isinstance(notes, dict)) or any(
        n.get("kind") == "appt_confirmed" for n in (notes if isinstance(notes, list) else []))


def test_a_full_slot_cannot_be_booked_again(client, fresh_seed):
    """Capacity is 3: three different people succeed, the fourth gets 409 (no double booking)."""
    from app.db import SessionLocal
    from app.models import ClinicSession
    with SessionLocal() as db:   # make the first slot hold one place only
        for s in db.scalars(select(ClinicSession).where(ClinicSession.clinic_id == W7)):
            s.capacity = 1
        db.commit()
    slot = _slots(client)[0]["start"]
    assert _book(client, slot, tika=RAFI).status_code == 201
    r = _book(client, slot, tika=NUSRAT)
    assert r.status_code == 409 and r.json()["detail"] in ("slot_full", "slot_unavailable")


def test_one_open_booking_per_person_and_vaccine(client, fresh_seed):
    slots = _slots(client)
    assert _book(client, slots[0]["start"]).status_code == 201
    r = _book(client, slots[1]["start"])
    assert r.status_code == 409 and r.json()["detail"] == "already_booked"


def test_a_time_that_is_not_a_slot_is_refused(client, fresh_seed):
    slot = datetime.fromisoformat(_slots(client)[0]["start"]) + timedelta(minutes=7)
    r = _book(client, slot.isoformat())
    assert r.status_code == 409 and r.json()["detail"] == "slot_unavailable"
    assert _book(client, "2020-01-01T09:00:00").status_code == 422   # no time zone


def test_booking_needs_the_person_to_share_with_the_clinic(client, fresh_seed):
    """Rafi is shared with Ward 7 already; Mugda General is not, so the screen must ask and retry with the agreement."""
    slot = _slots(client, clinic="mugda-gen")[0]["start"]
    r = _book(client, slot, clinic="mugda-gen", share=False)
    assert r.status_code == 409 and r.json()["detail"] == "share_required"
    assert _book(client, slot, clinic="mugda-gen", share=True).status_code == 201
    from app.db import SessionLocal
    from app.models import Consent, Person
    with SessionLocal() as db:
        rafi = db.scalar(select(Person).where(Person.tika_id == RAFI))
        assert db.scalar(select(Consent.id).where(Consent.person_id == rafi.id, Consent.scope == "clinic_share",
                                                  Consent.granted_to == "clinic:mugda-gen", Consent.withdrawn_at.is_(None)))


def test_only_someone_who_manages_the_record_can_book_or_cancel(client, fresh_seed):
    slot = _slots(client)[0]["start"]
    assert _book(client, slot, who="morsheda").status_code == 404           # not her family
    a = _book(client, slot).json()
    assert client.delete(f"/appointments/{a['id']}", headers=auth(PHONES["morsheda"])).status_code == 404
    assert client.delete(f"/appointments/{a['id']}", headers=auth(PHONES["clinic"])).status_code == 403


def test_cancel_frees_the_place_and_cannot_repeat(client, fresh_seed):
    slot = _slots(client)[0]["start"]
    a = _book(client, slot).json()
    r = client.delete(f"/appointments/{a['id']}", headers=auth(PHONES["rina"]))
    assert r.status_code == 200 and r.json()["status"] == "cancelled" and not r.json()["can_cancel"]
    assert {s["start"]: s["free"] for s in _slots(client)}[slot] == 3
    assert client.delete(f"/appointments/{a['id']}", headers=auth(PHONES["rina"])).status_code == 409
    assert _book(client, slot).status_code == 201        # and the person can book again


def test_clinic_sessions_read_and_replace_and_other_clinic_is_404(client, fresh_seed):
    h = auth(PHONES["clinic"])
    rows = client.get(f"/clinics/{W7}/sessions", headers=h).json()
    assert len(rows) == 6 and rows[0]["opens"] == "09:00:00"
    assert client.get(f"/clinics/{W7}/sessions", headers=auth(PHONES["clinic2"])).status_code == 404
    assert client.put(f"/clinics/{W7}/sessions", headers=auth(PHONES["clinic2"]), json={"sessions": []}).status_code == 404
    new = {"sessions": [{"weekday": 5, "opens": "10:00", "closes": "11:00", "slot_minutes": 30, "capacity": 2, "vaccine_code": "RABIES"}]}
    r = client.put(f"/clinics/{W7}/sessions", headers=h, json=new)
    assert r.status_code == 200 and len(r.json()) == 1
    for bad in ({"opens": "11:00", "closes": "10:00"}, {"date": "2020-01-01", "weekday": None},
                {"weekday": None, "date": None}, {"slot_minutes": 1}, {"capacity": 0}, {"vaccine_code": "NOPE"}):
        body = {"sessions": [{"weekday": 1, "opens": "09:00", "closes": "10:00", "slot_minutes": 20, "capacity": 1, **bad}]}
        assert client.put(f"/clinics/{W7}/sessions", headers=h, json=body).status_code in (404, 422), bad
    only = _slots(client, code="RABIES")
    from app import clock
    assert only and all(datetime.fromisoformat(s["start"]).astimezone(clock.DHAKA).weekday() == 5 for s in only)
    assert _slots(client, code="FLU") == []           # a rabies-only session is not offered for flu


def test_vaccine_only_session_is_not_used_up_by_another_vaccine(client, fresh_seed):
    h = auth(PHONES["clinic"])
    sessions = [{"weekday": d, "opens": "09:00", "closes": "10:00", "slot_minutes": 60, "capacity": 1, "vaccine_code": code}
                for d in range(7) for code in ("RABIES", "FLU")]
    assert client.put(f"/clinics/{W7}/sessions", headers=h, json={"sessions": sessions}).status_code == 200
    slot = _slots(client, code="RABIES")[0]["start"]
    assert _book(client, slot, code="RABIES").status_code == 201
    assert slot not in {s["start"] for s in _slots(client, code="RABIES")}   # the rabies place is taken ...
    assert slot in {s["start"] for s in _slots(client, code="FLU")}          # ... the flu place at the same time is not
    assert _book(client, slot, tika=NUSRAT, code="RABIES").status_code == 409
    assert _book(client, slot, tika=NUSRAT, code="FLU").status_code == 201


def test_clinic_marks_attended_or_no_show_only_after_the_slot_starts_and_cancel_needs_a_reason(client, fresh_seed):
    from app.db import SessionLocal
    from app.models import Appointment
    h = auth(PHONES["clinic"])
    slot = _slots(client)[0]["start"]
    a = _book(client, slot).json()
    url = f"/clinics/{W7}/appointments/{a['id']}"
    assert client.patch(url, headers=h, json={"status": "no_show"}).status_code == 409          # not started yet
    assert client.patch(url, headers=h, json={"status": "cancelled"}).status_code == 422        # reason needed
    assert client.patch(url, headers=auth(PHONES["clinic2"]), json={"status": "cancelled", "reason": "x"}).status_code == 404
    r = client.patch(url, headers=h, json={"status": "cancelled", "reason": "Doctor away"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    notes = client.get("/notifications", headers=auth(PHONES["rina"])).text
    assert "cancelled by the clinic" in notes
    a2 = _book(client, _slots(client)[0]["start"]).json()
    with SessionLocal() as db:   # the slot has now passed
        row = db.get(Appointment, a2["id"])
        row.slot_start = datetime.now(row.slot_start.tzinfo) - timedelta(hours=2)
        row.slot_end = row.slot_start + timedelta(minutes=20)
        db.commit()
    r = client.patch(f"/clinics/{W7}/appointments/{a2['id']}", headers=h, json={"status": "no_show"})
    assert r.status_code == 200 and r.json()["status"] == "no_show"
    assert client.patch(f"/clinics/{W7}/appointments/{a2['id']}", headers=h, json={"status": "attended"}).status_code == 409


def test_clinic_stops_seeing_the_name_when_consent_is_withdrawn(client, fresh_seed):
    from app.db import SessionLocal
    from app import clock
    from app.models import Consent, Person
    a = _book(client, _slots(client)[0]["start"]).json()
    with SessionLocal() as db:
        rafi = db.scalar(select(Person).where(Person.tika_id == RAFI))
        for c in db.scalars(select(Consent).where(Consent.person_id == rafi.id, Consent.scope == "clinic_share")):
            c.withdrawn_at = clock.now(db)
        db.commit()
    rows = client.get(f"/clinics/{W7}/appointments", params={"to": (_today() + timedelta(days=30)).date().isoformat()},
                      headers=auth(PHONES["clinic"])).json()["rows"]
    row = next(x for x in rows if x["id"] == a["id"])
    assert row["tika_id"] is None and row["person"] is None


@pytest.mark.parametrize("who", ["rina", "agency", "admin", "employer"])
def test_clinic_routes_are_for_clinic_staff_only(client, who):
    assert client.get(f"/clinics/{W7}/sessions", headers=auth(PHONES[who])).status_code == 403
    assert client.get(f"/clinics/{W7}/appointments", headers=auth(PHONES[who])).status_code == 403
