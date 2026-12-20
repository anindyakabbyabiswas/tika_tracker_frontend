"""Reference vaccine prices (SRS 3.15.6, FR-PRC-01..04, FR-PRC-07)."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select, text

from seed.pricing import OBSERVATIONS
from seed.seed import PHONES
from tests.conftest import auth


def _session():
    from app.db import SessionLocal
    return SessionLocal()


@pytest.fixture
def approved_hepb():
    """Temporarily approve one catalogue vaccine so family-facing reads can be tested."""
    from app.models import Vaccine
    with _session() as db:
        db.get(Vaccine, "HEPB").status = "approved"
        db.commit()
    yield "HEPB"
    with _session() as db:
        db.get(Vaccine, "HEPB").status = "draft"
        db.commit()


def test_seed_keeps_every_observation_with_provenance_and_unverified():
    from app.models import PriceObservation
    with _session() as db:
        rows = db.scalars(select(PriceObservation).where(PriceObservation.observed_on == date(2026, 12, 20))).all()
    assert len(rows) == len(OBSERVATIONS) == 39
    assert {r.verification for r in rows} == {"unverified"}
    assert {r.price_type for r in rows} == {"unclassified"}       # pooled across providers: never classified
    assert {r.availability for r in rows} == {"unknown"}          # a published price does not prove stock
    assert {r.unit for r in rows} == {"unknown"}
    assert all(r.source_note and "not recorded" in r.source_note for r in rows)
    tt = next(r for r in rows if r.brand_label == "TT Vax")
    assert (tt.price_min_paisa, tt.price_max_paisa) == (8550, 20000)  # range kept, not averaged


def test_every_vaccine_has_a_research_status(client):
    r = client.get("/admin/pricing", headers=auth(PHONES["admin_finance"]))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["vaccines"] == len(body["rows"]) and body["vaccines"] >= 39
    assert body["with_observations"] + body["without_observations"] == body["vaccines"]
    statuses = {row["vaccine_code"]: row for row in body["rows"]}
    assert statuses["ROTA"]["research_status"] == "observed_unverified"
    assert statuses["ROTA"]["observations"] == 3
    assert statuses["DENGUE"]["research_status"] == "not_researched"
    assert statuses["DENGUE"]["research_note"]
    assert all(row["research_status"] for row in body["rows"])


def test_draft_vaccine_prices_are_hidden_from_families_and_clinics(client):
    for who in ("rina", "clinic"):
        r = client.get("/catalogue/vaccines/HEPB/prices", headers=auth(PHONES[who]))
        assert r.status_code == 404
    r = client.get("/catalogue/vaccines/HEPB/prices", headers=auth(PHONES["admin_content"]))
    assert r.status_code == 200 and len(r.json()["observations"]) == 3


def test_include_drafts_is_admin_only(client):
    r = client.get("/catalogue/vaccines", params={"include_drafts": True}, headers=auth(PHONES["rina"]))
    assert r.status_code == 200 and r.json()["total"] == 0
    r = client.get("/catalogue/vaccines/HEPB", params={"include_drafts": True}, headers=auth(PHONES["rina"]))
    assert r.status_code == 404
    r = client.get("/catalogue/vaccines", params={"include_drafts": True}, headers=auth(PHONES["admin"]))
    assert r.json()["total"] >= 39


def test_family_sees_prices_of_an_approved_vaccine_with_disclaimer(client, approved_hepb):
    r = client.get(f"/catalogue/vaccines/{approved_hepb}/prices", headers=auth(PHONES["rina"]))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["research_status"] == "observed_unverified"
    assert "not what a clinic charges" in body["disclaimer"]
    labels = {o["brand_label"]: o for o in body["observations"]}
    assert labels["Hepa-B Adult"]["price_min"] == 400 and labels["Hepa-B Adult"]["price_max"] == 550
    assert labels["Engerix-B"]["verification"] == "unverified"


@pytest.mark.parametrize("who", ["rina", "clinic", "agency", "admin_verify"])
def test_only_finance_content_or_super_admin_reach_pricing_admin(client, who):
    assert client.get("/admin/pricing", headers=auth(PHONES[who])).status_code == 403
    assert client.post("/admin/pricing/observations", headers=auth(PHONES[who]), json={}).status_code in (403, 422)


def test_pooled_observation_cannot_be_verified(client):
    from app.models import PriceObservation
    with _session() as db:
        pooled = db.scalar(select(PriceObservation).where(PriceObservation.brand_label == "Rotarix"))
    r = client.post(f"/admin/pricing/observations/{pooled.id}/verify", json={}, headers=auth(PHONES["admin_finance"]))
    assert r.status_code == 409
    # The database refuses it too, whatever the code path.
    from sqlalchemy.exc import IntegrityError
    with _session() as db, pytest.raises(IntegrityError):
        db.execute(text("update tika.price_observation set verification='verified' where id=:i"), {"i": pooled.id})
        db.commit()


def _source_id(client):
    r = client.get("/admin/pricing/sources", headers=auth(PHONES["admin_finance"]))
    assert r.status_code == 200 and len(r.json()) == 7
    return next(s["id"] for s in r.json() if s["name"] == "Arogga")


def test_attributed_observation_can_be_verified_and_is_audited(client, fresh_seed):
    h = auth(PHONES["admin_finance"])
    body = {"vaccine_code": "JE", "brand_label": "Imojev", "price_type": "private_retail", "price_min": 2040,
            "price_max": 2040, "unit": "dose", "price_source_id": _source_id(client),
            "source_url": "https://www.arogga.com/category/medicine/6385/vaccines-anti-sera-immunoglobulin",
            "observed_on": "2026-12-20", "mapping_status": "confirmed"}
    r = client.post("/admin/pricing/observations", json=body, headers=h)
    assert r.status_code == 201, r.text
    new = r.json()
    assert new["verification"] == "unverified" and new["source"]["name"] == "Arogga"
    r = client.post(f"/admin/pricing/observations/{new['id']}/verify", json={"note": "checked page"}, headers=h)
    assert r.status_code == 200 and r.json()["verification"] == "verified"
    detail = client.get("/admin/pricing/vaccines/JE", headers=h).json()
    assert detail["research_status"] == "verified"
    assert detail["observations"][0]["id"] == new["id"]          # verified first
    assert len(detail["observations"]) == 2                       # the pooled row is kept, not replaced
    from app.models import AuditLog
    with _session() as db:
        actions = set(db.scalars(select(AuditLog.action).where(AuditLog.target.like(f"JE:{new['id']}"))))
    assert {"pricing.observation.add", "pricing.observation.verify"} <= actions


@pytest.mark.parametrize("change,detail", [
    ({"price_source_id": None, "source_url": None}, "source"),
    ({"price_min": 500, "price_max": 400}, "price_max"),
    ({"unit": "pack", "pack_size": None}, "pack size"),
])
def test_observation_validation(client, change, detail):
    body = {"vaccine_code": "JE", "brand_label": "Imojev", "price_type": "hospital", "price_min": 100,
            "price_max": 200, "source_url": "https://example.org/prices", "observed_on": "2026-12-20", **change}
    r = client.post("/admin/pricing/observations", json=body, headers=auth(PHONES["admin_finance"]))
    assert r.status_code == 422 and detail in r.text


def test_observation_date_cannot_be_in_the_future(client):
    from app import clock
    with _session() as db:
        future = (clock.today(db) + timedelta(days=2)).isoformat()
    body = {"vaccine_code": "JE", "brand_label": "Imojev", "price_type": "hospital", "price_min": 100,
            "price_max": 200, "source_url": "https://example.org/prices", "observed_on": future}
    r = client.post("/admin/pricing/observations", json=body, headers=auth(PHONES["admin_finance"]))
    assert r.status_code == 422


def test_withdrawn_is_hidden_kept_and_final(client, fresh_seed, approved_hepb):
    from app.models import PriceObservation
    with _session() as db:
        obs = db.scalar(select(PriceObservation).where(PriceObservation.brand_label == "Engerix-B"))
    h = auth(PHONES["admin_content"])
    assert client.post(f"/admin/pricing/observations/{obs.id}/withdraw", json={"reason": "x"}, headers=h).status_code == 422
    r = client.post(f"/admin/pricing/observations/{obs.id}/withdraw", json={"reason": "Duplicate of a newer row"},
                    headers=h)
    assert r.status_code == 200 and r.json()["verification"] == "withdrawn"
    assert client.post(f"/admin/pricing/observations/{obs.id}/verify", json={}, headers=h).status_code == 409
    family = client.get("/catalogue/vaccines/HEPB/prices", headers=auth(PHONES["rina"])).json()
    assert "Engerix-B" not in {o["brand_label"] for o in family["observations"]}
    admin = client.get("/admin/pricing/vaccines/HEPB", headers=h).json()
    assert "Engerix-B" in {o["brand_label"] for o in admin["observations"]}


def test_research_status_can_be_recorded(client, fresh_seed):
    h = auth(PHONES["admin_finance"])
    r = client.put("/admin/pricing/vaccines/MPOX/research", json={"status": "specialised_channel",
                                                                  "note": "Only through outbreak response"}, headers=h)
    assert r.status_code == 200 and r.json()["research_status"] == "specialised_channel"
    r = client.put("/admin/pricing/vaccines/MPOX/research", json={"status": "verified"}, headers=h)
    assert r.status_code == 422      # derived statuses cannot be set by hand
