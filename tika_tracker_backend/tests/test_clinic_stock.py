"""Clinic stock and giving a dose from stock (FR-INV-01..04, FR-CVM-05)."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from seed.seed import PHONES, W7
from tests.conftest import auth

BASE = f"/clinics/{W7}/stock"
RAFI = "TT-2017-0834"


def _today(client):
    return date.fromisoformat(client.get(BASE, headers=auth(PHONES["clinic"])).json()["today"])


def test_stock_overview_flags_expired_expiring_and_low(client):
    r = client.get(BASE, headers=auth(PHONES["clinic"]))
    assert r.status_code == 200
    lots = {x["lot_no"]: x for x in r.json()["lots"]}
    assert lots["DEMO-RBV-0071"]["state"] == "expired"
    assert lots["DEMO-VRB-0412"]["state"] == "expiring"
    assert lots["DEMO-RBV-1180"]["state"] == "ok" and lots["DEMO-RBV-1180"]["balance"] == 18
    flu = next(v for v in r.json()["vaccines"] if v["vaccine_code"] == "FLU")
    assert flu["low"] is True and flu["usable"] == 6
    rabies = next(v for v in r.json()["vaccines"] if v["vaccine_code"] == "RABIES")
    assert rabies["usable"] == 22   # the expired lot does not count


def test_fefo_suggests_earliest_expiry_and_hides_expired(client):
    lots = client.get(f"{BASE}/give/RABIES", headers=auth(PHONES["clinic"])).json()
    assert [x["lot_no"] for x in lots] == ["DEMO-VRB-0412", "DEMO-RBV-1180"]


@pytest.mark.parametrize("who", ["rina", "agency", "admin"])
def test_only_clinic_staff(client, who):
    assert client.get(BASE, headers=auth(PHONES[who])).status_code == 403


def test_other_clinic_404(client):
    assert client.get(BASE, headers=auth(PHONES["clinic2"])).status_code == 404


def _lot_id(client, lot_no):
    return next(x["id"] for x in client.get(BASE, headers=auth(PHONES["clinic"])).json()["lots"] if x["lot_no"] == lot_no)


def test_give_from_stock_records_lot_and_takes_one_vial(client, fresh_seed):
    from app.db import SessionLocal
    from app.models import Dose, StockTxn
    h = auth(PHONES["clinic"])
    lot = _lot_id(client, "DEMO-VRB-0412")
    today = _today(client)
    r = client.post("/doses", headers=h, json={"tika_id": RAFI, "source": "clinic", "doses": [
        {"vaccine_code": "RABIES", "dose_no": 3, "date": today.isoformat(), "lot_id": lot, "route": "IM", "site": "left_arm"}]})
    assert r.status_code == 200, r.text
    after = {x["lot_no"]: x for x in client.get(BASE, headers=h).json()["lots"]}
    assert after["DEMO-VRB-0412"]["balance"] == 3
    with SessionLocal() as db:
        d = db.scalar(select(Dose).where(Dose.vaccine_code == "RABIES", Dose.dose_no == 3, Dose.lot_id.is_not(None)))
        assert (d.batch, d.product, d.route, d.site, d.clinic_id) == ("DEMO-VRB-0412", "Verorab", "IM", "left_arm", W7)
        assert db.scalar(select(StockTxn).where(StockTxn.dose_id == d.id)).kind == "administered"
    # Sending the same confirmation again does not take a second vial.
    client.post("/doses", headers=h, json={"tika_id": RAFI, "source": "clinic", "doses": [
        {"vaccine_code": "RABIES", "dose_no": 3, "date": today.isoformat(), "lot_id": lot}]})
    assert {x["lot_no"]: x for x in client.get(BASE, headers=h).json()["lots"]}["DEMO-VRB-0412"]["balance"] == 3


def test_expired_recalled_and_wrong_vaccine_lots_are_refused(client, fresh_seed):
    h = auth(PHONES["clinic"])
    today = _today(client).isoformat()
    dose = {"vaccine_code": "RABIES", "dose_no": 3, "date": today}
    r = client.post("/doses", headers=h, json={"tika_id": RAFI, "source": "clinic",
                                               "doses": [{**dose, "lot_id": _lot_id(client, "DEMO-RBV-0071")}]})
    assert r.status_code == 409 and "expired" in r.json()["detail"]
    r = client.post("/doses", headers=h, json={"tika_id": RAFI, "source": "clinic",
                                               "doses": [{**dose, "lot_id": _lot_id(client, "DEMO-BCG-2201")}]})
    assert r.status_code == 422
    good = _lot_id(client, "DEMO-RBV-1180")
    assert client.post(f"{BASE}/lots/{good}/recall", headers=h, json={"reason": "Manufacturer recall notice"}).status_code == 204
    r = client.post("/doses", headers=h, json={"tika_id": RAFI, "source": "clinic", "doses": [{**dose, "lot_id": good}]})
    assert r.status_code == 409 and "recalled" in r.json()["detail"]
    lots = {x["lot_no"]: x for x in client.get(BASE, headers=h).json()["lots"]}
    assert lots["DEMO-RBV-1180"]["state"] == "recalled" and lots["DEMO-RBV-1180"]["balance"] == 0


def test_family_cannot_send_a_lot(client):
    r = client.post("/doses", headers=auth(PHONES["rina"]), json={"tika_id": RAFI, "source": "self_report", "doses": [
        {"vaccine_code": "RABIES", "dose_no": 3, "date": "2026-12-01", "route": "IM"}]})
    assert r.status_code == 422


def test_receive_waste_and_audit(client, fresh_seed):
    from app.db import SessionLocal
    from app.models import AuditLog
    h = auth(PHONES["clinic"])
    today = _today(client)
    prod = next(p for p in client.get(f"{BASE}/products", headers=h).json() if p["brand"] == "Rabivax")
    body = {"product_id": prod["id"], "lot_no": "new-lot-9", "expires_on": (today + timedelta(days=300)).isoformat(), "quantity": 10}
    r = client.post(f"{BASE}/lots", headers=h, json=body)
    assert r.status_code == 201 and r.json()["lot_no"] == "NEW-LOT-9" and r.json()["balance"] == 10
    r = client.post(f"{BASE}/lots", headers=h, json={**body, "quantity": 5})          # same lot again adds to it
    assert r.json()["balance"] == 15
    assert client.post(f"{BASE}/lots", headers=h, json={**body, "expires_on": (today - timedelta(days=1)).isoformat()}).status_code == 422
    lot = r.json()["id"]
    assert client.post(f"{BASE}/lots/{lot}/waste", headers=h, json={"quantity": 99, "reason": "broken"}).status_code == 409
    assert client.post(f"{BASE}/lots/{lot}/waste", headers=h, json={"quantity": 2, "reason": "Vial dropped"}).status_code == 204
    assert {x["id"]: x for x in client.get(BASE, headers=h).json()["lots"]}[lot]["balance"] == 13
    with SessionLocal() as db:
        acts = db.scalars(select(AuditLog.action).where(AuditLog.action.like("stock.%"))).all()
    assert acts.count("stock.received") == 2 and acts.count("stock.wasted") == 1


def test_clinic_gives_a_vaccine_outside_the_schedule(client, fresh_seed):
    """A clinic records any catalogue vaccine (here typhoid conjugate, not in the rules file) for an existing patient;
    it shows on the record under other_doses and the family gets the catalogue name in the SMS."""
    from app.db import SessionLocal
    from app.models import Reminder
    h = auth(PHONES["clinic"])
    today = _today(client).isoformat()
    r = client.post("/doses", headers=h, json={"tika_id": RAFI, "source": "clinic", "doses": [
        {"vaccine_code": "TCV", "dose_no": 1, "date": today, "route": "IM", "site": "left_thigh"}]})
    assert r.status_code == 200 and r.json()["saved"] == 1, r.text
    other = client.get(f"/persons/{RAFI}", headers=h).json()["other_doses"]
    assert [(o["vaccine_code"], o["dose_no"]) for o in other] == [("TCV", 1)]
    assert other[0]["vaccine"]["en"] == "Typhoid conjugate vaccine"
    with SessionLocal() as db:
        sms = db.scalar(select(Reminder).where(Reminder.kind == "confirmed", Reminder.vaccine_code == "TCV"))
        assert "Typhoid conjugate vaccine" in sms.body_en


def test_outside_schedule_rules(client):
    h = auth(PHONES["clinic"])
    today = _today(client).isoformat()
    bad = client.post("/doses", headers=h, json={"tika_id": RAFI, "source": "clinic",
                                                  "doses": [{"vaccine_code": "TCV", "dose_no": 0, "date": today}]})
    assert bad.status_code == 422
    unknown = client.post("/doses", headers=h, json={"tika_id": RAFI, "source": "clinic",
                                                      "doses": [{"vaccine_code": "NOPE", "dose_no": 1, "date": today}]})
    assert unknown.status_code == 422
    fam = client.post("/doses", headers=auth(PHONES["rina"]), json={"tika_id": RAFI, "source": "self_report",
                                                                     "doses": [{"vaccine_code": "TCV", "dose_no": 1, "date": today}]})
    assert fam.status_code == 422     # families stay on the national schedule
