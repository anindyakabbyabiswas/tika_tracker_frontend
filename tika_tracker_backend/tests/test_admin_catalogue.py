"""Catalogue review by the content reviewer (FR-CAT review, archive, before/after audit)."""
import pytest
from sqlalchemy import select

from seed.seed import PHONES
from tests.conftest import auth

URL = "/admin/catalogue/vaccines"
DOCTOR, RINA = PHONES["admin_content"], PHONES["rina"]


def _visible_to_family(client):
    return {v["code"] for v in client.get("/catalogue/vaccines", headers=auth(RINA)).json()["vaccines"]}


def _row(client, code):
    return next(r for r in client.get(URL, headers=auth(DOCTOR)).json()["rows"] if r["code"] == code)


@pytest.mark.parametrize("who", ["rina", "clinic", "agency", "admin_verify", "admin_finance"])
def test_only_the_content_reviewer(client, who):
    assert client.get(URL, headers=auth(PHONES[who])).status_code == 403


def test_queue_counts_and_who_can_be_approved(client):
    r = client.get(URL, headers=auth(DOCTOR)).json()
    assert len(r["rows"]) == r["drafts"] + r["approved"] + r["archived"] == 39
    name_only = _row(client, "ROTA")
    assert name_only["has_facts"] is False and name_only["can_approve"] is False
    assert any(x["can_approve"] for x in r["rows"])        # the seeded drafts that state facts and cite sources


def test_name_only_draft_cannot_be_approved(client):
    r = client.post(f"{URL}/ROTA/approve", headers=auth(DOCTOR), json={})
    assert r.status_code == 409 and "no medical facts" in r.json()["detail"]


def test_approve_shows_to_families_then_return_and_archive_hide_it(client, fresh_seed):
    from app.db import SessionLocal
    from app.models import AuditLog, CatalogueChange
    h = auth(DOCTOR)
    code = next(x["code"] for x in client.get(URL, headers=h).json()["rows"] if x["can_approve"])
    assert code not in _visible_to_family(client)
    assert client.post(f"{URL}/{code}/approve", headers=h, json={"note": "Checked against the cited sources"}).status_code == 200
    assert code in _visible_to_family(client)
    assert client.post(f"{URL}/{code}/approve", headers=h, json={}).status_code == 409          # already approved

    assert client.post(f"{URL}/{code}/return", headers=h, json={"reason": "x"}).status_code == 422   # reason too short
    assert client.post(f"{URL}/{code}/return", headers=h, json={"reason": "Dose wording needs a source"}).status_code == 200
    assert code not in _visible_to_family(client) and _row(client, code)["status"] == "draft"

    client.post(f"{URL}/{code}/approve", headers=h, json={})
    assert client.post(f"{URL}/{code}/archive", headers=h, json={"reason": "Withdrawn from the national programme"}).status_code == 200
    assert code not in _visible_to_family(client) and _row(client, code)["status"] == "archived"
    assert client.post(f"{URL}/{code}/archive", headers=h, json={"reason": "again please"}).status_code == 409
    assert client.post(f"{URL}/{code}/return", headers=h, json={"reason": "not for archived"}).status_code == 409

    hist = client.get(f"{URL}/{code}/history", headers=h).json()
    assert [x["action"] for x in hist][:2] == ["archive", "approve"]
    assert hist[-1]["before_status"] == "draft" and hist[-1]["after_status"] == "approved"
    with SessionLocal() as db:
        acts = db.scalars(select(AuditLog.action).where(AuditLog.action.like("catalogue.%"))).all()
        assert {"catalogue.approve", "catalogue.return", "catalogue.archive"} <= set(acts)
        assert db.scalar(select(CatalogueChange).where(CatalogueChange.entity_id == code)) is not None


def test_unknown_code_404(client):
    assert client.post(f"{URL}/NOPE/approve", headers=auth(DOCTOR), json={}).status_code == 404
