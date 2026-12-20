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
from app.models import Course, Dose, Person, Vaccine
from app.rules.engine import load_rules


@lru_cache
def vaccine_doses() -> dict[str, set[int]]:
    """The dose numbers the rules file lists per vaccine code (OPV has a birth dose 0); recurring vaccines (flu)
    allow dose 1 to 60, one per year."""
    out: dict[str, set[int]] = {}
    for s in load_rules()["series"]:
        nos = set(range(1, 61)) if s.get("recurring_days") else {d["no"] for d in s["doses"]}
        out.setdefault(s["vaccine"], set()).update(nos)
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
    allowed, today = vaccine_doses(), clock.today(db)
    # A clinic may also record any active catalogue vaccine outside the national schedule (a travel or private
    # vaccine): dose numbers 1-20, not checked against a schedule because there is none. Families stay on the schedule.
    extra = set()
    if source == "clinic":
        codes = {d.vaccine_code for d in doses} - set(allowed)
        if codes:
            extra = set(db.scalars(select(Vaccine.code).where(Vaccine.code.in_(codes), Vaccine.active.is_(True))))
    for d in doses:
        if d.vaccine_code in extra:
            if not 1 <= d.dose_no <= 20:
                raise HTTPException(422, f"{d.vaccine_code}: dose number must be 1 to 20")
            continue
        if d.vaccine_code not in allowed:
            raise HTTPException(422, f"Unknown vaccine: pick one from the list ({d.vaccine_code})")
        if d.dose_no not in allowed[d.vaccine_code]:
            raise HTTPException(422, f"{d.vaccine_code} has no dose {d.dose_no}")
    for d in doses:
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
                        source=source, course_id=cid, confirmed_by=confirmed_by,
                        verification="verified" if source == "clinic" else "self_reported"))
            outcome = "saved"
        elif existing.source == "clinic" and source != "clinic":
            outcome = "kept_clinic"  # never overwrite a clinic-confirmed dose
        elif (existing.date, existing.place, existing.source) == (d.date, d.place, source):
            outcome = "unchanged"
        else:
            existing.date, existing.place, existing.source = d.date, d.place, source
            existing.verification = "verified" if source == "clinic" else "self_reported"
            if confirmed_by is not None:
                existing.confirmed_by = confirmed_by
            outcome = "updated"
        results.append((d.vaccine_code, d.dose_no, outcome))
    return results
