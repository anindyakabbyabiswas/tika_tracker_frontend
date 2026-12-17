"""Print the demo-relevant facts from the seeded database (used after seeding and in tests)."""
from collections import Counter

from sqlalchemy import select

from app import clock
from app.db import SessionLocal
from app.models import Course, Dose, Person
from app.rules.engine import CourseInfo, GivenDose, Subject, compute_schedule


def statuses():
    with SessionLocal() as db:
        today = clock.today(db)
        out = {}
        for p in db.scalars(select(Person)):
            given = [GivenDose(d.vaccine_code, d.dose_no, d.date, product=d.product)
                     for d in db.scalars(select(Dose).where(Dose.person_id == p.id))]
            courses = [CourseInfo(c.type, c.start_date, c.active) for c in db.scalars(select(Course).where(Course.person_id == p.id))]
            out[p.tika_id] = (p, compute_schedule(Subject(p.dob, p.sex, p.pregnant), given, courses, today))
        return today, out


if __name__ == "__main__":
    today, out = statuses()
    print("today", today)
    for tid in ["TT-2048-0312", "TT-1082-4951", "TT-7701-6204", "TT-2017-0834", "TT-2012-7716", "TT-2026-1201"]:
        p, s = out[tid]
        n = s.next_open()
        print(f"{p.name_en:12} {s.overall:11} next={n.vaccine_code + ' ' + str(n.dose_no) + ' ' + n.status + ' ' + str(n.due_date) if n else '-'}")
    ward = [(p, s) for p, s in out.values() if p.clinic_id == "mugda-w7"]
    print("ward patients", len(ward), Counter(s.overall for _, s in ward))
