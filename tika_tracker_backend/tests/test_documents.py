"""Certificates and card photos on a record (FR-MYV-05): who may upload, view, delete; type checked by bytes; a
document never makes a dose verified."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Dose, Person
from seed.seed import PHONES
from tests.conftest import auth

RAFI = "TT-2017-0834"
RINA, KARIM, CLINIC, STRANGER = PHONES["rina"], PHONES["karim"], PHONES["clinic"], PHONES["morsheda"]
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64


def _up(client, who, data=PNG, name="cert.png", tika_id=RAFI, **form):
    return client.post(f"/persons/{tika_id}/documents", headers=auth(who), files={"file": (name, data)}, data=form)


def test_family_uploads_lists_views_and_deletes(client):
    r = _up(client, RINA, kind="certificate")
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["mime"] == "image/png" and doc["size_bytes"] == len(PNG) and doc["can_delete"] is True
    listed = client.get(f"/persons/{RAFI}/documents", headers=auth(RINA)).json()
    assert doc["id"] in {d["id"] for d in listed}
    f = client.get(f"/persons/{RAFI}/documents/{doc['id']}/file", headers=auth(RINA))
    assert f.status_code == 200 and f.content == PNG and f.headers["content-type"] == "image/png"
    assert f.headers["x-content-type-options"] == "nosniff" and "no-store" in f.headers["cache-control"]
    # Karim (father, manages Rafi) may view and delete too.
    assert client.delete(f"/persons/{RAFI}/documents/{doc['id']}", headers=auth(KARIM)).status_code == 204
    assert client.get(f"/persons/{RAFI}/documents/{doc['id']}/file", headers=auth(RINA)).status_code == 404


def test_type_is_checked_from_the_bytes_and_size_is_capped(client):
    assert _up(client, RINA, data=b"<html>not a pdf</html>", name="cert.pdf").status_code == 415
    assert _up(client, RINA, data=PDF, name="cert.png").json()["mime"] == "application/pdf"
    assert _up(client, RINA, data=PNG + b"0" * (5 * 1024 * 1024)).status_code == 413


def test_a_person_that_is_not_shared_answers_404(client):
    doc = _up(client, RINA).json()
    assert client.get(f"/persons/{RAFI}/documents", headers=auth(STRANGER)).status_code == 404
    assert _up(client, STRANGER).status_code == 404
    assert client.get(f"/persons/{RAFI}/documents/{doc['id']}/file", headers=auth(STRANGER)).status_code == 404
    assert client.delete(f"/persons/{RAFI}/documents/{doc['id']}", headers=auth(STRANGER)).status_code == 404


def test_clinic_cannot_upload_or_delete(client):
    doc = _up(client, RINA).json()
    assert _up(client, CLINIC).status_code == 403
    assert client.delete(f"/persons/{RAFI}/documents/{doc['id']}", headers=auth(CLINIC)).status_code == 403


def test_link_to_a_dose_needs_both_fields_and_an_existing_dose(client):
    ok = _up(client, RINA, vaccine_code="RABIES", dose_no="1")
    assert ok.status_code == 201 and ok.json()["vaccine_code"] == "RABIES" and ok.json()["dose_no"] == 1
    assert _up(client, RINA, vaccine_code="RABIES").status_code == 422
    assert _up(client, RINA, vaccine_code="HPV", dose_no="1").status_code == 404


def test_a_certificate_never_makes_a_self_reported_dose_verified(client, fresh_seed):
    me = client.get("/me/family", headers=auth(RINA)).json()
    rina_id = next(m["tika_id"] for m in me["members"] if m["name_en"].startswith("Rina"))
    r = client.post("/doses", headers=auth(RINA), json={"tika_id": rina_id, "source": "self_report",
                                                          "doses": [{"vaccine_code": "MEN_ACWY", "dose_no": 1, "date": "2026-11-01"}]})
    assert r.status_code == 200 and r.json()["saved"] == 1
    assert _up(client, RINA, tika_id=rina_id, vaccine_code="MEN_ACWY", dose_no="1").status_code == 201
    with SessionLocal() as db:
        dose = db.scalar(select(Dose).join(Person, Person.id == Dose.person_id)
                         .where(Person.tika_id == rina_id, Dose.vaccine_code == "MEN_ACWY"))
        assert dose.source == "self_report" and dose.verification == "self_reported"
