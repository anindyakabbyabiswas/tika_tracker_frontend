"""Rabies mode (FR-RAB-01/02): nearest facilities and starting a PEP course. Reminders and escalation for the course
come from the reminder job (app/services/reminders.py)."""
from __future__ import annotations

import math
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_role
from app.models import Clinic, Course
from app.rules.engine import load_rules
from app.schemas.rabies import FacilityOut, PepCourseOut, StartPepIn
from app.services.records import load_person
from app.services.schedule import item_out, schedules_for

router = APIRouter(tags=["rabies"])
MUGDA = (23.7311, 90.4296)  # default location for the demo (no device location is stored)
COURSE_DAYS = 28


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    (la1, lo1), (la2, lo2) = map(lambda p: (math.radians(p[0]), math.radians(p[1])), (a, b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return round(6371 * 2 * math.asin(math.sqrt(h)), 1)


def _facility(c: Clinic, at=MUGDA) -> FacilityOut:
    return FacilityOut(id=c.id, name=c.name, ward=c.ward, services=c.services, hours=c.hours, phone=c.phone,
                       distance_km=_km(at, (c.lat, c.lng)) if c.lat is not None else None)


@router.get("/facilities", response_model=list[FacilityOut])
def facilities(service: str = Query("rabies", pattern="^[a-z_]{2,20}$"), lat: float | None = Query(None, ge=-90, le=90),
               lng: float | None = Query(None, ge=-180, le=180), _: Actor = Depends(require_role("family", "clinic")),
               db: Session = Depends(get_db)):
    """Nearest first. The location is used for this answer only and never stored."""
    at = (lat, lng) if lat is not None and lng is not None else MUGDA
    rows = [_facility(c, at) for c in db.scalars(select(Clinic).where(Clinic.services.any(service)))]
    return sorted(rows, key=lambda f: f.distance_km if f.distance_km is not None else 1e9)


@router.post("/rabies/start", response_model=PepCourseOut)
def start_pep(body: StartPepIn, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    """Starts the post-exposure course (day 0 = the bite day). A course already running is returned, not duplicated."""
    person, _ = load_person(db, actor, body.tika_id, "rabies.start", need_manage=True)
    today = clock.today(db)
    start = body.bite_date or today
    if not today - timedelta(days=COURSE_DAYS) <= start <= today:
        raise HTTPException(422, "The bite date must be within the last 4 weeks and not in the future")
    facility = db.get(Clinic, body.facility_id) if body.facility_id else None
    if body.facility_id and (facility is None or "rabies" not in facility.services):
        raise HTTPException(422, "That facility does not give rabies vaccine")
    running = db.scalar(select(Course).where(Course.person_id == person.id, Course.type == "rabies_pep", Course.active,
                                             Course.start_date >= today - timedelta(days=COURSE_DAYS))
                        .order_by(Course.start_date.desc()).limit(1))
    created = running is None
    if created:
        running = Course(person_id=person.id, type="rabies_pep", start_date=start, rules_version=load_rules()["version"],
                         facility_id=facility.id if facility else None)
        db.add(running)
        db.flush()
        audit(db, actor.label, "rabies.course_start", person.tika_id, actor.ip)
    s = schedules_for(db, [person], today)[person.id]
    fac = db.get(Clinic, running.facility_id) if running.facility_id else None
    out = PepCourseOut(tika_id=person.tika_id, start_date=running.start_date, facility=_facility(fac) if fac else None,
                       doses=[item_out(d) for d in s.doses if d.vaccine_code == "RABIES"], created=created)
    db.commit()
    return out
