"""Identifier hashing, phone encryption and session tokens (FR-REG-03, NFR-SEC-02)."""
import hashlib
import hmac
import re
from datetime import datetime, timedelta, timezone

import jwt
from cryptography.fernet import Fernet

from app.config import get_settings

_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def normalise_id(value: str) -> str:
    """NID/BRN: Bangla digits to Latin, keep digits only."""
    return re.sub(r"\D", "", value.translate(_BN_DIGITS))


def normalise_phone(value: str) -> str:
    """Return +8801XXXXXXXXX from local or international forms."""
    digits = re.sub(r"\D", "", value.translate(_BN_DIGITS))
    if digits.startswith("880"):
        digits = digits[3:]
    if digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"1[3-9]\d{8}", digits):
        raise ValueError("Not a valid Bangladeshi mobile number")
    return "+880" + digits


def hash_identifier(kind: str, value: str) -> str:
    """Salted SHA-256 of an NID or BRN. `kind` is part of the input so an NID never collides with a BRN."""
    salt = get_settings().id_hash_salt
    return hashlib.sha256(f"{salt}:{kind}:{normalise_id(value)}".encode()).hexdigest()


def phone_lookup_hash(phone: str) -> str:
    """Deterministic keyed hash so we can find an account by phone without storing the number in clear."""
    key = get_settings().phone_hmac_key.encode()
    return hmac.new(key, normalise_phone(phone).encode(), hashlib.sha256).hexdigest()


def _fernet() -> Fernet:
    key = get_settings().phone_fernet_key
    if not key:
        raise RuntimeError("PHONE_FERNET_KEY is not set; run scripts/gen_keys.py")
    return Fernet(key.encode())


def encrypt_phone(phone: str) -> str:
    return _fernet().encrypt(normalise_phone(phone).encode()).decode()


def decrypt_phone(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def mask_phone(phone: str) -> str:
    """+8801712345482 -> 017XX-XXX-482 (the format the clinic table already shows)."""
    local = "0" + phone.removeprefix("+880")
    return f"{local[:3]}XX-XXX-{local[-3:]}"


def hash_code(code: str) -> str:
    return hashlib.sha256((get_settings().jwt_secret + code).encode()).hexdigest()


def issue_token(account_id: str, role: str) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {"sub": account_id, "role": role, "iat": now, "exp": now + timedelta(hours=s.jwt_ttl_hours)}
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def read_token(token: str) -> dict:
    return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})
