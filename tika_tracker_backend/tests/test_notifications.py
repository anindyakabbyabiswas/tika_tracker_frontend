"""In-app notifications wired to reminders (FR-NTF-01..04)."""
from datetime import datetime, time, timedelta

from sqlalchemy import select

from app import clock
from app.models import Account, Notification, Person, Plan, Subscription
from app.services import reminders
from app.services.reminders import run_cycle
from seed.seed import PHONES
from tests.conftest import auth


def db():
    from app.db import SessionLocal
    return SessionLocal()


def minutes_until_missed(s, hours_after=0) -> int:
    target = datetime.combine(clock.today(s) + timedelta(days=2), time(0, 5), tzinfo=clock.DHAKA) + timedelta(hours=hours_after)
    return int((target - clock.now(s)).total_seconds() // 60) + 1


def test_reminder_cycle_creates_deduplicated_notifications(client, fresh_seed):
    with db() as s:
        assert run_cycle(s) > 0
        s.commit()
    rina_h = auth(PHONES["rina"])
    first = client.get("/notifications", headers=rina_h).json()
    assert first["unread"] > 0
    assert any(n["kind"] == "dose_upcoming" and "Rafi" in n["body"]["en"] and "রাফি" in n["body"]["bn"]
               for n in first["items"])
    # Repeating the cycle writes no duplicate notifications.
    with db() as s:
        assert run_cycle(s) == 0
        s.commit()
    second = client.get("/notifications", headers=rina_h).json()
    assert second["unread"] == first["unread"]
    assert len(second["items"]) == len(first["items"])


def test_sms_failure_never_stops_in_app_notification(client, fresh_seed, monkeypatch):
    def boom(db_sess, reminder):
        raise RuntimeError("SMS gateway unreachable")

    monkeypatch.setattr(reminders, "deliver", boom)
    with db() as s:
        run_cycle(s)
        s.commit()
    out = client.get("/notifications", headers=auth(PHONES["rina"])).json()
    assert out["unread"] > 0
    assert any("Rafi" in n["body"]["en"] for n in out["items"])


def test_suspended_family_still_gets_safety_notifications(client, fresh_seed):
    with db() as s:
        rina_person = s.scalar(select(Person).where(Person.tika_id == "TT-2048-0312"))
        plan = s.scalar(select(Plan).where(Plan.code == "family_plus").order_by(Plan.version.desc()).limit(1))
        admin = s.scalar(select(Account).where(Account.role == "admin").limit(1))
        s.add(Subscription(owner_person_id=rina_person.id, plan_code=plan.code, plan_version=plan.version,
                           state="suspended", source="admin_grant", grant_reason="pilot", granted_by=admin.id))
        s.commit()
        run_cycle(s)
        s.commit()
    out = client.get("/notifications", headers=auth(PHONES["rina"])).json()
    assert out["unread"] > 0 and any(n["kind"] == "dose_upcoming" for n in out["items"])


def test_mark_read_isolation_and_read_all(client, fresh_seed):
    with db() as s:
        clock.advance(s, minutes_until_missed(s, hours_after=12))
        run_cycle(s)
        s.commit()
    rina_h, karim_h = auth(PHONES["rina"]), auth(PHONES["karim"])
    rina_list = client.get("/notifications", headers=rina_h).json()
    karim_list = client.get("/notifications", headers=karim_h).json()
    assert rina_list["unread"] >= 1 and karim_list["unread"] >= 1
    nid = rina_list["items"][0]["id"]
    # Karim cannot mark Rina's notification read.
    assert client.post(f"/notifications/{nid}/read", headers=karim_h).status_code == 404
    # Rina marks one read, then marks the rest all read.
    one = client.post(f"/notifications/{nid}/read", headers=rina_h)
    assert one.status_code == 200 and one.json()["read_at"] is not None
    after_one = client.get("/notifications", headers=rina_h).json()
    assert after_one["unread"] == rina_list["unread"] - 1
    done = client.post("/notifications/read-all", headers=rina_h)
    assert done.status_code == 200
    assert client.get("/notifications", headers=rina_h).json()["unread"] == 0
    # Karim's own escalation notification is unaffected.
    assert client.get("/notifications", headers=karim_h).json()["unread"] >= 1


def test_reset_clock_removes_fast_forwarded_notifications(client, fresh_seed):
    rina_h = auth(PHONES["rina"])
    with db() as s:
        minutes = minutes_until_missed(s, hours_after=12)
    client.post("/demo/advance-clock", json={"minutes": minutes}, headers=rina_h)
    before = client.get("/notifications", headers=rina_h).json()
    assert any(n["kind"] == "dose_overdue" for n in before["items"])
    client.post("/demo/reset-clock", headers=rina_h)
    after = client.get("/notifications", headers=rina_h).json()
    assert not any(n["kind"] == "dose_overdue" for n in after["items"])
    # Also ensure no orphan Notification remains for the removed reminders.
    with db() as s:
        assert s.scalars(select(Notification).where(Notification.kind == "dose_overdue")).all() == []
