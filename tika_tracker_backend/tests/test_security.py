"""FR-REG-03 / NFR-SEC-02: identifiers hashed with a salt, phones encrypted, lookups deterministic."""
import pytest
from cryptography.fernet import Fernet

from app.config import get_settings
from app.security import (decrypt_phone, encrypt_phone, hash_identifier, mask_phone, normalise_phone,
                          phone_lookup_hash)


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "phone_fernet_key", Fernet.generate_key().decode())
    monkeypatch.setattr(s, "id_hash_salt", "test-salt")


def test_nid_hash_is_salted_and_normalises_bangla_digits():
    h = hash_identifier("nid", "১২৩ ৪৫৬ ৭৮৯০")
    assert h == hash_identifier("nid", "1234567890")
    assert "1234567890" not in h and len(h) == 64
    assert h != hash_identifier("brn", "1234567890")


def test_salt_changes_hash(monkeypatch):
    before = hash_identifier("nid", "1234567890")
    monkeypatch.setattr(get_settings(), "id_hash_salt", "other")
    assert hash_identifier("nid", "1234567890") != before


def test_phone_forms_normalise_and_round_trip():
    assert normalise_phone("01712-345482") == normalise_phone("+8801712345482") == "+8801712345482"
    token = encrypt_phone("01712345482")
    assert "1712345482" not in token
    assert decrypt_phone(token) == "+8801712345482"
    assert phone_lookup_hash("01712345482") == phone_lookup_hash("+880 1712 345482")


def test_mask_phone_matches_clinic_table_format():
    assert mask_phone("+8801712345482") == "017XX-XXX-482"


def test_invalid_phone_rejected():
    with pytest.raises(ValueError):
        normalise_phone("12345")
