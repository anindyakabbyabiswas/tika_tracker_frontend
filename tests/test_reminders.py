"""UC-3: reminders, escalation, rabies mode, SMS log, demo clock (FR-REM-01/03/04, FR-RAB-01/02)."""
from datetime import datetime, time, timedelta

import pytest
from sqlalchemy import select

from app import clock
from app.models import Course, Person, Reminder
from app.services.reminders import run_cycle
from seed.seed import PHONES
from tests.conftest import auth

RINA, KARIM, ABDUL, RAFI, NUSRAT = "TT-2048-0312", "TT-1082-4951", "TT-7701-6204", "TT-2017-0834", "TT-2012-7716"


def db():
    from app.db import SessionLocal
    return SessionLocal()


def person(s, tika_id) -> Person:
    return s.scalar(select(Person).where(Person.tika_id == tika_id))


def sms(s, kind, about=RAFI):
    p = person(s, about)
    return s.scalars(select(Reminder).where(Reminder.kind == kind, Reminder.person_id == p.id, Reminder.vaccine_code == "RABIES")).all()


def minutes_until_missed(s, hours_after=0) -> int:
    """Rafi's dose 3 is due tomorrow; it becomes overdue at the start of the day after."""
    target = datetime.combine(clock.today(s) + timedelta(days=2), time(0, 5), tzinfo=clock.DHAKA) + timedelta(hours=hours_after)
    return int((target - clock.now(s)).total_seconds() // 60) + 1


def test_day_before_reminder_goes_to_the_parent_only(fresh_seed):
    with db() as s:
        assert run_cycle(s) > 0
        s.commit()
        pre1 = sms(s, "pre1")
        assert [r.recipient_id for r in pre1] == [person(s, RINA).id]
        assert "Rafi" in pre1[0].body_en and "tomorrow" in pre1[0].body_en and "আগামীকাল" in pre1[0].body_bn
        assert pre1[0].status == "sent" and pre1[0].provider_ref == "log"
        assert run_cycle(s) == 0   # idempotent


def test_missed_pep_dose_reminds_then_escalates_after_12_hours(fresh_seed):
    with db() as s:
        clock.advance(s, minutes_until_missed(s))
        run_cycle(s)
        s.commit()
        assert [r.recipient_id for r in sms(s, "missed")] == [person(s, RINA).id]
        assert sms(s, "escalation") == []                # not yet: PEP escalates after 12 hours
    with db() as s:
        clock.advance(s, 12 * 60)
        run_cycle(s)
        s.commit()
        esc = sms(s, "escalation")
        assert [r.recipient_id for r in esc] == [person(s, KARIM).id]
        assert "Rafi" in esc[0].body_en and "help Rina" in esc[0].body_en


def test_demo_clock_api_and_sms_log(client, fresh_seed):
    with db() as s:
        minutes = minutes_until_missed(s, hours_after=12)
    r = client.post("/demo/advance-clock", json={"minutes": minutes}, headers=auth(PHONES["rina"]))
    assert r.status_code == 200 and r.json()["sent"] >= 2
    karim_log = client.get("/reminders/log", headers=auth(PHONES["karim"])).json()
    assert any(m["kind"] == "escalation" and m["to_name"]["en"] == "Karim Akter" for m in karim_log)
    rina_log = client.get("/reminders/log", headers=auth(PHONES["rina"])).json()
    assert {"missed", "escalation"} <= {m["kind"] for m in rina_log}   # a day-before reminder whose day was skipped is not sent late
    assert client.post("/demo/reset-clock", headers=auth(PHONES["rina"])).json()["offset_minutes"] == 0
    after = {m["kind"] for m in client.get("/reminders/log", headers=auth(PHONES["rina"])).json()}
    assert not {"missed", "escalation"} & after                       # rehearsal messages removed with the reset
    client.post("/demo/advance-clock", json={"minutes": minutes}, headers=auth(PHONES["rina"]))
    again = client.get("/reminders/log", headers=auth(PHONES["karim"])).json()
    assert any(m["kind"] == "escalation" for m in again)              # so the stage run sends them again


def test_sms_log_is_for_family_accounts_only(client, fresh_seed):
    with db() as s:
        run_cycle(s)
        s.commit()
    assert client.get("/reminders/log", headers=auth(PHONES["clinic"])).status_code == 403
    assert client.get("/reminders/log", headers=auth(PHONES["agency"])).status_code == 403


def test_demo_endpoints_hidden_outside_demo_mode(client, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    assert client.post("/demo/advance-clock", json={"minutes": 5}, headers=auth(PHONES["rina"])).status_code == 404


# ---------- rabies mode ----------

def test_facilities_nearest_first_rabies_only(client):
    rows = client.get("/facilities?service=rabies", headers=auth(PHONES["rina"])).json()
    assert rows and all("rabies" in f["services"] for f in rows)
    assert [f["distance_km"] for f in rows] == sorted(f["distance_km"] for f in rows)


def test_running_course_is_returned_not_duplicated(client, fresh_seed):
    r = client.post("/rabies/start", json={"tika_id": RAFI}, headers=auth(PHONES["rina"]))
    body = r.json()
    assert r.status_code == 200 and body["created"] is False and len(body["doses"]) == 4
    assert [d["status"] for d in body["doses"]][:3] == ["given", "given", "due_soon"]


def test_start_pep_course(client, fresh_seed):
    r = client.post("/rabies/start", json={"tika_id": NUSRAT, "facility_id": "mugda-mch"}, headers=auth(PHONES["rina"]))
    body = r.json()
    assert r.status_code == 200 and body["created"] and body["facility"]["name"].startswith("Mugda Medical")
    assert [d["label"] for d in body["doses"]][0].startswith("Dose 1") and body["doses"][0]["status"] == "due"
    with db() as s:
        assert s.scalar(select(Course).where(Course.person_id == person(s, NUSRAT).id, Course.type == "rabies_pep")) is not None
        run_cycle(s)
        s.commit()
        due = s.scalars(select(Reminder).where(Reminder.kind == "due", Reminder.person_id == person(s, NUSRAT).id)).all()
        assert due and "TODAY" in due[0].body_en       # stronger PEP reminders: also on the due day


@pytest.mark.parametrize("payload,code", [({"tika_id": NUSRAT, "bite_date": "2099-01-01"}, 422),
                                          ({"tika_id": NUSRAT, "facility_id": "mugda-w7"}, 422),
                                          ({"tika_id": "TT-9999-0001"}, 404)])
def test_start_pep_rejects(client, payload, code):
    assert client.post("/rabies/start", json=payload, headers=auth(PHONES["rina"])).status_code == code


def test_start_pep_needs_manage_access(client, fresh_seed):
    assert client.post("/rabies/start", json={"tika_id": RINA}, headers=auth(PHONES["karim"])).status_code in (403, 404)


def test_no_before_dose_sms_at_night(fresh_seed, monkeypatch):
    from app.config import get_settings
    with db() as s:
        hour = clock.now(s).astimezone(clock.DHAKA).hour
        monkeypatch.setattr(get_settings(), "reminder_hours", f"{(hour + 1) % 24}-{(hour + 1) % 24 + 1}" if hour < 22 else "0-1")
        run_cycle(s)
        s.commit()
        assert sms(s, "pre1") == []


def test_cycle_is_skipped_while_another_holds_the_lock(fresh_seed):
    from sqlalchemy import text
    from app.services.reminders import LOCK_ID
    with db() as other, db() as s:
        other.execute(text("select pg_advisory_lock(:k)"), {"k": LOCK_ID})
        assert run_cycle(s) == 0
        other.execute(text("select pg_advisory_unlock(:k)"), {"k": LOCK_ID})
        assert run_cycle(s) > 0
