"""Card scan and dose saving (UC-2: FR-OCR-01..03, NFR-PRV-02, FR-CLN-02 "clinic doses never overwritten")."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models import Dose, Person
from app.services import card_reader, llm, name_reader
from app.services.card_reader import dose_number, normalise, parse_date, vaccine_code
from seed.seed import PHONES
from tests.conftest import auth

RINA, KARIM, RAFI, BABY = "TT-2048-0312", "TT-1082-4951", "TT-2017-0834", "TT-2026-1201"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
JPEG_HEADER = b"\xff\xd8\xff" + b"HEADER-WITH-CHILD-NAME" * 4


def db():
    from app.db import SessionLocal
    return SessionLocal()


# ---------- parsing ----------

@pytest.mark.parametrize("text,code", [("Pentavalent", "PENTA"), ("পেন্টা", "PENTA"), ("OPV", "OPV"), ("পোলিও", "OPV"),
                                       ("BCG", "BCG"), ("Measles-Rubella", "MR"), ("TT", "TD"), ("Hep-B", None)])
def test_vaccine_aliases(text, code):
    assert vaccine_code(text) == code


@pytest.mark.parametrize("text,expected", [("14/03/2025", date(2025, 3, 14)), ("১৪-০৩-২০২৫", date(2025, 3, 14)),
                                           ("14 Mar 2025", date(2025, 3, 14)), ("2025-03-14", date(2025, 3, 14)),
                                           ("14.3.25", date(2025, 3, 14)), ("31/02/2025", None), ("", None)])
def test_dates(text, expected):
    assert parse_date(text) == expected


def test_opv_numbered_from_zero_on_cards():
    assert dose_number("0", "OPV") == 0 and dose_number("২", "OPV") == 2 and dose_number("3", "OPV") == 3
    assert dose_number("0", "PENTA") == 1
    assert dose_number("2", "PENTA") == 2 and dose_number("", "BCG") == 1 and dose_number("", "PENTA") is None


def test_normalise_clamps_confidence_and_keeps_unknown_vaccine_unmapped():
    rows = normalise({"rows": [{"vaccine": "Hep-B", "dose": "1", "date": "01/01/2025", "confidence": {"vaccine": 3, "date": "x"}}]})
    assert rows[0].vaccine_code is None and rows[0].confidence == {"vaccine": 1.0, "dose": 0.0, "date": 0.0}


# ---------- providers ----------

class _Err(Exception):
    def __init__(self, code):
        self.code = code


def test_gemini_429_falls_back_to_openrouter(monkeypatch):
    s = llm.get_settings()
    monkeypatch.setattr(s, "gemini_api_key", "k" * 20)
    monkeypatch.setattr(s, "openrouter_api_key", "k" * 20)
    monkeypatch.setattr(llm, "_gemini", lambda *a: (_ for _ in ()).throw(_Err(429)))
    monkeypatch.setattr(llm, "_openrouter", lambda *a: '{"rows": []}')
    assert llm.generate("x").provider == "openrouter"


def test_no_provider_gives_sample_rows(monkeypatch):
    s = llm.get_settings()
    monkeypatch.setattr(s, "gemini_api_key", "")
    monkeypatch.setattr(s, "openrouter_api_key", "")
    from datetime import date, timedelta
    born = date(2017, 8, 20)
    r = card_reader.read_dose_table(PNG, "image/png", dob=born)
    assert r.provider == "sample" and len(r.rows) == 6
    assert r.rows[0].vaccine_code == "BCG" and r.rows[0].date == born          # birth dose
    assert r.rows[-1].date == born + timedelta(days=70)                          # Penta 2, from the rules file
    assert sum(1 for x in r.rows if x.confidence["date"] < 0.8) == 1            # one date to check
    baby = date(2026, 12, 12)                                                    # six days old: only birth doses
    young = card_reader.read_dose_table(PNG, "image/png", dob=baby, today=date(2026, 12, 18))
    assert [(x.vaccine_code, x.dose_no) for x in young.rows] == [("BCG", 1), ("OPV", 0)]


def test_name_reader_refuses_non_local_ollama(monkeypatch):
    monkeypatch.setattr(llm.get_settings(), "ollama_url", "https://example.com")
    called = []
    monkeypatch.setattr(name_reader.httpx, "post", lambda *a, **k: called.append(1))
    assert name_reader._ollama(b"img") is None and called == []


# ---------- POST /scans ----------

def test_scan_sends_only_the_dose_table_to_the_ai(client, monkeypatch):
    sent = []

    def fake_generate(prompt, **kw):
        sent.extend(i.data for i in kw.get("images", []))
        return llm.LlmResult('{"rows": [{"vaccine": "Pentavalent", "dose": "2", "date": "14/03/2025", '
                             '"confidence": {"vaccine": 0.95, "dose": 0.9, "date": 0.7}}]}', "gemini", "m")

    monkeypatch.setattr(card_reader, "generate", fake_generate)
    monkeypatch.setattr(name_reader, "_ollama", lambda img: "Rafi Akter")
    r = client.post("/scans", data={"tika_id": RAFI}, headers=auth(PHONES["rina"]),
                    files={"dose_table": ("t.png", PNG, "image/png"), "header": ("h.jpg", JPEG_HEADER, "image/jpeg")})
    assert r.status_code == 200, r.text
    out = r.json()
    assert sent == [PNG]                      # the header crop never reached the AI provider
    assert out["name_guess"] == "Rafi Akter" and out["name_reader"] == "ollama"
    row = out["rows"][0]
    assert row["vaccine_code"] == "PENTA" and row["dose_no"] == 2 and row["date"] == "2025-03-14" and row["low"] == ["date"]


def test_scan_permissions_and_file_checks(client):
    files = {"dose_table": ("t.png", PNG, "image/png")}
    assert client.post("/scans", data={"tika_id": RINA}, files=files, headers=auth(PHONES["karim"])).status_code == 404
    assert client.post("/scans", data={"tika_id": RAFI}, files=files, headers=auth(PHONES["clinic"])).status_code == 403
    bad = {"dose_table": ("t.gif", b"GIF89a....", "image/gif")}
    assert client.post("/scans", data={"tika_id": RAFI}, files=bad, headers=auth(PHONES["rina"])).status_code == 415
    big = {"dose_table": ("t.png", PNG + b"0" * (5 * 1024 * 1024), "image/png")}
    assert client.post("/scans", data={"tika_id": RAFI}, files=big, headers=auth(PHONES["rina"])).status_code == 413
    assert client.post("/scans", data={"tika_id": RAFI}, headers=auth(PHONES["rina"])).status_code == 422


def test_vaccines_list(client):
    v = {x["code"]: x for x in client.get("/vaccines").json()}
    assert v["OPV"]["max_dose"] == 3 and v["OPV"]["min_dose"] == 0 and v["PENTA"]["name"]["bn"]   # OPV is 0-3


# ---------- POST /doses ----------

def _doses(tika_id, source, *rows):
    return {"tika_id": tika_id, "source": source,
            "doses": [{"vaccine_code": c, "dose_no": n, "date": str(d), "place": "Mugda Ward 7 Clinic"} for c, n, d in rows]}


def test_scan_saves_and_clinic_dose_is_never_overwritten(client, fresh_seed):
    with db() as s:
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        given = s.scalar(select(Dose).where(Dose.person_id == rafi.id, Dose.vaccine_code == "RABIES", Dose.dose_no == 1))
        clinic_date, birth = given.date, rafi.dob
    body = _doses(RAFI, "scan", ("RABIES", 1, clinic_date + timedelta(days=1)), ("BCG", 1, birth + timedelta(days=2)))
    r = client.post("/doses", json=body, headers=auth(PHONES["rina"])).json()
    assert {x["vaccine_code"]: x["outcome"] for x in r["results"]} == {"RABIES": "kept_clinic", "BCG": "saved"}
    assert r["kept_clinic"] == 1
    with db() as s:
        d = s.scalar(select(Dose).where(Dose.person_id == rafi.id, Dose.vaccine_code == "RABIES", Dose.dose_no == 1))
        assert d.date == clinic_date and d.source == "clinic"


def test_clinic_confirmation_replaces_scan_and_joins_the_course(client, fresh_seed):
    today = client.get("/me/family", headers=auth(PHONES["rina"])).json()["today"]
    r = client.post("/doses", json=_doses(RAFI, "clinic", ("RABIES", 3, today)), headers=auth(PHONES["clinic"]))
    assert r.status_code == 200 and r.json()["results"][0]["outcome"] == "saved"
    sched = client.get(f"/persons/{RAFI}/schedule", headers=auth(PHONES["rina"])).json()
    dose3 = next(i for i in sched["items"] if i["vaccine_code"] == "RABIES" and i["dose_no"] == 3)
    assert dose3["status"] == "given"
    # a later scan of the same dose does not replace it
    r = client.post("/doses", json=_doses(RAFI, "scan", ("RABIES", 3, today)), headers=auth(PHONES["rina"])).json()
    assert r["results"][0]["outcome"] == "kept_clinic"


def test_dose_source_matches_role_and_values_are_checked(client, fresh_seed):
    ok = ("BCG", 1, date.today() - timedelta(days=365))
    assert client.post("/doses", json=_doses(RAFI, "clinic", ok), headers=auth(PHONES["rina"])).status_code == 403
    assert client.post("/doses", json=_doses(RAFI, "scan", ok), headers=auth(PHONES["clinic"])).status_code == 403
    assert client.post("/doses", json=_doses(RINA, "scan", ok), headers=auth(PHONES["karim"])).status_code == 404
    for bad in [("HEPB", 1, date(2020, 1, 1)), ("BCG", 2, date(2020, 1, 1)), ("BCG", 1, date(2099, 1, 1)),
                ("BCG", 1, date(2000, 1, 1))]:
        assert client.post("/doses", json=_doses(RAFI, "scan", bad), headers=auth(PHONES["rina"])).status_code == 422


def test_opv_birth_dose_zero_is_accepted_but_not_made_up_doses(client, fresh_seed):
    """The rules file numbers the OPV birth dose 0: it can be saved; a dose number the rules do not list cannot."""
    from tests.conftest import auth
    from seed.seed import PHONES
    with db() as s:
        birth = s.scalar(select(Person.dob).where(Person.tika_id == RAFI))
    h = auth(PHONES["rina"])
    ok = client.post("/doses", json={"tika_id": RAFI, "source": "scan",
                                     "doses": [{"vaccine_code": "OPV", "dose_no": 0, "date": str(birth)}]}, headers=h)
    assert ok.status_code == 200, ok.text
    for code, n in (("OPV", 4), ("PENTA", 0), ("BCG", 2)):
        bad = client.post("/doses", json={"tika_id": RAFI, "source": "scan",
                                          "doses": [{"vaccine_code": code, "dose_no": n, "date": str(birth + timedelta(days=90))}]}, headers=h)
        assert bad.status_code == 422, (code, n)
    v = {x["code"]: x for x in client.get("/vaccines").json()}
    assert (v["OPV"]["min_dose"], v["OPV"]["max_dose"]) == (0, 3) and v["PENTA"]["min_dose"] == 1
