"""Find a clinic and book a slot (SRS 3.15: FR-MYV-06, FR-APT-01, FR-CVM-04).

Family: `GET /catalogue/vaccines/{code}/clinics` (who offers it, availability, price, fee, next free slot; never stock
quantities), `GET /clinics/{id}/slots`, `POST /appointments`, `GET /me/appointments`, `DELETE /appointments/{id}`.
Clinic staff (approved organisation only): `GET/PUT /clinics/{id}/sessions`, `GET /clinics/{id}/appointments`,
`PATCH /clinics/{id}/appointments/{appt_id}` (attended, no-show, cancel).

A booked slot holds one place (advisory lock + recount, so no double booking). Booking never reserves stock and never
records a dose. A clinic sees a booked person's name only while that person's `clinic_share` consent is active; booking
asks for that consent explicitly (`share_with_clinic`) when it is not already given."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from datetime import date as Date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_org_approved, require_role
from app.models import Account, Appointment, Clinic, ClinicSession, ClinicVaccine, Person, StockLot, Vaccine, VaccineProduct
from app.routers.clinic_directory import approved_clinic_ids
from app.rules.engine import load_rules
from app.schemas.common import LocalisedName
from app.services.appointments import HORIZON_DAYS, as_time, free_slots, lock_slot, slots_for_clinics
from app.services.notifications import notify_account
from app.services.permissions import access_for, has_consent, visible_owner_ids
from app.services.registration import grant_consent
from app.services.stock import balances, usable

router = APIRouter(tags=["appointments"])
staff = require_org_approved("clinic")
family = require_role("family")
MAX_SESSIONS = 40


def _vaccine(db: Session, code: str) -> Vaccine:
    """A vaccine families may look for and book: approved by the content reviewer, or one of the national schedule's
    own vaccines (the rules file is the source for those, not the catalogue review). Nothing else is shown."""
    v = db.get(Vaccine, code)
    if v is None or not v.active or (v.status != "approved" and code not in load_rules()["vaccines"]):
        raise HTTPException(404, "Vaccine not found in the catalogue")
    return v


def _name(v: Vaccine) -> LocalisedName:
    return LocalisedName(en=v.name_en, bn=v.name_bn)


def _approved_clinic(db: Session, clinic_id: str) -> Clinic:
    c = db.get(Clinic, clinic_id) if clinic_id in approved_clinic_ids(db) else None
    if c is None:
        raise HTTPException(404, "Clinic not found")
    return c


# ---------- Find a clinic (FR-MYV-06) ----------

class ClinicOfferOut(BaseModel):
    clinic_id: str
    name: str
    ward: str
    phone: str | None
    hours: str | None
    availability: Literal["available", "out_of_stock", "paused"]
    in_stock: bool | None          # null = this clinic does not track stock; never a quantity
    price: float | None            # Tk, set by the clinic itself (never a reference price)
    admin_fee: float | None
    epi_free: bool
    next_free_slot: datetime | None


class FindClinicOut(BaseModel):
    vaccine_code: str
    vaccine: LocalisedName
    clinics: list[ClinicOfferOut]
    notice_en: str = "Prices and availability are set by each clinic. Confirm with the clinic before you go."
    notice_bn: str = "দাম ও প্রাপ্যতা প্রতিটি ক্লিনিক নিজে ঠিক করে। যাওয়ার আগে ক্লিনিকে নিশ্চিত করুন।"


def _bdt(paisa: int | None) -> float | None:
    return None if paisa is None else paisa / 100


@router.get("/catalogue/vaccines/{code}/clinics", response_model=FindClinicOut)
def find_clinics(code: str, _: Actor = Depends(family), db: Session = Depends(get_db)):
    v = _vaccine(db, code)
    ids = approved_clinic_ids(db)
    offers = db.scalars(select(ClinicVaccine).where(ClinicVaccine.vaccine_code == code, ClinicVaccine.active.is_(True),
                                                    ClinicVaccine.clinic_id.in_(ids))).all() if ids else []
    clinics = {c.id: c for c in db.scalars(select(Clinic).where(Clinic.id.in_([o.clinic_id for o in offers])))} if offers else {}
    now, today = clock.now(db), clock.today(db)
    slots = slots_for_clinics(db, [o.clinic_id for o in offers], code, now)
    # Stock: only "in stock or not". A clinic with no lot of this vaccine on record is "unknown", not "out of stock".
    lots = db.execute(select(StockLot, VaccineProduct).join(VaccineProduct, VaccineProduct.id == StockLot.product_id)
                      .where(VaccineProduct.vaccine_code == code, StockLot.clinic_id.in_([o.clinic_id for o in offers]))).all() if offers else []
    bal = balances(db, [lot.id for lot, _p in lots])
    has_lots: set[str] = {lot.clinic_id for lot, _p in lots}
    stocked: set[str] = {lot.clinic_id for lot, _p in lots if usable(lot, bal[lot.id], today)}
    rows = []
    for o in offers:
        c = clinics.get(o.clinic_id)
        if c is None:
            continue
        nxt = next((s.start for s in slots.get(o.clinic_id, []) if s.free > 0), None)
        rows.append(ClinicOfferOut(clinic_id=c.id, name=c.name, ward=c.ward, phone=c.phone, hours=c.hours,
                                   availability=o.availability, in_stock=(c.id in stocked) if c.id in has_lots else None,
                                   price=_bdt(o.price_paisa), admin_fee=_bdt(o.admin_fee_paisa), epi_free=o.epi_free,
                                   next_free_slot=nxt))
    rank = {"available": 0, "out_of_stock": 1, "paused": 2}
    far = datetime.max.replace(tzinfo=clock.DHAKA)
    rows.sort(key=lambda r: (rank[r.availability], r.next_free_slot or far, r.name))
    return FindClinicOut(vaccine_code=code, vaccine=_name(v), clinics=rows)


# ---------- Slots ----------

class SlotOut(BaseModel):
    start: datetime
    end: datetime
    free: int


@router.get("/clinics/{clinic_id}/slots", response_model=list[SlotOut])
def list_slots(clinic_id: str, vaccine_code: str, days: int = Query(HORIZON_DAYS, ge=1, le=30),
               _: Actor = Depends(family), db: Session = Depends(get_db)):
    _approved_clinic(db, clinic_id)
    _vaccine(db, vaccine_code)
    return [SlotOut(start=s.start, end=s.end, free=s.free) for s in free_slots(db, clinic_id, vaccine_code, clock.now(db), days) if s.free > 0]


# ---------- Booking ----------

class BookIn(BaseModel):
    tika_id: str
    clinic_id: str
    vaccine_code: str
    slot_start: datetime
    share_with_clinic: bool = False   # agree to share this record with the clinic when no consent exists yet


class AppointmentOut(BaseModel):
    id: str
    tika_id: str
    person: LocalisedName
    clinic_id: str
    clinic_name: str
    clinic_phone: str | None
    vaccine_code: str
    vaccine: LocalisedName
    slot_start: datetime
    slot_end: datetime
    status: Literal["booked", "cancelled", "attended", "no_show"]
    reason: str | None
    can_cancel: bool


def _family_out(db: Session, rows: list[Appointment], now: datetime) -> list[AppointmentOut]:
    if not rows:
        return []
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_({a.person_id for a in rows})))}
    clinics = {c.id: c for c in db.scalars(select(Clinic).where(Clinic.id.in_({a.clinic_id for a in rows})))}
    vaccines = {v.code: v for v in db.scalars(select(Vaccine).where(Vaccine.code.in_({a.vaccine_code for a in rows})))}
    out = []
    for a in rows:
        p, c, v = people[a.person_id], clinics[a.clinic_id], vaccines[a.vaccine_code]
        out.append(AppointmentOut(id=str(a.id), tika_id=p.tika_id, person=LocalisedName(en=p.name_en, bn=p.name_bn or p.name_en),
                                  clinic_id=c.id, clinic_name=c.name, clinic_phone=c.phone, vaccine_code=v.code, vaccine=_name(v),
                                  slot_start=a.slot_start, slot_end=a.slot_end, status=a.status, reason=a.reason,
                                  can_cancel=a.status == "booked" and a.slot_start > now))
    return out


@router.post("/appointments", response_model=AppointmentOut, status_code=201)
def book(body: BookIn, actor: Actor = Depends(family), db: Session = Depends(get_db)):
    person = db.scalar(select(Person).where(Person.tika_id == body.tika_id))
    if person is None or access_for(db, actor, person).level not in ("self", "manage") or person.status != "active":
        raise HTTPException(404, "Person not found")
    clinic = _approved_clinic(db, body.clinic_id)
    vaccine = _vaccine(db, body.vaccine_code)
    offer = db.scalar(select(ClinicVaccine).where(ClinicVaccine.clinic_id == clinic.id, ClinicVaccine.vaccine_code == vaccine.code,
                                                  ClinicVaccine.active.is_(True)))
    if offer is None or offer.availability == "paused":
        raise HTTPException(409, "This clinic does not offer this vaccine right now")
    scope, grantee = "clinic_share", f"clinic:{clinic.id}"
    if not has_consent(db, person.id, scope, grantee):
        if not body.share_with_clinic:
            raise HTTPException(409, "share_required")   # the screen asks the person, then retries with share_with_clinic
        grant_consent(db, person, scope, grantee)
    now = clock.now(db)
    start = body.slot_start
    if start.tzinfo is None:
        raise HTTPException(422, "slot_start needs a time zone")
    lock_slot(db, clinic.id, start)
    slot = next((s for s in free_slots(db, clinic.id, vaccine.code, now) if s.start == start), None)
    if slot is None:
        raise HTTPException(409, "slot_unavailable")
    if slot.free <= 0:
        raise HTTPException(409, "slot_full")
    if db.scalar(select(Appointment.id).where(Appointment.person_id == person.id, Appointment.status == "booked",
                                              Appointment.vaccine_code == vaccine.code, Appointment.slot_start > now)) is not None:
        raise HTTPException(409, "already_booked")   # one open booking per person and vaccine
    appt = Appointment(person_id=person.id, clinic_id=clinic.id, vaccine_code=vaccine.code, slot_start=slot.start,
                       slot_end=slot.end, status="booked", booked_by=actor.account.id)
    db.add(appt)
    db.flush()
    when = slot.start.astimezone(clock.DHAKA).strftime("%d %b %Y, %H:%M")
    notify_account(db, actor.account, kind="appt_confirmed", person=person, dedupe_key=f"appt:{appt.id}:booked",
                   title_en="Appointment booked", title_bn="অ্যাপয়েন্টমেন্ট নিশ্চিত হয়েছে",
                   body_en=f"{vaccine.name_en} at {clinic.name}, {when}. Bring the vaccination card.",
                   body_bn=f"{vaccine.name_bn}, {clinic.name}, {when}। টিকা কার্ড সঙ্গে আনুন।", link="appointments")
    audit(db, actor.label, "appointment.book", person.tika_id, actor.ip)
    db.commit()
    return _family_out(db, [appt], now)[0]


@router.get("/me/appointments", response_model=list[AppointmentOut])
def my_appointments(actor: Actor = Depends(family), db: Session = Depends(get_db)):
    """Upcoming and the last 60 days of bookings for everyone this account may manage."""
    if actor.account.person_id is None:
        return []
    ids = [pid for pid, level in visible_owner_ids(db, actor.account.person_id) if level in ("self", "manage")]
    now = clock.now(db)
    rows = db.scalars(select(Appointment).where(Appointment.person_id.in_(ids), Appointment.slot_start > now - timedelta(days=60))
                      .order_by(Appointment.slot_start)).all()
    return _family_out(db, list(rows), now)


@router.delete("/appointments/{appt_id}", response_model=AppointmentOut)
def cancel(appt_id: uuid.UUID, actor: Actor = Depends(family), db: Session = Depends(get_db)):
    a = db.get(Appointment, appt_id)
    person = db.get(Person, a.person_id) if a else None
    if a is None or person is None or access_for(db, actor, person).level not in ("self", "manage"):
        raise HTTPException(404, "Appointment not found")
    now = clock.now(db)
    if a.status != "booked" or a.slot_start <= now:
        raise HTTPException(409, "Only an upcoming booking can be cancelled")
    a.status, a.cancelled_by, a.reason, a.updated_at = "cancelled", actor.account.id, "cancelled by family", now
    audit(db, actor.label, "appointment.cancel", person.tika_id, actor.ip)
    db.commit()
    return _family_out(db, [a], now)[0]


# ---------- Clinic: sessions (FR-CVM-04) ----------

class SessionIn(BaseModel):
    vaccine_code: str | None = None
    date: Date | None = None
    weekday: int | None = Field(default=None, ge=0, le=6)   # 0 = Monday
    opens: time
    closes: time
    slot_minutes: int = Field(ge=5, le=240)
    capacity: int = Field(ge=1, le=50)

    @model_validator(mode="after")
    def _one_kind(self):
        if (self.date is None) == (self.weekday is None):
            raise ValueError("give either a date or a weekday")
        if self.closes <= self.opens:
            raise ValueError("closing time must be after opening time")
        return self


class SessionOut(SessionIn):
    id: str


class SessionsIn(BaseModel):
    sessions: list[SessionIn] = Field(max_length=MAX_SESSIONS)


def _session_out(s: ClinicSession) -> SessionOut:
    return SessionOut(id=str(s.id), vaccine_code=s.vaccine_code, date=s.date, weekday=s.weekday, opens=as_time(s.opens),
                      closes=as_time(s.closes), slot_minutes=s.slot_minutes, capacity=s.capacity)


def _own(actor: Actor, clinic_id: str) -> None:
    if clinic_id != actor.account.clinic_id:
        raise HTTPException(404, "Not found")


@router.get("/clinics/{clinic_id}/sessions", response_model=list[SessionOut])
def read_sessions(clinic_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    _own(actor, clinic_id)
    rows = db.scalars(select(ClinicSession).where(ClinicSession.clinic_id == clinic_id, ClinicSession.active.is_(True))
                      .order_by(ClinicSession.weekday.nulls_last(), ClinicSession.date, ClinicSession.opens)).all()
    return [_session_out(s) for s in rows]


@router.put("/clinics/{clinic_id}/sessions", response_model=list[SessionOut])
def replace_sessions(clinic_id: str, body: SessionsIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """The clinic's vaccination days, replaced as one set. Existing bookings stay as they are."""
    _own(actor, clinic_id)
    today = clock.today(db)
    for s in body.sessions:
        if s.date is not None and s.date < today:
            raise HTTPException(422, "A session date cannot be in the past")
        if s.vaccine_code is not None:
            _vaccine(db, s.vaccine_code)
    for old in db.scalars(select(ClinicSession).where(ClinicSession.clinic_id == clinic_id)):
        db.delete(old)
    db.flush()
    rows = [ClinicSession(clinic_id=clinic_id, vaccine_code=s.vaccine_code, date=s.date, weekday=s.weekday,
                          opens=s.opens, closes=s.closes, slot_minutes=s.slot_minutes,
                          capacity=s.capacity, active=True) for s in body.sessions]
    db.add_all(rows)
    audit(db, actor.label, "clinic.sessions.update", clinic_id, actor.ip)
    db.commit()
    for r in rows:
        db.refresh(r)
    return [_session_out(r) for r in rows]


