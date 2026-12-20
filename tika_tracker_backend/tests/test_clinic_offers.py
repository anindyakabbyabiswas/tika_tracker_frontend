"""Clinic vaccine offers with own prices (FR-CVM-01/02, FR-PRC-05/06)."""
import pytest
from sqlalchemy import select

from seed.seed import PHONES, W7
from tests.conftest import auth

URL = f"/clinics/{W7}/vaccines"


def test_list_shows_catalogue_with_read_only_reference_range(client):
    r = client.get(URL, headers=auth(PHONES["clinic"]))
    assert r.status_code == 200
    rows = {row["code"]: row for row in r.json()["rows"]}
    assert len(rows) == 39
    rota = rows["ROTA"]["reference"]
    assert rota["status"] == "observed_unverified" and rota["observations"] == 3 and rota["verified"] == 0
    assert rows["DENGUE"]["reference"]["min"] is None
    assert r.json()["disclaimer"]


@pytest.mark.parametrize("who", ["rina", "agency", "admin", "employer"])
def test_only_clinic_staff(client, who):
    assert client.get(URL, headers=auth(PHONES[who])).status_code == 403


def test_other_clinic_gets_404(client):
    assert client.get(URL, headers=auth(PHONES["clinic2"])).status_code == 404
    r = client.put(f"{URL}/HEPB", headers=auth(PHONES["clinic2"]), json={"price": 1})
    assert r.status_code == 404


def test_set_offer_writes_history_and_audit_and_never_touches_reference(client, fresh_seed):
    from app.db import SessionLocal
    from app.models import AuditLog, PriceObservation
    h = auth(PHONES["clinic"])
    with SessionLocal() as db:
        before = db.scalar(select(PriceObservation).where(PriceObservation.vaccine_code == "HEPB")).price_min_paisa
    r = client.put(f"{URL}/HEPB", headers=h, json={"price": 450, "admin_fee": 50, "availability": "available"})
    assert r.status_code == 200 and r.json()["price"] == 450 and r.json()["admin_fee"] == 50
    # Same values again: no new history row.
    client.put(f"{URL}/HEPB", headers=h, json={"price": 450, "admin_fee": 50, "availability": "out_of_stock"})
    client.put(f"{URL}/HEPB", headers=h, json={"price": 500, "admin_fee": 50, "discount": 20})
    hist = client.get(f"{URL}/HEPB/history", headers=h).json()["rows"]
    assert [x["price"] for x in hist] == [500, 450]
    row = next(x for x in client.get(URL, headers=h).json()["rows"] if x["code"] == "HEPB")
    assert row["offer"]["price"] == 500 and row["offer"]["discount"] == 20
    with SessionLocal() as db:
        assert db.scalar(select(PriceObservation).where(PriceObservation.vaccine_code == "HEPB")).price_min_paisa == before
        actions = db.scalars(select(AuditLog.action).where(AuditLog.action.like("clinic.offer.%"))).all()
    assert actions.count("clinic.offer.create") == 1 and actions.count("clinic.offer.update") == 2


@pytest.mark.parametrize("body", [{"price": -1}, {"price": 100, "discount": 200}, {"availability": "maybe"}])
def test_offer_validation(client, body):
    assert client.put(f"{URL}/HEPB", headers=auth(PHONES["clinic"]), json=body).status_code == 422


def test_unknown_vaccine_404(client):
    assert client.put(f"{URL}/NOPE", headers=auth(PHONES["clinic"]), json={}).status_code == 404
