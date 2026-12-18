"""FR-NEW-02: an admin creates a campaign; everyone eligible is flagged and whoever manages them gets a Bangla alert."""
import uuid
from datetime import date, timedelta

from sqlalchemy import func, select

from app import clock
from app.models import AuditLog, Campaign, CampaignFlag, Person, Reminder
from app.services import campaigns
from seed.seed import PHONES
from tests.conftest import auth

WARD = "Mugda Ward 7"


def db():
    from app.db import SessionLocal
    return SessionLocal()


def content():
    return auth(PHONES["admin_content"])


def today():
    with db() as s:
        return clock.today(s)


def mr(**over):
    t = today()
    body = {"vaccine_code": "MR", "title_en": "MR catch-up campaign", "title_bn": "এমআর টিকা ক্যাম্পেইন", "area": WARD,
            "age_min_days": 274, "age_max_days": 15 * 365, "start_date": str(t + timedelta(days=2)),
            "end_date": str(t + timedelta(days=4))}
    return {**body, **over}


def rina_id(s):
    return s.scalar(select(Person.id).where(Person.tika_id == "TT-2048-0312"))


def test_only_campaign_roles(client, fresh_seed):
    assert client.get("/admin/campaigns", headers=auth(PHONES["admin_finance"])).status_code == 403
    assert client.get("/admin/campaigns", headers=auth(PHONES["clinic"])).status_code == 403
    assert client.get("/admin/campaigns", headers=content()).status_code == 200
    assert client.get("/admin/campaigns", headers=auth(PHONES["admin"])).status_code == 200   # super admin


def test_areas_and_preview_are_counts_only(client, fresh_seed):
    areas = {a["area"]: a["people"] for a in client.get("/admin/campaigns/areas", headers=content()).json()}
    assert areas[WARD] > 20
    body = {k: v for k, v in mr().items() if k not in ("vaccine_code", "title_en", "title_bn")}
    r = client.post("/admin/campaigns/preview", json=body, headers=content())
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["eligible"] >= 2 and 0 < p["reachable"] <= p["eligible"]
    assert set(p) == {"eligible", "reachable"}


def test_create_flags_and_sends_one_sms_per_manager(client, fresh_seed):
    r = client.post("/admin/campaigns", json=mr(), headers=content())
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["status"] == "scheduled" and c["flagged"] >= 2 and c["sms_sent"] >= 1 and not c["queued_for_morning"]
    assert "Rafi" not in r.text                                         # the admin never sees who
    with db() as s:
        to_rina = s.scalars(select(Reminder).where(Reminder.kind == "campaign", Reminder.recipient_id == rina_id(s),
                                                   Reminder.vaccine_code == "MR")).all()
        assert len(to_rina) == 1                                        # one SMS listing her children
        assert "Rafi" in to_rina[0].body_en and "Nusrat" in to_rina[0].body_en
        assert "রাফি" in to_rina[0].body_bn
        baby = s.scalar(select(Person.id).where(Person.tika_id == "TT-2026-1201"))
        cid = uuid.UUID(c["id"])
        assert s.get(CampaignFlag, (cid, baby)) is None                # 6 days old: outside the band
        assert s.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == "campaign.create")) == 1
        mr_sms = select(func.count(Reminder.id)).where(Reminder.kind == "campaign", Reminder.vaccine_code == "MR")
        before = s.scalar(mr_sms)
        assert campaigns.run(s, s.get(Campaign, cid), clock.today(s), clock.now(s)) == 0   # nothing twice
        assert s.scalar(mr_sms) == before


def test_someone_registered_later_is_flagged_and_alerted(client, fresh_seed):
    c = client.post("/admin/campaigns", json=mr(), headers=content()).json()
    cid = uuid.UUID(c["id"])
    with db() as s:
        t = clock.today(s)
        p = Person(id=uuid.uuid4(), tika_id="TT-3001-0001", name_en="Late Child", name_bn="নতুন শিশু",
                   dob=t - timedelta(days=800), sex="M", area=WARD, phone_enc=s.scalar(
                       select(Person.phone_enc).where(Person.tika_id == "TT-2048-0312")), language="bn")
        s.add(p)
        s.commit()
        campaigns.run(s, s.get(Campaign, cid), t, clock.now(s))
        f = s.get(CampaignFlag, (cid, p.id))
        assert f is not None and f.notified_at is not None


