"""UC-5 clinic dashboard: overdue list, QR confirm, bulk reminders, hand-off queue (FR-CLN-01..03, FR-NEW-03)."""
from datetime import datetime, time, timedelta

from sqlalchemy import select, update

from app import clock
from app.models import Account, AssistantLog, Consent, Handoff, Organization, Person, Reminder
from seed.seed import PHONES
from tests.conftest import auth

RINA, RAFI, KARIM = "TT-2048-0312", "TT-2017-0834", "TT-1082-4951"
W7 = "mugda-w7"


def db():
    from app.db import SessionLocal
    return SessionLocal()


def person(s, tika_id) -> Person:
    return s.scalar(select(Person).where(Person.tika_id == tika_id))


def clinic():
    return auth(PHONES["clinic"])


def overdue(client):
    r = client.get(f"/clinics/{W7}/overdue", headers=clinic())
    assert r.status_code == 200, r.text
    return r.json()


def make_rafi_overdue():
    """Rafi's PEP dose 3 is due tomorrow; jump to the day after, as the UC-3 demo does."""
    with db() as s:
        target = datetime.combine(clock.today(s) + timedelta(days=2), time(9, 0), tzinfo=clock.DHAKA)
        clock.advance(s, int((target - clock.now(s)).total_seconds() // 60) + 1)
        s.commit()


def test_overdue_list_is_sorted_and_counts_add_up(client, fresh_seed):
    body = overdue(client)
    rows = body["rows"]
    assert body["clinic"]["id"] == W7 and rows
    assert [r["days_overdue"] for r in rows] == sorted((r["days_overdue"] for r in rows), reverse=True)
    assert body["overdue_children"] + body["overdue_adults"] == len(rows)
    assert all(r["phone_masked"] is None or "XX-XXX" in r["phone_masked"] for r in rows)
    assert RAFI not in {r["tika_id"] for r in rows}


def test_only_own_clinic_and_only_clinic_staff(client, fresh_seed):
    assert client.get("/clinics/mugda-gen/overdue", headers=clinic()).status_code == 404
    assert client.get(f"/clinics/{W7}/overdue", headers=auth(PHONES["rina"])).status_code == 403
    assert client.get(f"/clinics/{W7}/overdue", headers=auth(PHONES["agency"])).status_code == 403


def test_not_approved_clinic_is_refused(client, fresh_seed):
    with db() as s:
        s.execute(update(Organization).where(Organization.clinic_id == W7).values(status="suspended"))
        s.commit()
    assert client.get(f"/clinics/{W7}/overdue", headers=clinic()).status_code == 403
    assert client.post("/reminders/send", json={"tika_ids": [RAFI]}, headers=clinic()).status_code == 403


def test_withdrawn_consent_hides_the_person(client, fresh_seed):
    make_rafi_overdue()
    assert RAFI in {r["tika_id"] for r in overdue(client)["rows"]}
    with db() as s:
        s.query(Consent).filter(Consent.person_id == person(s, RAFI).id, Consent.scope == "clinic_share").delete()
        s.commit()
    assert RAFI not in {r["tika_id"] for r in overdue(client)["rows"]}


def test_qr_confirm_removes_rafi_and_texts_his_mother(client, fresh_seed):
    make_rafi_overdue()
    before = overdue(client)
    row = next(r for r in before["rows"] if r["tika_id"] == RAFI)
    assert row["vaccine_code"] == "RABIES" and row["dose_no"] == 3 and row["linked_family"]
    # The QR holds only the Tika ID: the clinic opens the record, then confirms the dose.
    assert client.get(f"/persons/{RAFI}", headers=clinic()).status_code == 200
    r = client.post("/doses", headers=clinic(), json={"tika_id": RAFI, "source": "clinic", "doses": [
        {"vaccine_code": "RABIES", "dose_no": 3, "date": before["clinic"]["today"]}]})
    assert r.status_code == 200, r.text
    after = overdue(client)
    assert len(after["rows"]) == len(before["rows"]) - 1
    assert after["confirmed_today"] == before["confirmed_today"] + 1
    with db() as s:
        sent = s.scalars(select(Reminder).where(Reminder.kind == "confirmed", Reminder.person_id == person(s, RAFI).id)).all()
        assert [m.recipient_id for m in sent] == [person(s, RINA).id]
        assert "Mugda" in sent[0].body_en


def test_send_reminders_once_per_day(client, fresh_seed):
    ids = [r["tika_id"] for r in overdue(client)["rows"]]
    r = client.post("/reminders/send", json={"tika_ids": ids}, headers=clinic())
    assert r.status_code == 200, r.text
    first = r.json()
    assert first["people"] == len(ids) and first["sms"] + first["no_contact"] >= 1
    again = client.post("/reminders/send", json={"tika_ids": ids}, headers=clinic()).json()
    assert again["sms"] == 0
    with db() as s:
        assert s.scalar(select(Reminder).where(Reminder.kind == "clinic_nudge")) is not None


def test_send_reminders_refuses_records_outside_the_list(client, fresh_seed):
    with db() as s:
        s.query(Consent).filter(Consent.person_id == person(s, RAFI).id, Consent.scope == "clinic_share").delete()
        s.commit()
    r = client.post("/reminders/send", json={"tika_ids": [RAFI]}, headers=clinic())
    assert r.status_code == 200 and r.json() == {"people": 0, "sms": 0, "no_contact": 0, "skipped": 1}
    with db() as s:
        assert s.scalar(select(Reminder).where(Reminder.kind == "clinic_nudge")) is None
    assert client.post("/reminders/send", json={"tika_ids": [RAFI]}, headers=auth(PHONES["rina"])).status_code == 403


def test_handoff_answer_texts_the_family_once(client, fresh_seed):
    with db() as s:
        h = Handoff(person_id=person(s, RAFI).id, clinic_id=W7, question="Can Rafi go to school after the injection?")
        s.add(h)
        s.commit()
        hid = str(h.id)
    rows = client.get(f"/clinics/{W7}/handoffs", headers=clinic()).json()
    mine = next(x for x in rows if x["id"] == hid)
    assert mine["status"] == "open" and mine["tika_id"] == RAFI
    assert client.get("/clinics/mugda-gen/handoffs", headers=clinic()).status_code == 404
    r = client.post(f"/handoffs/{hid}/answer", json={"answer": "Yes, he can. Come back on the next dose day."}, headers=clinic())
    assert r.status_code == 200 and r.json()["status"] == "answered" and r.json()["sms"] >= 1
    again = client.post(f"/handoffs/{hid}/answer", json={"answer": "Second answer"}, headers=clinic())
    assert again.status_code == 409
    with db() as s:
        assert s.scalar(select(Reminder).where(Reminder.kind == "handoff_answer")).recipient_id == person(s, RINA).id


def test_reset_clock_undoes_a_fast_forward_confirmation(client, fresh_seed):
    """So the UC-3 -> UC-5 rehearsal can run again on the shared cloud database."""
    make_rafi_overdue()
    today = overdue(client)["clinic"]["today"]
    client.post("/doses", headers=clinic(), json={"tika_id": RAFI, "source": "clinic", "doses": [
        {"vaccine_code": "RABIES", "dose_no": 3, "date": today}]})
    assert RAFI not in {r["tika_id"] for r in overdue(client)["rows"]}
    assert client.post("/demo/reset-clock", headers=auth(PHONES["rina"])).status_code == 200
    make_rafi_overdue()
    assert RAFI in {r["tika_id"] for r in overdue(client)["rows"]}


def test_handoff_answer_goes_only_to_the_asker(client, fresh_seed):
    """Karim asked about Rafi: Rina (Rafi's first contact) must not receive Karim's answer."""
    with db() as s:
        karim = person(s, KARIM)
        acc = s.scalar(select(Account).where(Account.person_id == karim.id))
        q = AssistantLog(question="Is dose 4 needed?", language="en", answer="no_info", route="no_info", account_id=acc.id,
                         subject_id=person(s, RAFI).id)
        s.add(q)
        s.flush()
        h = Handoff(person_id=person(s, RAFI).id, clinic_id=W7, question=q.question, question_id=q.id)
        s.add(h)
        s.commit()
        hid, karim_id = str(h.id), karim.id
    r = client.post(f"/handoffs/{hid}/answer", json={"answer": "Yes, come on day 28."}, headers=clinic())
    assert r.status_code == 200 and r.json()["sms"] == 1
    with db() as s:
        assert [m.recipient_id for m in s.scalars(select(Reminder).where(Reminder.kind == "handoff_answer"))] == [karim_id]


def test_handoff_without_any_phone_stays_open(client, fresh_seed):
    with db() as s:
        h = Handoff(person_id=None, clinic_id=W7, question="Where is the clinic?")
        s.add(h)
        s.commit()
        hid = str(h.id)
    assert client.post(f"/handoffs/{hid}/answer", json={"answer": "Near the market."}, headers=clinic()).status_code == 409
    with db() as s:
        assert s.get(Handoff, hid).status == "open"
