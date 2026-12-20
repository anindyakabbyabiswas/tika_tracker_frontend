"""Clinic patient list (FR-ORG-05/06, SRS 3.14). Every route needs a clinic account of an approved organisation.
A clinic's patients are the people registered with it who consented to share (the same rule as the dashboard and
access_for). Staff register walk-in patients after the duplicate check, ask the holder of an existing record to share,
edit contact details, and remove people from the list. Nothing is ever merged."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_org_approved
from app.models import Account, Clinic, Consent, OrgMember, Permission, Person, Reminder
from app.routers.clinic import _my_clinic, _patients, _phone
from app.routers.registration import candidate_out
from app.schemas.common import LocalisedName
from app.schemas.roster import (OrgInfoOut, PatientCreatedOut, PatientEditIn, PatientIn, PatientRequestIn,
                                PatientRequestOut, PatientRowOut, PatientsOut)
from app.security import encrypt_phone, hash_identifier, phone_lookup_hash
from app.services.duplicate import Probe, find_candidates
from app.services.permissions import age_years, has_consent
from app.services.registration import _rate_limit, commit_or_409, grant_consent, new_tika_id
from app.services.reminders import send_once
from app.services.rosters import add_member, masked, member_of, my_org, remove_member, sharing_states
from app.services.schedule import next_out, schedules_for

router = APIRouter(tags=["clinic"])
staff = require_org_approved("clinic")


def _rows(db: Session, people: list[Person]) -> list[PatientRowOut]:
    today = clock.today(db)
    schedules = schedules_for(db, people, today) if people else {}
    owned = set(db.scalars(select(Account.person_id).where(Account.person_id.in_([p.id for p in people])))) if people else set()
    return [PatientRowOut(tika_id=p.tika_id, name=LocalisedName(en=p.name_en, bn=p.name_bn), age_years=age_years(p.dob, today),
                          sex=p.sex, area=p.area, guardian_name=p.guardian_name, phone_masked=_phone(p),
                          has_account=p.id in owned, status=schedules[p.id].overall, next=next_out(schedules[p.id]))
            for p in people]


def _patient(db: Session, clinic: Clinic, tika_id: str) -> Person:
    """One of this clinic's consenting patients; anything else is the same 404 (FR-ORG-08)."""
    p = db.scalar(select(Person).where(Person.tika_id == tika_id))
    if (p is None or p.status != "active"
            or not has_consent(db, p.id, "clinic_share", f"clinic:{clinic.id}")):
        raise HTTPException(404, "Not found")
    return p


