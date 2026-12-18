"""Deterministic schedule engine (FR-SCH-01, FR-SCH-02, FR-SCH-04).

Schedules come only from the versioned rules file, never from an LLM. Pure functions: no database access,
so every rule case is unit-tested in tests/test_engine.py.

Statuses (FR-SCH-04, plus "upcoming" for doses more than a week away):
  given     a dose is recorded
  upcoming  due date more than 7 days away, or an earlier dose in the series is still open
  due_soon  due within the next 7 days
  due       due date reached and still inside the series' due window
  overdue   past the due window, and the dose can still be given
  missed    the catch-up age or delay limit has passed; it can no longer be given
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

RULES_PATH = Path(__file__).with_name("schedule.v1.json")
DUE_SOON_DAYS = 7


@lru_cache
def load_rules(path: str | None = None) -> dict:
    return json.loads(Path(path or RULES_PATH).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class GivenDose:
    vaccine_code: str
    dose_no: int
    date: date
    place: str | None = None
    source: str = "clinic"
    product: str | None = None
    course_id: str | None = None  # set for doses given as part of a course (rabies PEP, travel)


@dataclass(frozen=True)
class CourseInfo:
    type: str
    start_date: date
    active: bool = True
    id: str | None = None


@dataclass(frozen=True)
class Subject:
    dob: date
    sex: str
    pregnant: bool = False


@dataclass
class ScheduledDose:
    series_id: str
    vaccine_code: str
    dose_no: int
    label: str
    due_date: date | None
    status: str
    given: GivenDose | None = None
    days_overdue: int = 0
    escalate_after_hours: int = 24
    due_window_days: int = 0
    source_rule: str = ""

    @property
    def actionable(self) -> bool:
        return self.status in ("due", "overdue", "due_soon")


@dataclass
class Schedule:
    rules_version: str
    today: date = date.min
    doses: list[ScheduledDose] = field(default_factory=list)
    history: list[GivenDose] = field(default_factory=list)  # given doses with no matching rule (for example adult Td for men)

    @property
    def overall(self) -> str:
        """Person-level status for the family tree: overdue > due > due_soon > up_to_date. Missed doses
        cannot be acted on any more, so they show in the timeline but do not drive the person's colour."""
        statuses = {d.status for d in self.doses}
        for s in ("overdue", "due", "due_soon"):
            if s in statuses:
                return s
        return "up_to_date"

    def next_open(self) -> ScheduledDose | None:
        open_ = [d for d in self.doses if d.due_date and (d.status in ("overdue", "due", "due_soon")
                 or (d.status == "upcoming" and d.due_date >= self.today))]
        rank = {"overdue": 0, "due": 1, "due_soon": 2, "upcoming": 3}
        return min(open_, key=lambda d: (rank[d.status], d.due_date), default=None)


def _age_days(dob: date, on: date) -> int:
    return (on - dob).days


def _applies(series: dict, subject: Subject, courses: list[CourseInfo], today: date, has_doses: bool) -> bool:
    rule = series.get("applies", {})
    if rule.get("requires_course"):
        # Course doses only make sense against a course: without one they are shown as history.
        return any(c.type == series["course"] for c in courses)
    if "sex" in rule and subject.sex != rule["sex"]:
        return False  # any recorded doses still show, as history
    if "pregnant" in rule and subject.pregnant != rule["pregnant"]:
        return False
    age = _age_days(subject.dob, today)
    if age < 0:
        return False
    # Before the minimum age a series is shown as upcoming only if it starts within a year.
    if "min_age_days" in rule and age < rule["min_age_days"] - 365:
        return False
    # Past the catch-up age with nothing recorded: the series no longer concerns this person.
    if "max_age_days" in rule and age > rule["max_age_days"] and not has_doses:
        return False
    return True


def _in_course(g: GivenDose, course: CourseInfo) -> bool:
    if course.id is not None and g.course_id is not None:
        return g.course_id == course.id
    return g.date >= course.start_date


def _status(due: date, today: date, window: int, can_still_give: bool) -> str:
    if today < due - timedelta(days=DUE_SOON_DAYS):
        return "upcoming"
    if today < due:
        return "due_soon"
    if today <= due + timedelta(days=window):
        return "due"
    return "overdue" if can_still_give else "missed"


