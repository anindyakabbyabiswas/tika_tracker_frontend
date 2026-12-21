"""Clinic sessions, free slots and double-booking protection (SRS 3.15, FR-CVM-04, FR-APT-01, FR-MYV-06).

A session is a vaccination day (one date, or every week on one weekday) with opening hours, a slot length and a
capacity (people per slot), optionally for one vaccine only. Free slots are computed from the sessions minus the
booked appointments; nothing is stored per slot. Times are Dhaka local time and are compared as instants.
Booking never reserves stock (the clinic confirms on the day)."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import clock
from app.models import Appointment, ClinicSession

HORIZON_DAYS = 14


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime
    capacity: int
    booked: int

    @property
    def free(self) -> int:
        return self.capacity - self.booked


def as_time(v) -> time:
    return v if isinstance(v, time) else time.fromisoformat(str(v))


def slots_for_clinics(db: Session, clinic_ids: list[str], vaccine_code: str, now: datetime,
                      days: int = HORIZON_DAYS) -> dict[str, list[Slot]]:
    """Free-or-full slots from now to `days` ahead, per clinic, for one vaccine. Two queries however many clinics.

    A slot's capacity is the sum over the sessions that produce it for this vaccine. A booking counts against it when
    the slot came from a general session (any vaccine) or the booking is for this same vaccine, so a vaccine-only
    session is never used up by bookings for other vaccines."""
    out: dict[str, list[Slot]] = {c: [] for c in clinic_ids}
    if not clinic_ids:
        return out
    sessions = db.scalars(select(ClinicSession).where(
        ClinicSession.clinic_id.in_(clinic_ids), ClinicSession.active.is_(True),
        (ClinicSession.vaccine_code.is_(None)) | (ClinicSession.vaccine_code == vaccine_code))).all()
    if not sessions:
        return out
    first = now.astimezone(clock.DHAKA).date()
    last = first + timedelta(days=days)
    window_start = datetime.combine(first, time.min, tzinfo=clock.DHAKA)
    window_end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=clock.DHAKA)
    taken: dict[tuple[str, datetime], list[str]] = defaultdict(list)
    for a in db.scalars(select(Appointment).where(Appointment.clinic_id.in_(clinic_ids), Appointment.status == "booked",
                                                  Appointment.slot_start >= window_start, Appointment.slot_start < window_end)):
        taken[(a.clinic_id, a.slot_start)].append(a.vaccine_code)

    by_clinic: dict[str, list[ClinicSession]] = defaultdict(list)
    for s in sessions:
        by_clinic[s.clinic_id].append(s)
    for clinic_id, rows in by_clinic.items():
        cap: dict[datetime, int] = defaultdict(int)
        general: dict[datetime, bool] = defaultdict(bool)
        ends: dict[datetime, datetime] = {}
        for offset in range(days + 1):
            day: date = first + timedelta(days=offset)
            for s in rows:
                if not ((s.date is not None and s.date == day) or (s.weekday is not None and s.weekday == day.weekday())):
                    continue
                t = datetime.combine(day, as_time(s.opens), tzinfo=clock.DHAKA)
                closes = datetime.combine(day, as_time(s.closes), tzinfo=clock.DHAKA)
                step = timedelta(minutes=s.slot_minutes)
                while t + step <= closes:
                    cap[t] += s.capacity
                    general[t] = general[t] or s.vaccine_code is None
                    ends[t] = t + step
                    t += step
        for start in sorted(cap):
            if start <= now:
                continue
            used = sum(1 for code in taken.get((clinic_id, start), []) if general[start] or code == vaccine_code)
            out[clinic_id].append(Slot(start, ends[start], cap[start], used))
    return out


def free_slots(db: Session, clinic_id: str, vaccine_code: str, now: datetime, days: int = HORIZON_DAYS) -> list[Slot]:
    return slots_for_clinics(db, [clinic_id], vaccine_code, now, days)[clinic_id]


def lock_slot(db: Session, clinic_id: str, start: datetime) -> None:
    """Serialise bookings of the same slot until the transaction ends, so two people cannot take the last place."""
    db.execute(text("select pg_advisory_xact_lock(hashtext(:k))"), {"k": f"appt|{clinic_id}|{start.isoformat()}"})