# ---------- Clinic: appointments ----------

class ClinicApptOut(BaseModel):
    id: str
    slot_start: datetime
    slot_end: datetime
    status: Literal["booked", "cancelled", "attended", "no_show"]
    vaccine_code: str
    vaccine: LocalisedName
    tika_id: str | None            # hidden once the person withdraws the clinic's access
    person: LocalisedName | None
    reason: str | None


class ClinicApptsOut(BaseModel):
    today: date
    rows: list[ClinicApptOut]


@router.get("/clinics/{clinic_id}/appointments", response_model=ClinicApptsOut)
def clinic_appointments(clinic_id: str, from_: date | None = Query(None, alias="from"), to: date | None = None,
                        actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    _own(actor, clinic_id)
    today = clock.today(db)
    start = datetime.combine(from_ or today, time.min, tzinfo=clock.DHAKA)
    end = datetime.combine((to or (today + timedelta(days=HORIZON_DAYS))) + timedelta(days=1), time.min, tzinfo=clock.DHAKA)
    rows = db.scalars(select(Appointment).where(Appointment.clinic_id == clinic_id, Appointment.slot_start >= start,
                                                Appointment.slot_start < end).order_by(Appointment.slot_start)).all()
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_({a.person_id for a in rows})))} if rows else {}
    vaccines = {v.code: v for v in db.scalars(select(Vaccine).where(Vaccine.code.in_({a.vaccine_code for a in rows})))} if rows else {}
    out = []
    for a in rows:
        p = people[a.person_id]
        shown = has_consent(db, p.id, "clinic_share", f"clinic:{clinic_id}")
        if shown:
            audit(db, actor.label, "appointment.view", p.tika_id, actor.ip)
        out.append(ClinicApptOut(id=str(a.id), slot_start=a.slot_start, slot_end=a.slot_end, status=a.status,
                                 vaccine_code=a.vaccine_code, vaccine=_name(vaccines[a.vaccine_code]),
                                 tika_id=p.tika_id if shown else None,
                                 person=LocalisedName(en=p.name_en, bn=p.name_bn or p.name_en) if shown else None,
                                 reason=a.reason))
    db.commit()
    return ClinicApptsOut(today=today, rows=out)


