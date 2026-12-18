"""Demo clock. Real time plus an offset stored in the database, so the rabies
"fast-forward to a missed dose" step (UC-3) survives restarts and works across workers."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import AppSetting

DHAKA = ZoneInfo("Asia/Dhaka")
_KEY = "clock_offset_minutes"


def offset_minutes(db: Session) -> int:
    """Read once per session (one request): several services ask for the time while handling it."""
    if _KEY not in db.info:
        from app.config import get_settings
        row = db.get(AppSetting, _KEY) if get_settings().demo_mode else None  # outside demo mode: real time only
        db.info[_KEY] = int(row.value) if row else 0
    return db.info[_KEY]


def now(db: Session) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=offset_minutes(db))


def today(db: Session) -> date:
    return now(db).astimezone(DHAKA).date()


def advance(db: Session, minutes: int) -> datetime:
    row = db.get(AppSetting, _KEY)
    total = (int(row.value) if row else 0) + minutes
    if row:
        row.value = str(total)
    else:
        db.add(AppSetting(key=_KEY, value=str(total)))
    db.flush()
    db.info[_KEY] = total
    return now(db)


def reset(db: Session) -> None:
    row = db.get(AppSetting, _KEY)
    if row:
        db.delete(row)
    db.flush()
    db.info[_KEY] = 0
