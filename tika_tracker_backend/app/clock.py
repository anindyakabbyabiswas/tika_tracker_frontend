"""Demo clock. Real time plus an offset stored in the database, so the rabies
"fast-forward to a missed dose" step (UC-3) survives restarts and works across workers."""
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import AppSetting

DHAKA = ZoneInfo("Asia/Dhaka")
_KEY = "clock_offset_minutes"
_CACHE_TTL_S = 3.0
_cached_offset: tuple[float, int] | None = None


def clear_cache() -> None:
    global _cached_offset
    _cached_offset = None


def offset_minutes(db: Session) -> int:
    """Read once per session (and cached briefly across requests for remote DBs)."""
    global _cached_offset
    if _KEY not in db.info:
        from app.config import get_settings
        s = get_settings()
        if not s.demo_mode:
            db.info[_KEY] = 0
        else:
            is_local = any(h in s.database_url for h in ("localhost", "127.0.0.1", "@/", "///"))
            now_m = time.monotonic()
            if not is_local and _cached_offset is not None and (now_m - _cached_offset[0]) < _CACHE_TTL_S:
                db.info[_KEY] = _cached_offset[1]
            else:
                row = db.get(AppSetting, _KEY)
                val = int(row.value) if row else 0
                db.info[_KEY] = val
                if not is_local:
                    _cached_offset = (now_m, val)
    return db.info[_KEY]


def now(db: Session) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=offset_minutes(db))


def today(db: Session) -> date:
    return now(db).astimezone(DHAKA).date()


def advance(db: Session, minutes: int) -> datetime:
    global _cached_offset
    row = db.get(AppSetting, _KEY)
    total = (int(row.value) if row else 0) + minutes
    if row:
        row.value = str(total)
    else:
        db.add(AppSetting(key=_KEY, value=str(total)))
    db.flush()
    db.info[_KEY] = total
    _cached_offset = (time.monotonic(), total)
    return now(db)


def reset(db: Session) -> None:
    global _cached_offset
    row = db.get(AppSetting, _KEY)
    if row:
        db.delete(row)
    db.flush()
    db.info[_KEY] = 0
    _cached_offset = (time.monotonic(), 0)