class ApptPatch(BaseModel):
    status: Literal["attended", "no_show", "cancelled"]
    reason: str | None = Field(default=None, max_length=200)


@router.patch("/clinics/{clinic_id}/appointments/{appt_id}", response_model=ClinicApptOut)
def update_appointment(clinic_id: str, appt_id: uuid.UUID, body: ApptPatch,
                       actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """Attended or no-show (only once the slot has started), or cancel with a reason that the family is told."""
    _own(actor, clinic_id)
    a = db.get(Appointment, appt_id)
    if a is None or a.clinic_id != clinic_id:
        raise HTTPException(404, "Appointment not found")
    now = clock.now(db)
    if a.status != "booked":
        raise HTTPException(409, "This appointment is already closed")
    if body.status in ("attended", "no_show") and a.slot_start > now:
        raise HTTPException(409, "The slot has not started yet")
    if body.status == "cancelled" and not (body.reason or "").strip():
        raise HTTPException(422, "Give a reason so the family can be told")
    a.status, a.updated_at = body.status, now
    a.reason = (body.reason or "").strip() or a.reason
    p = db.get(Person, a.person_id)
    v = db.get(Vaccine, a.vaccine_code)
    if body.status == "cancelled" and a.booked_by:
        booker = db.get(Account, a.booked_by)
        if booker is not None:
            when = a.slot_start.astimezone(clock.DHAKA).strftime("%d %b %Y, %H:%M")
            c = db.get(Clinic, clinic_id)
            notify_account(db, booker, kind="appt_cancelled", person=p, dedupe_key=f"appt:{a.id}:clinic-cancelled",
                           title_en="Appointment cancelled by the clinic", title_bn="ক্লিনিক অ্যাপয়েন্টমেন্ট বাতিল করেছে",
                           body_en=f"{v.name_en} at {c.name}, {when}. {a.reason or ''} Please book another time.".strip(),
                           body_bn=f"{v.name_bn}, {c.name}, {when}। অন্য সময় বুক করুন।", link="appointments")
    audit(db, actor.label, f"appointment.{body.status}", p.tika_id, actor.ip)
    db.commit()
    shown = has_consent(db, p.id, "clinic_share", f"clinic:{clinic_id}")
    return ClinicApptOut(id=str(a.id), slot_start=a.slot_start, slot_end=a.slot_end, status=a.status, vaccine_code=a.vaccine_code,
                         vaccine=_name(v), tika_id=p.tika_id if shown else None,
                         person=LocalisedName(en=p.name_en, bn=p.name_bn or p.name_en) if shown else None, reason=a.reason)
