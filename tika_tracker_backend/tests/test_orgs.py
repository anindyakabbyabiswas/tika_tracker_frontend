"""Organisation gate (SRS 3.11, FR-ADM-02/03; CLAUDE.md "organisations see nothing until an admin approves them AND
the person consents")."""
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.deps import Actor, require_org_approved
from app.models import Consent, Organization, Person
from seed.seed import PHONES
from tests.conftest import auth

RAFI = "TT-2017-0834"
W7 = "mugda-w7"


def db():
    from app.db import SessionLocal
    return SessionLocal()


def set_status(status: str) -> None:
    with db() as s:
        s.execute(update(Organization).where(Organization.clinic_id == W7).values(status=status))
        s.commit()


def test_seed_has_approved_and_pending_orgs():
    with db() as s:
        rows = dict(s.execute(select(Organization.name, Organization.status)).all())
    assert rows["Mugda Ward 7 Clinic"] == "approved" and rows["Baitul Safar Hajj & Umrah"] == "approved"
    assert rows["Kamalapur Community Clinic"] == "pending" and rows["Mugda General Hospital"] == "approved"


def test_contact_phone_is_encrypted():
    with db() as s:
        enc = s.scalar(select(Organization.contact_phone_enc).where(Organization.clinic_id == W7))
    assert enc and "0170" not in enc


@pytest.mark.parametrize("status", ["pending", "info_requested", "rejected", "suspended"])
def test_clinic_not_approved_sees_nothing(client, fresh_seed, status):
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).status_code == 200
    set_status(status)
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).status_code == 404


def test_approved_clinic_without_consent_sees_nothing(client, fresh_seed):
    with db() as s:
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        s.query(Consent).filter(Consent.person_id == rafi.id, Consent.scope == "clinic_share").delete()
        s.commit()
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).status_code == 404


def test_require_org_approved_dependency(fresh_seed):
    app = FastAPI()

    @app.get("/portal")
    def portal(actor: Actor = Depends(require_org_approved("clinic", "agency"))):
        return {"ok": True}

    c = TestClient(app)
    assert c.get("/portal", headers=auth(PHONES["clinic"])).status_code == 200
    assert c.get("/portal", headers=auth(PHONES["agency"])).status_code == 200
    assert c.get("/portal", headers=auth(PHONES["rina"])).status_code == 403
    set_status("suspended")
    r = c.get("/portal", headers=auth(PHONES["clinic"]))
    assert r.status_code == 403 and "not approved" in r.json()["detail"]