def test_validation(client, fresh_seed):
    t = today()
    bad = [mr(start_date=str(t - timedelta(days=1))), mr(vaccine_code="TCV"), mr(area="Nowhere"),
           mr(age_min_days=400, age_max_days=300), mr(end_date=str(t + timedelta(days=200)))]
    for b in bad:
        assert client.post("/admin/campaigns", json=b, headers=content()).status_code == 422, b


def test_cancel_stops_new_flags(client, fresh_seed):
    c = client.post("/admin/campaigns", json=mr(area="Dhaka", age_min_days=30 * 365, age_max_days=80 * 365),
                    headers=content()).json()
    assert client.post(f"/admin/campaigns/{c['id']}/cancel", json={"reason": ""}, headers=content()).status_code == 422
    r = client.post(f"/admin/campaigns/{c['id']}/cancel", json={"reason": "Vaccine stock delayed"}, headers=content())
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert client.post(f"/admin/campaigns/{c['id']}/cancel", json={"reason": "again"}, headers=content()).status_code == 409
    cid = uuid.UUID(c["id"])
    with db() as s:
        n = s.scalar(select(func.count()).select_from(CampaignFlag).where(CampaignFlag.campaign_id == cid))
        s.add(Person(id=uuid.uuid4(), tika_id="TT-3001-0002", name_en="New Pilgrim", name_bn="নতুন", sex="F",
                     dob=clock.today(s) - timedelta(days=40 * 365), area="Dhaka", language="bn"))
        s.commit()
        assert campaigns.run(s, s.get(Campaign, cid), clock.today(s), clock.now(s)) == 0
        assert s.scalar(select(func.count()).select_from(CampaignFlag).where(CampaignFlag.campaign_id == cid)) == n


def test_quiet_hours_flag_now_send_later(client, fresh_seed, monkeypatch):
    from app.config import get_settings
    with db() as s:   # closed at once: an unclosed session would block the next reseed's TRUNCATE
        h = clock.now(s).astimezone(clock.DHAKA).hour
    monkeypatch.setattr(get_settings(), "reminder_hours", f"{(h + 1) % 24}-{(h + 1) % 24 + 1 if (h + 1) % 24 < 23 else 24}")
    c = client.post("/admin/campaigns", json=mr(), headers=content()).json()
    assert c["queued_for_morning"] is True and c["sms_sent"] == 0 and c["flagged"] >= 2 and c["notified"] == 0


def test_notify_after_cancel_sends_nothing(client, fresh_seed, monkeypatch):
    """A cancel that lands while a pass is running: the claim checks the campaign is still live, so nothing goes out."""
    from app.config import get_settings
    with db() as s:   # closed at once: an unclosed session would block the next reseed's TRUNCATE
        h = clock.now(s).astimezone(clock.DHAKA).hour
    monkeypatch.setattr(get_settings(), "reminder_hours", f"{(h + 1) % 24}-{(h + 1) % 24 + 1 if (h + 1) % 24 < 23 else 24}")
    c = client.post("/admin/campaigns", json=mr(), headers=content()).json()   # flagged, not yet sent (quiet hours)
    assert client.post(f"/admin/campaigns/{c['id']}/cancel", json={"reason": "Stock delayed"}, headers=content()).status_code == 200
    with db() as s:
        camp = s.get(Campaign, uuid.UUID(c["id"]))
        assert campaigns.notify(s, camp, clock.today(s), clock.now(s)) == (0, 0)
        assert s.scalar(select(func.count(Reminder.id)).where(Reminder.kind == "campaign", Reminder.vaccine_code == "MR")) == 0


def test_preview_checks_like_create(client, fresh_seed):
    body = {k: v for k, v in mr(area="Nowhere").items() if k not in ("vaccine_code", "title_en", "title_bn")}
    assert client.post("/admin/campaigns/preview", json=body, headers=content()).status_code == 422
    body = {k: v for k, v in mr(age_min_days=500, age_max_days=100).items() if k not in ("vaccine_code", "title_en", "title_bn")}
    assert client.post("/admin/campaigns/preview", json=body, headers=content()).status_code == 422
