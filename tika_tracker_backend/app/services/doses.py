"""Save doses (FR-OCR-03, FR-CLN-02). A clinic-confirmed dose is never overwritten by a scanned or self-reported
one; a clinic confirmation does replace a scanned or self-reported dose. Course vaccines (rabies PEP, travel) are
attached to the person's current course so the schedule counts them."""
from __future__ import annotations

from datetime import date
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.models import Course, Dose, Person
from app.rules.engine import load_rules


@lru_cache
def vaccine_limits() -> dict[str, int]:
    """Highest dose number per vaccine code; recurring vaccines (flu) allow one per year for 60 years."""
    out: dict[str, int] = {}
    for s in load_rules()["series"]:
        n = 60 if s.get("recurring_days") else len(s["doses"])
        out[s["vaccine"]] = max(out.get(s["vaccine"], 0), n)
    return out


@lru_cache
def course_types() -> dict[str, str]:
    return {s["vaccine"]: s["course"] for s in load_rules()["series"] if s.get("applies", {}).get("requires_course")}


def _course_for(db: Session, person: Person, code: str, on: date) -> Course | None:
    ctype = course_types().get(code)
    if ctype is None:
        return None
    return db.scalar(select(Course).where(Course.person_id == person.id, Course.type == ctype, Course.start_date <= on)
                     .order_by(Course.start_date.desc()).limit(1))


def save_doses(db: Session, person: Person, doses: list, source: str, confirmed_by=None) -> list[tuple[str, int, str]]:
    limits, today = vaccine_limits(), clock.today(db)
    for d in doses:
        if d.vaccine_code not in limits:
            raise HTTPException(422, f"Unknown vaccine: pick one from the list ({d.vaccine_code})")
        if d.dose_no > limits[d.vaccine_code]:
            raise HTTPException(422, f"{d.vaccine_code} has no dose {d.dose_no}")
        if d.date > today or d.date < person.dob:
            raise HTTPException(422, "A dose date must be between the date of birth and today")
    results = []
    for d in doses:
        course = _course_for(db, person, d.vaccine_code, d.date)
        cid = course.id if course else None
        existing = db.scalar(select(Dose).where(Dose.person_id == person.id, Dose.vaccine_code == d.vaccine_code,
                                                Dose.dose_no == d.dose_no,
                                                Dose.course_id == cid if cid else Dose.course_id.is_(None)))
        if existing is None:
            db.add(Dose(person_id=person.id, vaccine_code=d.vaccine_code, dose_no=d.dose_no, date=d.date, place=d.place,
                        source=source, course_id=cid, confirmed_by=confirmed_by))
            outcome = "saved"
        elif existing.source == "clinic" and source != "clinic":
            outcome = "kept_clinic"  # never overwrite a clinic-confirmed dose
        elif (existing.date, existing.place, existing.source) == (d.date, d.place, source):
            outcome = "unchanged"
        else:
            existing.date, existing.place, existing.source = d.date, d.place, source
            if confirmed_by is not None:
                existing.confirmed_by = confirmed_by
            outcome = "updated"
        results.append((d.vaccine_code, d.dose_no, outcome))
    return results
