"""Test setup. API tests run against a throwaway local Postgres + pgvector database built from the same
migration files as Supabase, and seeded with the demo data. Environment is set before the app is imported,
so tests never touch the cloud database."""
import os

from cryptography.fernet import Fernet

TEST_DB = os.environ.get("TIKA_TEST_DB", "tika_test")
TEST_PORT = os.environ.get("TIKA_TEST_PORT", "5433")
os.environ["DATABASE_URL"] = f"postgresql+psycopg://localhost:{TEST_PORT}/{TEST_DB}"
os.environ.update({"ID_HASH_SALT": "test-salt-0123456789", "PHONE_HMAC_KEY": "test-hmac-0123456789", "JWT_SECRET": "test-jwt-0123456789abcdef",
                   "PHONE_FERNET_KEY": Fernet.generate_key().decode(), "DEMO_MODE": "true",
                   "RUN_SCHEDULER": "false", "REMINDER_HOURS": "0-24", "SMS_PROVIDER": "log", "GEMINI_API_KEY": "", "OPENROUTER_API_KEY": ""})

from pathlib import Path  # noqa: E402

import psycopg  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

MIGRATIONS = sorted((Path(__file__).parents[1] / "supabase" / "migrations").glob("*.sql"))


def _rebuild_database() -> None:
    with psycopg.connect(f"postgresql://localhost:{TEST_PORT}/postgres", autocommit=True) as conn:
        conn.execute(f'drop database if exists "{TEST_DB}" with (force)')
        conn.execute(f'create database "{TEST_DB}"')
    with psycopg.connect(f"postgresql://localhost:{TEST_PORT}/{TEST_DB}", autocommit=True) as conn:
        for m in MIGRATIONS:
            conn.execute(m.read_text())


def reseed() -> None:
    from app.db import SessionLocal
    from seed.seed import seed
    with SessionLocal() as db:
        seed(db)


@pytest.fixture(scope="session", autouse=True)
def database():
    from app.config import get_settings
    from app.db import reset_engine
    get_settings.cache_clear()
    reset_engine()
    _rebuild_database()
    reseed()
    yield


@pytest.fixture
def fresh_seed():
    """For tests that change data: they get a clean seed, and leave one behind."""
    reseed()
    yield
    reseed()


@pytest.fixture(scope="session")
def client(database):
    from app.main import app
    with TestClient(app) as c:
        yield c


def token_for(phone: str) -> str:
    from app.db import SessionLocal
    from app.models import Account
    from app.security import issue_token, password_version, phone_lookup_hash
    with SessionLocal() as db:
        acc = db.scalar(select(Account).where(Account.phone_hash == phone_lookup_hash(phone)))
        return issue_token(str(acc.id), acc.role, password_version(acc.password_changed_at))


def auth(phone: str) -> dict:
    return {"Authorization": f"Bearer {token_for(phone)}"}
