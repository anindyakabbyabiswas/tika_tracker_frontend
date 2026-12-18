"""Employer portal (FR-ORG-01/03, FR-REC-02). Every route needs an employer account of an approved organisation.
HR keeps its employee list; for an employee who accepted the sharing request it sees the overall vaccine status and
the next due vaccine from the rules engine, never dose history (SRS 3.14)."""
from __future__ import annotations

import uuid
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_org_approved
from app.models import OrgMember, Organization, Person
from app.schemas.roster import (DepartmentOut, EmployeeEditIn, EmployeeIn, EmployeeRowOut, EmployeesOut, OrgInfoOut)
from app.services.rosters import add_member, masked, member_of, my_org, remove_member, sharing_states
from app.services.schedule import next_out, schedules_for

router = APIRouter(tags=["employer"])
staff = require_org_approved("employer")


def _mine(db: Session, actor: Actor, org_id: uuid.UUID) -> Organization:
    org = my_org(db, actor)
    if org.id != org_id:
        raise HTTPException(404, "Not found")
    return org


def _row(m: OrgMember, sharing: str, person: Person | None, schedule) -> EmployeeRowOut:
    shared = sharing == "shared" and person is not None
    return EmployeeRowOut(id=str(m.id), name=person.name_en if shared else m.display_name, staff_no=m.ref_no,
                          department=m.department, phone_masked=masked(m.phone_enc, str(m.id)), sharing=sharing,
                          added_at=m.created_at, tika_id=person.tika_id if shared else None,
                          status=schedule.overall if shared else None, next=next_out(schedule) if shared else None)


@router.get("/employers/{org_id}/employees", response_model=EmployeesOut)
def employees(org_id: uuid.UUID, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    org = _mine(db, actor, org_id)
    today = clock.today(db)
    rows = db.scalars(select(OrgMember).where(OrgMember.org_id == org.id, OrgMember.kind == "employee",
                                              OrgMember.status != "removed").order_by(OrgMember.display_name)).all()
    states = sharing_states(db, org, list(rows))
    shared_ids = [m.person_id for m in rows if states[m.id] == "shared"]
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_(shared_ids)))} if shared_ids else {}
    schedules = schedules_for(db, list(people.values()), today) if people else {}
    out = [_row(m, states[m.id], people.get(m.person_id), schedules.get(m.person_id)) for m in rows]
    for r in out:
        if r.tika_id:   # one audit row per record whose status is shown
            audit(db, actor.label, "employer.status_read", r.tika_id, actor.ip)
    db.commit()
    dept: dict[str, list[EmployeeRowOut]] = defaultdict(list)
    for r in out:
        dept[r.department or "—"].append(r)
    return EmployeesOut(
        org=OrgInfoOut(id=str(org.id), name=org.name, today=today), total=len(out),
        shared=sum(r.sharing == "shared" for r in out), waiting=sum(r.sharing == "waiting" for r in out),
        up_to_date=sum(r.status == "up_to_date" for r in out),
        need_action=sum(r.status in ("due", "overdue") for r in out),
        departments=[DepartmentOut(name=k, total=len(v), shared=sum(r.sharing == "shared" for r in v),
                                   up_to_date=sum(r.status == "up_to_date" for r in v)) for k, v in sorted(dept.items())],
        rows=out)


@router.post("/employers/{org_id}/employees", response_model=EmployeeRowOut, status_code=201)
def add_employee(org_id: uuid.UUID, body: EmployeeIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    org = _mine(db, actor, org_id)
    m = add_member(db, actor, org, "employee", body.name, body.phone, ref_no=body.staff_no, department=body.department)
    return _row(m, "waiting", None, None)


@router.patch("/employers/{org_id}/employees/{member_id}", response_model=EmployeeRowOut)
def edit_employee(org_id: uuid.UUID, member_id: uuid.UUID, body: EmployeeEditIn, actor: Actor = Depends(staff),
                  db: Session = Depends(get_db)):
    org = _mine(db, actor, org_id)
    m = member_of(db, org, member_id, "employee")
    fields = body.model_dump(exclude_unset=True)
    if "name" in fields and fields["name"]:
        m.display_name = fields["name"]
    if "staff_no" in fields:
        m.ref_no = fields["staff_no"] or None
    if "department" in fields:
        m.department = fields["department"] or None
    audit(db, actor.label, "roster.employee.edit", str(m.id), actor.ip)
    db.commit()
    state = sharing_states(db, org, [m])[m.id]
    person = db.get(Person, m.person_id) if state == "shared" else None
    schedule = schedules_for(db, [person], clock.today(db))[person.id] if person else None
    return _row(m, state, person, schedule)


@router.delete("/employers/{org_id}/employees/{member_id}", status_code=204)
def remove_employee(org_id: uuid.UUID, member_id: uuid.UUID, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    org = _mine(db, actor, org_id)
    remove_member(db, actor, org, member_of(db, org, member_id, "employee"))
    return Response(status_code=204)