@router.get("/clinics/{clinic_id}/patients", response_model=PatientsOut)
def patients(clinic_id: str, q: str | None = None, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    clinic = _my_clinic(db, actor, clinic_id)
    org = my_org(db, actor)
    people = sorted(_patients(db, clinic), key=lambda p: p.name_en)
    if q and q.strip():
        needle = q.strip().lower()
        people = [p for p in people if needle in p.name_en.lower() or needle in p.name_bn or needle in p.tika_id.lower()]
    rows = _rows(db, people)
    reqs = db.scalars(select(OrgMember).where(OrgMember.org_id == org.id, OrgMember.kind == "patient",
                                              OrgMember.status.in_(("invited", "declined", "linked"))).order_by(OrgMember.created_at.desc())).all()
    states = sharing_states(db, org, list(reqs))
    # A linked row that still shares is a patient in `rows`; one whose consent was withdrawn shows as "stopped" here,
    # so the clinic can clear it and ask again.
    reqs = [m for m in reqs if states[m.id] != "shared"]
    for r in rows:   # one audit row per record shown
        audit(db, actor.label, "clinic.patient_list", r.tika_id, actor.ip)
    db.commit()
    return PatientsOut(clinic=OrgInfoOut(id=clinic.id, name=clinic.name, today=clock.today(db)), total=len(rows), rows=rows,
                       requests=[PatientRequestOut(id=str(m.id), name=m.display_name, phone_masked=masked(m.phone_enc, str(m.id)),
                                                   sharing=states[m.id], added_at=m.created_at) for m in reqs])


@router.post("/clinics/{clinic_id}/patients", response_model=PatientCreatedOut, status_code=200)
def register_patient(clinic_id: str, body: PatientIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """FR-ORG-05: the duplicate check first. A possible match creates nothing and comes back without identifying
    details; `confirm_new` creates anyway for a name + birth-date match, never for an NID/BRN already registered."""
    clinic = _my_clinic(db, actor, clinic_id)
    today = clock.today(db)
    child = age_years(body.dob, today) < 18
    if child and not body.guardian_name:
        raise HTTPException(422, "Enter the guardian's name for a child")
    if body.id_type == "brn" and not child:
        raise HTTPException(422, "Use the NID for an adult")
    _rate_limit(actor.account.id)
    id_hash = hash_identifier(body.id_type, body.id_number) if body.id_type != "none" else None
    found = find_candidates(db, Probe([body.name_en, body.name_bn], body.dob, [], id_hash))
    if found and (not body.confirm_new or any(c.reason == "id" for c in found)):
        for c in found:
            audit(db, actor.label, "person.duplicate_match", c.person.tika_id, actor.ip)
        db.commit()
        return PatientCreatedOut(status="possible_duplicate", candidates=[candidate_out(c, False) for c in found])
    p = Person(id=uuid.uuid4(), tika_id=new_tika_id(db), name_en=body.name_en, name_bn=body.name_bn, dob=body.dob,
               sex=body.sex, nid_hash=id_hash if body.id_type == "nid" else None,
               brn_hash=id_hash if body.id_type == "brn" else None, language="bn",
               guardian_name=body.guardian_name if child else None, area=body.area or clinic.ward, clinic_id=clinic.id,
               phone_hash=phone_lookup_hash(body.phone), phone_enc=encrypt_phone(body.phone))
    db.add(p)
    db.flush()
    grant_consent(db, p, "clinic_share", f"clinic:{clinic.id}")   # agreed at the desk (FR-ORG-05)
    audit(db, actor.label, "clinic.patient_register", p.tika_id, actor.ip)
    commit_or_409(db)
    who_en, who_bn = p.name_en.split()[0], p.name_bn.split()[0]
    send_once(db, Reminder(person_id=p.id, recipient_id=p.id, channel="sms", kind="registered", send_at=clock.now(db),
                           body_en=f"Tika Tracker: {clinic.name} registered {who_en}. Tika ID {p.tika_id}. "
                                   f"Sign up in the app with this mobile number to see the record.",
                           body_bn=f"টিকা ট্র্যাকার: {clinic.name} {who_bn}-কে নিবন্ধন করেছে। টিকা আইডি {p.tika_id}। "
                                   f"রেকর্ড দেখতে এই মোবাইল নম্বর দিয়ে অ্যাপে সাইন আপ করুন।",
                           dedupe_key=f"registered:{p.id}"))
    return PatientCreatedOut(status="created", patient=_rows(db, [db.get(Person, p.id)])[0])


@router.patch("/clinics/{clinic_id}/patients/{tika_id}", response_model=PatientRowOut)
def edit_patient(clinic_id: str, tika_id: str, body: PatientEditIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    clinic = _my_clinic(db, actor, clinic_id)
    p = _patient(db, clinic, tika_id)
    fields = body.model_dump(exclude_unset=True)
    if "area" in fields:
        p.area = fields["area"] or None
    if fields.get("guardian_name"):
        p.guardian_name = fields["guardian_name"]
    if fields.get("phone"):
        # The record's own mobile drives reminders and record takeover: once an account owns the record, only
        # that person changes it.
        if db.scalar(select(Account.id).where(Account.person_id == p.id)) is not None:
            raise HTTPException(409, "This person manages their own record; ask them to change the number in the app")
        # Likewise once a parent or relative manages the record in the app (for example after FR-ORG-09).
        if db.scalar(select(Permission.id).where(Permission.owner_id == p.id, Permission.level == "manage",
                                                 Permission.status == "active")) is not None:
            raise HTTPException(409, "A family member manages this record; ask them to change the number in the app")
        p.phone_hash, p.phone_enc = phone_lookup_hash(fields["phone"]), encrypt_phone(fields["phone"])
    audit(db, actor.label, "clinic.patient_edit", p.tika_id, actor.ip)
    db.commit()
    return _rows(db, [db.get(Person, p.id)])[0]


@router.delete("/clinics/{clinic_id}/patients/{tika_id}", status_code=204)
def remove_patient(clinic_id: str, tika_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """Off this clinic's list: the clinic link and its clinic_share consent end; the record itself stays."""
    clinic = _my_clinic(db, actor, clinic_id)
    org = my_org(db, actor)
    p = _patient(db, clinic, tika_id)
    now = clock.now(db)
    for c in db.scalars(select(Consent).where(Consent.person_id == p.id, Consent.scope == "clinic_share",
                                             Consent.granted_to == f"clinic:{clinic.id}", Consent.withdrawn_at.is_(None))):
        c.withdrawn_at = now
    if p.clinic_id == clinic.id:   # the home clinic only; other clinics keep their own consent
        p.clinic_id = None
    for m in db.scalars(select(OrgMember).where(OrgMember.org_id == org.id, OrgMember.kind == "patient",
                                                OrgMember.person_id == p.id, OrgMember.status == "linked")):
        m.status, m.removed_at = "removed", now
    audit(db, actor.label, "clinic.patient_remove", p.tika_id, actor.ip)
    db.commit()
    return Response(status_code=204)


@router.post("/clinics/{clinic_id}/patient-requests", response_model=PatientRequestOut, status_code=201)
def ask_to_share(clinic_id: str, body: PatientRequestIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """For someone who already has a record: the request goes to the account with this mobile (FR-ORG-01/02)."""
    _my_clinic(db, actor, clinic_id)
    m = add_member(db, actor, my_org(db, actor), "patient", body.name, body.phone)
    return PatientRequestOut(id=str(m.id), name=m.display_name, phone_masked=masked(m.phone_enc), sharing="waiting",
                             added_at=m.created_at)


@router.delete("/clinics/{clinic_id}/patient-requests/{member_id}", status_code=204)
def cancel_request(clinic_id: str, member_id: uuid.UUID, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    _my_clinic(db, actor, clinic_id)
    org = my_org(db, actor)
    m = member_of(db, org, member_id, "patient")
    if sharing_states(db, org, [m])[m.id] == "shared":   # still a patient: remove them from the patient list instead
        raise HTTPException(409, "Already accepted")
    remove_member(db, actor, org, m)
    return Response(status_code=204)
