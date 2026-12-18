"""Identifier hashing, phone encryption and session tokens (FR-REG-03, NFR-SEC-02)."""
import base64
import hashlib
import hmac
import os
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


def password_version(changed_at: datetime | None) -> int:
    """FR-ACC-07: tokens carry this; a password change moves it, so every older token stops matching."""
    if changed_at is None:
        return 0
    return (changed_at - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(microseconds=1)   # exact, no float


def issue_token(account_id: str, role: str, pv: int = 0) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {"sub": account_id, "role": role, "pv": pv, "iat": now, "exp": now + timedelta(hours=s.jwt_ttl_hours)}
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def read_token(token: str) -> dict:
    return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})


# ---------- passwords (SRS 3.13, NFR-SEC-06) ----------
# scrypt from the standard library: salted, memory-hard, no extra dependency. Stored as
# "scrypt$n$r$p$<salt b64>$<hash b64>" so the cost can be raised later without breaking old hashes.
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P, _SCRYPT_LEN = 2 ** 14, 8, 1, 32


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_LEN)
    return "$".join(["scrypt", str(_SCRYPT_N), str(_SCRYPT_R), str(_SCRYPT_P),
                     base64.b64encode(salt).decode(), base64.b64encode(dk).decode()])


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        # Same work as a real check, so a missing account or password is not faster to detect.
        hashlib.scrypt(password.encode(), salt=b"0" * 16, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_LEN)
        return False
    try:
        algo, n, r, p, salt, dk = stored.split("$")
        if algo != "scrypt":
            return False
        want = base64.b64decode(dk)
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=len(want))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, want)


def password_problem(password: str, phone: str | None = None) -> str | None:
    """FR-ACC-01: at least 8 characters, not only digits, not the phone number. Returns the problem or None."""
    if len(password) < 8:
        return "Use at least 8 characters"
    if len(password) > 128:
        return "Use at most 128 characters"
    if password.isdigit():
        return "Use letters as well as numbers"
    if phone:
        digits = "".join(c for c in phone if c.isdigit())
        if digits and digits[-10:] in "".join(c for c in password if c.isdigit()):
            return "Do not use your phone number as the password"
    return None
