"""Database engine and session. Works with the Supabase session pooler or any Postgres 16+ with pgvector."""
from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

_engine = None
_Session: sessionmaker | None = None


def engine():
    global _engine, _Session
    if _engine is None:
        url = get_settings().database_url
        local = any(h in url for h in ("localhost", "127.0.0.1", "@/", "///"))
        _engine = create_engine(
            url,
            pool_pre_ping=False,
            pool_size=5,
            max_overflow=5,
            pool_recycle=300,
            connect_args={
                # Supabase poolers do not support server-side prepared statements reliably.
                "prepare_threshold": None,
                "connect_timeout": 10,
                "sslmode": "prefer" if local else "require",
            },
        )

        @event.listens_for(_engine, "connect")
        def _search_path(dbapi_conn, _):
            with dbapi_conn.cursor() as cur:
                cur.execute("set search_path = tika, extensions, public")
            dbapi_conn.commit()

        _Session = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def reset_engine() -> None:
    """Used by tests to point at a different database."""
    global _engine, _Session
    if _engine is not None:
        _engine.dispose()
    _engine, _Session = None, None
    from app import clock
    clock.clear_cache()


def SessionLocal() -> Session:
    engine()
    assert _Session is not None
    return _Session()


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
