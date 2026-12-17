"""Builds schedules from the database with the rules engine (FR-SCH-01). Loads doses and courses for many
people in two queries, so family and clinic lists do not run one query per person."""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Course, Dose, Person
from app.rules.engine import CourseInfo, GivenDose, Schedule, ScheduledDose, Subject, compute_schedule, load_rules
from app.schemas.common import LocalisedName
from app.schemas.schedule import GivenDoseOut, NextDoseOut, ScheduleItemOut

_PERSON_STATUS = {"up_to_date": "up_to_date", "due_soon": "due_soon", "due": "due", "overdue": "overdue"}


def vaccine_name(code: str) -> LocalisedName:
    v = load_rules()["vaccines"].get(code)
    return LocalisedName(en=v["en"], bn=v["bn"]) if v else LocalisedName(en=code, bn=code)


def schedules_for(db: Session, people: list[Person], today: date) -> dict[uuid.UUID, Schedule]:
    ids = [p.id for p in people]
    if not ids:
        return {}
    doses: dict[uuid.UUID, list[GivenDose]] = defaultdict(list)
    for d in db.scalars(select(Dose).where(Dose.person_id.in_(ids))):
        doses[d.person_id].append(GivenDose(d.vaccine_code, d.dose_no, d.date, d.place, d.source, d.product))
    courses: dict[uuid.UUID, list[CourseInfo]] = defaultdict(list)
    for c in db.scalars(select(Course).where(Course.person_id.in_(ids))):
        courses[c.person_id].append(CourseInfo(c.type, c.start_date, c.active))
    return {p.id: compute_schedule(Subject(p.dob, p.sex, p.pregnant), doses[p.id], courses[p.id], today) for p in people}


def item_out(d: ScheduledDose) -> ScheduleItemOut:
    g = d.given
    return ScheduleItemOut(
        vaccine_code=d.vaccine_code, vaccine=vaccine_name(d.vaccine_code), dose_no=d.dose_no, label=d.label,
        due_date=d.due_date, status=d.status, days_overdue=d.days_overdue,
        given=GivenDoseOut(date=g.date, place=g.place, source=g.source, product=g.product) if g else None)


def history_out(g: GivenDose) -> ScheduleItemOut:
    """A recorded dose that no current rule covers (for example adult Td for a man): shown as given."""
    return ScheduleItemOut(vaccine_code=g.vaccine_code, vaccine=vaccine_name(g.vaccine_code), dose_no=g.dose_no,
                           label=f"Dose {g.dose_no}", due_date=None, status="given",
                           given=GivenDoseOut(date=g.date, place=g.place, source=g.source, product=g.product))


def items_out(s: Schedule) -> list[ScheduleItemOut]:
    """Timeline order: given doses by date, then open doses by due date."""
    items = [item_out(d) for d in s.doses] + [history_out(g) for g in s.history]
    return sorted(items, key=lambda i: (i.given.date if i.given else (i.due_date or date.max), i.vaccine_code, i.dose_no))


def next_out(s: Schedule) -> NextDoseOut | None:
    n = s.next_open()
    if n is None or n.due_date is None:
        return None
    return NextDoseOut(vaccine_code=n.vaccine_code, vaccine=vaccine_name(n.vaccine_code), dose_no=n.dose_no,
                       label=n.label, due_date=n.due_date, status=n.status)


def person_status(s: Schedule) -> str:
    return _PERSON_STATUS[s.overall]
