"""Review fixes: secrets validation, token claims, OTP lockout, clinic boundaries, audit of /me."""
import datetime as dt

import jwt
import pytest
from pydantic import ValidationError
from sqlalchemy import delete, select, update

from app.config import Settings, get_settings
from app.models import Account, AuditLog, Clinic, Consent, Otp, Person
from app.security import phone_lookup_hash
from seed.seed import PHONES
from tests.conftest import auth

RAFI = "TT-2017-0834"


def db():
    from app.db import SessionLocal
    return SessionLocal()


@pytest.mark.parametrize("bad", ["", "dev-only-jwt-change-me", "short"])
def test_empty_or_placeholder_secrets_stop_the_app(bad):
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None, jwt_secret=bad, id_hash_salt="x" * 20, phone_hmac_key="x" * 20,
                 phone_fernet_key="x" * 44)


def _bearer(claims: dict) -> dict:
    return {"Authorization": "Bearer " + jwt.encode(claims, get_settings().jwt_secret, algorithm="HS256")}


def test_expired_token_and_token_without_expiry_are_refused(client):
    with db() as s:
        acc = s.scalar(select(Account).where(Account.phone_hash == phone_lookup_hash(PHONES["rina"])))
    past = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    assert client.get("/me", headers=_bearer({"sub": str(acc.id), "exp": past})).status_code == 401
    assert client.get("/me", headers=_bearer({"sub": str(acc.id)})).status_code == 401


def test_otp_resend_is_rate_limited_and_does_not_reset_wrong_guesses(client, fresh_seed):
    phone = PHONES["karim"]
    assert client.post("/auth/otp", json={"phone": phone}).status_code == 200
    assert client.post("/auth/otp", json={"phone": phone}).status_code == 429
    for _ in range(5):
        assert client.post("/auth/verify", json={"phone": phone, "code": "000000"}).status_code == 400
    # Let the resend cool-down pass, then ask for a new code: the 5 wrong guesses still count.
    with db() as s:
        s.execute(update(Otp).where(Otp.phone_hash == phone_lookup_hash(phone))
                  .values(expires_at=Otp.expires_at - dt.timedelta(minutes=1)))
        s.commit()
    assert client.post("/auth/otp", json={"phone": phone}).status_code == 200
    assert client.post("/auth/verify", json={"phone": phone, "code": "123456"}).status_code == 400


def test_clinic_staff_from_another_clinic_cannot_read(client, fresh_seed):
    with db() as s:
        s.add(Clinic(id="other", name="Other clinic", ward="Ward 1", services=[]))
        s.flush()
        s.execute(update(Account).where(Account.phone_hash == phone_lookup_hash(PHONES["clinic"])).values(clinic_id="other"))
        s.commit()
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).status_code == 404


def test_clinic_without_any_consent_row_cannot_read(client, fresh_seed):
    with db() as s:
        rafi = s.scalar(select(Person).where(Person.tika_id == RAFI))
        s.execute(delete(Consent).where(Consent.person_id == rafi.id, Consent.scope == "clinic_share"))
        s.commit()
    assert client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).status_code == 404


def test_clinic_sees_alert_roles_but_not_relatives_names(client):
    p = client.get(f"/persons/{RAFI}", headers=auth(PHONES["clinic"])).json()
    assert [a["role"] for a in p["alert_recipients"]] == ["first", "escalation"]
    assert all(a["name_en"] is None and a["tika_id"] is None for a in p["alert_recipients"])


@pytest.mark.parametrize("role", ["agency", "admin", "clinic"])
def test_family_list_is_family_only(client, role):
    assert client.get("/me/family", headers=auth(PHONES[role])).status_code == 403


def test_me_is_audited(client):
    client.get("/me", headers=auth(PHONES["rina"]))
    with db() as s:
        row = s.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    assert (row.action, row.target) == ("me.read", "TT-2048-0312")


def test_audit_log_cannot_be_truncated(client):
    from sqlalchemy import text
    with db() as s, pytest.raises(Exception, match="append-only"):
        s.execute(text("truncate tika.audit_log"))


def test_otp_insert_race_returns_429_not_500(client, monkeypatch):
    """Two first-time OTP requests racing: the loser gets the resend 429, never a 500."""
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    def boom(self, *a, **k):
        raise IntegrityError("insert", {}, Exception("otp_pkey"))

    monkeypatch.setattr(Session, "commit", boom)
    r = client.post("/auth/otp", json={"phone": "01700009999"})
    assert r.status_code == 429
