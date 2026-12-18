"""Pilgrimage agency portal (FR-REC-02): approved agency only, consenting pilgrims only, Hajj rule from the rules file."""
from datetime import datetime, timezone

from sqlalchemy import func, select, update

from app.models import AuditLog, Consent, Organization, Person, Reminder
from seed.seed import PHONES
from tests.conftest import auth

AG = "baitul-safar"
GOLAM, FATEMA, SELINA, RAHIMA = "TT-6803-2291", "TT-8202-4410", "TT-7406-5521", "TT-6512-1180"


def db():
    from app.db import SessionLocal
    return SessionLocal()


def agency():
    return auth(PHONES["agency"])


def detail(client, group="hajj-a"):
    r = client.get(f"/agencies/{AG}/groups/{group}", headers=agency())
    assert r.status_code == 200, r.text
    return r.json()


def test_groups_show_counts_only(client, fresh_seed):
    r = client.get(f"/agencies/{AG}/groups", headers=agency())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["agency"]["id"] == AG
    hajj = next(g for g in body["groups"] if g["id"] == "hajj-a")
    assert (hajj["on_record"], hajj["shared"]) == (8, 7)
    assert hajj["deadline"] == "2027-04-30"   # 10 days before arrival, from the rules file
    assert body["rule"]["conjugate_years"] == 5 and body["rule"]["polysaccharide_years"] == 3


def test_status_follows_the_rule_and_hides_who_did_not_share(client, fresh_seed):
    body = detail(client)
    rows = {r["tika_id"]: r for r in body["rows"]}
    assert SELINA not in rows and body["not_shared"] == 1
    assert rows[GOLAM]["status"] == "ready" and rows[GOLAM]["flu_recent"] is True
    assert rows[FATEMA]["status"] == "ready"
    assert rows[RAHIMA]["status"] == "expired"           # polysaccharide lasts 3 years
    assert rows[RAHIMA]["acwy_product"] == "polysaccharide"
    assert (body["ready"], body["not_ready"]) == (3, 4)   # Golam, Fatema, Abdul (dose 4 weeks ago)
    assert body["rows"][-1]["status"] == "ready"           # not ready first
    assert "phone" not in str(body).lower()
    with db() as s:
        n = s.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "agency.status_read"))
    assert n >= 7


def test_withdrawn_consent_removes_the_pilgrim(client, fresh_seed):
    with db() as s:
        pid = s.scalar(select(Person.id).where(Person.tika_id == GOLAM))
        s.execute(update(Consent).where(Consent.person_id == pid, Consent.scope == "agency_status")
                  .values(withdrawn_at=datetime.now(timezone.utc)))
        s.commit()
    body = detail(client)
    assert GOLAM not in {r["tika_id"] for r in body["rows"]} and body["not_shared"] == 2


def test_only_its_own_agency_and_groups(client, fresh_seed):
    assert client.get("/agencies/other-agency/groups", headers=agency()).status_code == 404
    assert client.get(f"/agencies/{AG}/groups/no-such-group", headers=agency()).status_code == 404
    assert client.get(f"/agencies/{AG}/groups", headers=auth(PHONES["clinic"])).status_code == 403
    assert client.get(f"/agencies/{AG}/groups", headers=auth(PHONES["rina"])).status_code == 403


def test_suspended_agency_sees_nothing(client, fresh_seed):
    with db() as s:
        s.execute(update(Organization).where(Organization.agency_id == AG).values(status="suspended"))
        s.commit()
    assert client.get(f"/agencies/{AG}/groups", headers=agency()).status_code == 403
    assert client.get(f"/agencies/{AG}/groups/hajj-a", headers=agency()).status_code == 403


def test_remind_only_not_ready_consenting_members_once_a_day(client, fresh_seed):
    ids = [RAHIMA, GOLAM, SELINA, "TT-7406-1123"]   # expired, ready, not shared, other group
    r = client.post(f"/agencies/{AG}/groups/hajj-a/remind", json={"tika_ids": ids}, headers=agency())
    assert r.status_code == 200, r.text
    out = r.json()
    assert (out["people"], out["skipped"]) == (1, 3) and out["sms"] >= 1
    with db() as s:
        msgs = s.scalars(select(Reminder).where(Reminder.kind == "travel_nudge")).all()
    assert len(msgs) == out["sms"] and "30 Apr 2027" in msgs[0].body_en
    again = client.post(f"/agencies/{AG}/groups/hajj-a/remind", json={"tika_ids": ids}, headers=agency()).json()
    assert again["sms"] == 0
