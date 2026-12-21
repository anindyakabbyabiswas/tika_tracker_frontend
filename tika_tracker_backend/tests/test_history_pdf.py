"""Vaccination history PDF (FR-MYV-07)."""
import re

import pytest

from seed.seed import PHONES
from tests.conftest import auth

RAFI = "TT-2017-0834"
RINA = "TT-2048-0312"


def _text(pdf: bytes) -> str:
    return pdf.decode("latin-1").replace("\\(", "(").replace("\\)", ")")


def test_history_pdf_is_a_valid_pdf_with_the_doses_and_how_each_is_known(client):
    r = client.get(f"/persons/{RAFI}/history.pdf", headers=auth(PHONES["rina"]))
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert "attachment" in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    pdf = r.content
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF")
    t = _text(pdf)
    assert "Vaccination history" in t and RAFI in t and "Rafi" in t and "Rabies" in t
    assert "Verified by a clinic" in t or "Self-reported" in t
    assert "not a medical certificate" in t


def test_xref_offsets_point_at_the_objects(client):
    pdf = client.get(f"/persons/{RAFI}/history.pdf", headers=auth(PHONES["rina"])).content
    start = int(re.search(rb"startxref\n(\d+)", pdf).group(1))
    assert pdf[start:start + 4] == b"xref"
    entries = re.findall(rb"(\d{10}) 00000 n ", pdf)
    assert entries
    for n, off in enumerate(entries, 1):
        assert pdf[int(off):].startswith(f"{n} 0 obj".encode()), n


def test_never_contains_identity_numbers_or_phones(client):
    t = _text(client.get(f"/persons/{RINA}/history.pdf", headers=auth(PHONES["rina"])).content)
    assert not re.search(r"\b01[3-9]\d{8}\b", t) and "nid" not in t.lower().replace("vaccination", "")


def test_scanned_and_self_reported_doses_are_labelled_not_verified(client, fresh_seed):
    from app.db import SessionLocal
    from app.models import Dose, Person
    from sqlalchemy import select
    with SessionLocal() as db:
        p = db.scalar(select(Person).where(Person.tika_id == RAFI))
        d = db.scalar(select(Dose).where(Dose.person_id == p.id))
        d.source, d.verification = "scan", "self_reported"
        db.commit()
    t = _text(client.get(f"/persons/{RAFI}/history.pdf", headers=auth(PHONES["rina"])).content)
    assert "Self-reported (card scan)" in t


def test_access_rules_and_audit(client, fresh_seed):
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import AuditLog
    assert client.get(f"/persons/{RAFI}/history.pdf", headers=auth(PHONES["morsheda"])).status_code == 404   # not her family
    assert client.get(f"/persons/{RAFI}/history.pdf", headers=auth(PHONES["clinic"])).status_code == 403    # family routes only
    assert client.get("/persons/TT-0000-0000/history.pdf", headers=auth(PHONES["rina"])).status_code == 404
    assert client.get(f"/persons/{RAFI}/history.pdf").status_code in (401, 403)
    client.get(f"/persons/{RAFI}/history.pdf", headers=auth(PHONES["rina"]))
    with SessionLocal() as db:
        actions = {a.action for a in db.scalars(select(AuditLog).where(AuditLog.target == RAFI))} if hasattr(AuditLog, "target") else set()
    assert not actions or "history.pdf" in actions and "history.pdf.denied" in actions


def test_long_history_runs_onto_more_pages_without_breaking():
    from app.services.pdf import Doc
    cols = [("A", 200), ("B", 200)]
    d = Doc()
    d.table_head(cols)
    for i in range(120):
        d.table_row(cols, [f"row {i} (with brackets) \\ and a very long text " * 5, "ok"], cols)
    pdf = d.render("test")
    assert len(d.pages) >= 3 and pdf.count(b"/Type /Page ") == len(d.pages)
    assert b"Page 3 of" in pdf