def compute_schedule(subject: Subject, given: list[GivenDose], courses: list[CourseInfo], today: date,
                     rules: dict | None = None) -> Schedule:
    rules = rules or load_rules()
    used: set[int] = set()  # indexes into `given` that a series consumed
    out = Schedule(rules_version=rules["version"], today=today)

    for series in rules["series"]:
        code = series["vaccine"]
        course = None
        if series.get("applies", {}).get("requires_course"):
            matching = sorted((c for c in courses if c.type == series["course"]), key=lambda c: c.start_date)
            course = matching[-1] if matching else None
        # A course series only counts doses from the current course; earlier courses stay as history.
        candidates = [(i, g) for i, g in enumerate(given) if g.vaccine_code == code and i not in used
                      and (course is None or _in_course(g, course))]
        if not _applies(series, subject, courses, today, bool(candidates)):
            continue
        window = series.get("due_window_days", 0)
        esc = series.get("escalate_after_hours", 24)
        max_age = series.get("applies", {}).get("max_age_days")

        if "recurring_days" in series:
            out.doses.append(_recurring(series, subject, [g for _, g in candidates], today, window, esc))
            used.update(i for i, _ in candidates)
            continue

        by_no = {g.dose_no: (i, g) for i, g in candidates}
        prev_date: date | None = None
        blocked = False
        block_status = "upcoming"
        for d in series["doses"]:
            hit = by_no.get(d["no"])
            g = hit[1] if hit else None
            if course is not None and "course_day" in d:
                due = course.start_date + timedelta(days=d["course_day"])
            else:
                due = subject.dob + timedelta(days=d.get("min_age_days", 0))
            if prev_date and "min_interval_days" in d:
                due = max(due, prev_date + timedelta(days=d["min_interval_days"]))
            item = ScheduledDose(series["id"], code, d["no"], d["label"], due, "upcoming",
                                 escalate_after_hours=esc, due_window_days=window, source_rule=series["source"])
            if g:
                item.status, item.given = "given", g
                used.add(hit[0])
                prev_date = g.date
            elif blocked:
                # Later doses follow the open one: projected if it can still be given, missed if it cannot.
                item.status = block_status
                if block_status == "missed":
                    item.days_overdue = max((today - due).days, 0)
                prev_date = due
            else:
                if course is not None and "course_day" in d:
                    can_give = today <= due + timedelta(days=series.get("max_delay_days", 3650))
                else:
                    can_give = max_age is None or _age_days(subject.dob, today) <= max_age
                item.status = _status(due, today, window, can_give)
                if item.status in ("overdue", "missed"):
                    item.days_overdue = (today - due).days
                blocked = True
                block_status = "missed" if item.status == "missed" else "upcoming"
                prev_date = due
            out.doses.append(item)

    out.history = [g for i, g in enumerate(given) if i not in used]
    return out


def _recurring(series: dict, subject: Subject, series_given: list[GivenDose], today: date, window: int, esc: int) -> ScheduledDose:
    last = max(series_given, key=lambda g: g.date, default=None)
    first_due = subject.dob + timedelta(days=series["doses"][0].get("min_age_days", 0))
    due = max(first_due, last.date + timedelta(days=series["recurring_days"])) if last else first_due
    item = ScheduledDose(series["id"], series["vaccine"], (last.dose_no + 1) if last else 1, series["doses"][0]["label"],
                         due, _status(due, today, window, True), escalate_after_hours=esc, due_window_days=window,
                         source_rule=series["source"])
    if item.status == "overdue":
        item.days_overdue = (today - due).days
    return item


# ----------------------------- Hajj / Umrah check -----------------------------
# Same logic as checkHajj() in the Round 1 frontend (src/screens/Partners.tsx), now on the server.

@dataclass
class HajjCheck:
    ok: bool
    code: str  # ready | missing | expired | late
    deadline: date
    given: date | None = None
    product: str | None = None
    valid_until: date | None = None


def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 Feb
        return d.replace(year=d.year + years, day=28)


def check_hajj(given: list[GivenDose], departs: date, rules: dict | None = None) -> HajjCheck:
    cfg = (rules or load_rules())["hajj"]
    deadline = departs - timedelta(days=cfg["min_days_before_arrival"])
    acwy = [g for g in given if g.vaccine_code == cfg["vaccine"]]
    if not acwy:
        return HajjCheck(False, "missing", deadline)
    last = max(acwy, key=lambda g: g.date)
    product = last.product or "conjugate"
    valid_until = _add_years(last.date, cfg["valid_years"].get(product, 3))
    if valid_until < departs:
        return HajjCheck(False, "expired", deadline, last.date, product, valid_until)
    if last.date > deadline:
        return HajjCheck(False, "late", deadline, last.date, product, valid_until)
    return HajjCheck(True, "ready", deadline, last.date, product, valid_until)
