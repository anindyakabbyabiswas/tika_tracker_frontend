"""Pilgrimage agency portal (FR-REC-02). Every route needs an agency account of an approved organisation
(require_org_approved). An agency sees a pilgrim only when the pilgrim is in one of its travel groups AND has an active
"agency_status" consent for it; it then sees a status (ready / missing / expired / late) and the ACWY date the visa file
needs, never the rest of the record. The Hajj rule comes from the versioned rules file (rules.engine.check_hajj)."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_org_approved
from app.models import Agency, Consent, Dose, OrgMember, Person, TravelGroup, TravelMember
from app.rules.engine import GivenDose, check_hajj, load_rules
from app.schemas.agency import (AgencyInfoOut, AgencyOverviewOut, GroupDetailOut, GroupOut, HajjRuleOut, TravellerRowOut,
                                TravelNudgeIn, TravelNudgeOut)
from app.schemas.common import LocalisedName
from app.schemas.roster import ClientEditIn, ClientIn, ClientRowOut, ClientsOut, GroupIn
from app.services.permissions import age_years
from app.services.registration import commit_or_409
from app.services.reminders import contacts_for, send_travel_nudge
from app.services.rosters import add_member, masked, member_of, my_org, remove_member, sharing_states

router = APIRouter(tags=["agency"])
staff = require_org_approved("agency")


def _my_agency(db: Session, actor: Actor, agency_id: str) -> Agency:
    if agency_id != actor.account.agency_id:
        raise HTTPException(404, "Not found")
    return db.get(Agency, agency_id)


def _group(db: Session, agency: Agency, group_id: str) -> TravelGroup:
    g = db.get(TravelGroup, group_id)
    if g is None or g.agency_id != agency.id:
        raise HTTPException(404, "Not found")
    return g


def _flu_interval() -> int:
    return next(s["recurring_days"] for s in load_rules()["series"] if s["vaccine"] == "FLU" and s.get("recurring_days"))


def _group_out(g: TravelGroup, today: date, on_record: int, shared: int) -> GroupOut:
    deadline = g.departs - timedelta(days=load_rules()["hajj"]["min_days_before_arrival"])
    return GroupOut(id=g.id, label=g.label, departs=g.departs, size=g.size, deadline=deadline,
                    days_left=(deadline - today).days, on_record=on_record, shared=shared)


def _shared_filter(agency_id: str):
    return select(Consent.person_id).where(Consent.scope == "agency_status", Consent.granted_to == f"agency:{agency_id}",
                                           Consent.withdrawn_at.is_(None))


def _members(db: Session, agency: Agency, g: TravelGroup) -> tuple[list[Person], int]:
    """(pilgrims who shared with this agency, count of those who did not). Two queries."""
    ids = select(TravelMember.person_id).where(TravelMember.group_id == g.id)
    shared = db.scalars(select(Person).where(Person.id.in_(ids), Person.status == "active",
                                             Person.id.in_(_shared_filter(agency.id))).order_by(Person.name_en)).all()
    total = db.scalar(select(func.count()).select_from(Person).where(Person.id.in_(ids), Person.status == "active")) or 0
    return list(shared), total - len(shared)


def _checks(db: Session, people: list[Person], departs: date) -> dict[uuid.UUID, tuple]:
    """check_hajj per pilgrim plus whether a flu dose falls within the yearly interval before departure."""
    doses: dict[uuid.UUID, list[GivenDose]] = {p.id: [] for p in people}
    if people:
        for d in db.scalars(select(Dose).where(Dose.person_id.in_(list(doses)), Dose.vaccine_code.in_(("MEN_ACWY", "FLU")))):
            doses[d.person_id].append(GivenDose(d.vaccine_code, d.dose_no, d.date, d.place, d.source, d.product))
    flu_from = departs - timedelta(days=_flu_interval())
    return {pid: (check_hajj(given, departs), any(g.vaccine_code == "FLU" and flu_from <= g.date <= departs for g in given))
            for pid, given in doses.items()}


@router.get("/agencies/{agency_id}/groups", response_model=AgencyOverviewOut)
def groups(agency_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """The agency's travel groups with how many pilgrims have a record and how many shared it (counts only)."""
    agency = _my_agency(db, actor, agency_id)
    today = clock.today(db)
    gs = db.scalars(select(TravelGroup).where(TravelGroup.agency_id == agency.id).order_by(TravelGroup.departs)).all()
    counts = dict.fromkeys((g.id for g in gs), (0, 0))
    if gs:
        shared = _shared_filter(agency.id)
        rows = db.execute(select(TravelMember.group_id, func.count(), func.count().filter(TravelMember.person_id.in_(shared)))
                          .join(Person, Person.id == TravelMember.person_id)
                          .where(TravelMember.group_id.in_([g.id for g in gs]), Person.status == "active")
                          .group_by(TravelMember.group_id)).all()
        counts.update({gid: (n, s) for gid, n, s in rows})
    rules = load_rules()
    h = rules["hajj"]
    rule = HajjRuleOut(rules_version=str(rules["version"]), conjugate_years=h["valid_years"]["conjugate"],
                       polysaccharide_years=h["valid_years"]["polysaccharide"], min_days_before_arrival=h["min_days_before_arrival"])
    return AgencyOverviewOut(agency=AgencyInfoOut(id=agency.id, name=agency.name, licence=agency.licence, today=today), rule=rule,
                             groups=[_group_out(g, today, *counts[g.id]) for g in gs])


@router.get("/agencies/{agency_id}/groups/{group_id}", response_model=GroupDetailOut)
def group_detail(agency_id: str, group_id: str, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """Each consenting pilgrim's status against the Hajj/Umrah rule; those who did not share are only counted."""
    agency = _my_agency(db, actor, agency_id)
    g = _group(db, agency, group_id)
    today = clock.today(db)
    people, hidden = _members(db, agency, g)
    checks = _checks(db, people, g.departs)
    rows = []
    for p in people:
        c, flu = checks[p.id]
        rows.append(TravellerRowOut(tika_id=p.tika_id, name=LocalisedName(en=p.name_en, bn=p.name_bn),
                                    age_years=age_years(p.dob, today), status=c.code, acwy_given=c.given,
                                    acwy_product=c.product, valid_until=c.valid_until, flu_recent=flu))
        audit(db, actor.label, "agency.status_read", p.tika_id, actor.ip)   # one row per record shown
    db.commit()
    rows.sort(key=lambda r: (r.status == "ready", r.name.en))   # not ready first
    ready = sum(r.status == "ready" for r in rows)
    return GroupDetailOut(group=_group_out(g, today, len(people) + hidden, len(people)), ready=ready,
                          not_ready=len(rows) - ready, not_shared=hidden, rows=rows)


@router.post("/agencies/{agency_id}/groups/{group_id}/remind", response_model=TravelNudgeOut)
def remind(agency_id: str, group_id: str, body: TravelNudgeIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    """SMS to each selected pilgrim who is not ready, and to whoever in the family gets their alerts. Ids that are not
    in the group, have not shared, or are already ready are skipped, never messaged."""
    agency = _my_agency(db, actor, agency_id)
    g = _group(db, agency, group_id)
    today, now = clock.today(db), clock.now(db)
    wanted = set(body.tika_ids)
    people, _ = _members(db, agency, g)
    checks = _checks(db, [p for p in people if p.tika_id in wanted], g.departs)
    targets = [p for p in people if p.id in checks and not checks[p.id][0].ok]
    to = contacts_for(db, targets, today, now)
    deadline = _group_out(g, today, 0, 0).deadline
    label, name, gid = g.label, agency.name, g.id   # plain values: send_once commits, which expires ORM objects
    sms = no_contact = 0
    for p in targets:
        tika_id, recipients = p.tika_id, [x for x in to[p.id] if x.phone_enc]   # only people we can text
        sms += send_travel_nudge(db, p, gid, label, deadline, name, recipients, today, now)
        no_contact += 0 if recipients else 1
        audit(db, actor.label, "agency.reminder", tika_id, actor.ip)
    db.commit()
    return TravelNudgeOut(people=len(targets), sms=sms, no_contact=no_contact, skipped=len(wanted) - len(targets))


# ---------- clients and groups (SRS 3.14, FR-ORG-01/04) ----------

def _client_row(m: OrgMember, sharing: str, group: TravelGroup, person: Person | None) -> ClientRowOut:
    shared = sharing == "shared" and person is not None
    return ClientRowOut(id=str(m.id), name=person.name_en if shared else m.display_name, booking_ref=m.ref_no,
                        group_id=group.id, group_label=group.label, phone_masked=masked(m.phone_enc, str(m.id)),
                        sharing=sharing, added_at=m.created_at, tika_id=person.tika_id if shared else None)


@router.post("/agencies/{agency_id}/groups", response_model=GroupOut, status_code=201)
def create_group(agency_id: str, body: GroupIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    agency = _my_agency(db, actor, agency_id)
    today = clock.today(db)
    if body.departs <= today:
        raise HTTPException(422, "The departure date must be in the future")
    if db.scalar(select(TravelGroup.id).where(TravelGroup.agency_id == agency.id,
                                              func.lower(TravelGroup.label) == body.label.lower())) is not None:
        raise HTTPException(409, "You already have a group with this name")
    g = TravelGroup(id=f"g-{uuid.uuid4().hex[:10]}", agency_id=agency.id, label=body.label, departs=body.departs, size=body.size)
    db.add(g)
    audit(db, actor.label, "agency.group.create", g.id, actor.ip)
    db.commit()
    return _group_out(g, today, 0, 0)


@router.get("/agencies/{agency_id}/clients", response_model=ClientsOut)
def clients(agency_id: str, group_id: str | None = None, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    agency = _my_agency(db, actor, agency_id)
    org = my_org(db, actor)
    groups = {g.id: g for g in db.scalars(select(TravelGroup).where(TravelGroup.agency_id == agency.id))}
    if group_id is not None and group_id not in groups:
        raise HTTPException(404, "Not found")
    q = select(OrgMember).where(OrgMember.org_id == org.id, OrgMember.kind == "client", OrgMember.status != "removed")
    if group_id is not None:
        q = q.where(OrgMember.group_id == group_id)
    rows = db.scalars(q.order_by(OrgMember.display_name)).all()
    states = sharing_states(db, org, list(rows))
    ids = [m.person_id for m in rows if states[m.id] == "shared"]
    people = {p.id: p for p in db.scalars(select(Person).where(Person.id.in_(ids)))} if ids else {}
    out = [_client_row(m, states[m.id], groups[m.group_id], people.get(m.person_id)) for m in rows if m.group_id in groups]
    for r in out:
        if r.tika_id:
            audit(db, actor.label, "agency.client_read", r.tika_id, actor.ip)
    db.commit()
    return ClientsOut(total=len(out), shared=sum(r.sharing == "shared" for r in out),
                      waiting=sum(r.sharing == "waiting" for r in out), rows=out)


@router.post("/agencies/{agency_id}/clients", response_model=ClientRowOut, status_code=201)
def add_client(agency_id: str, body: ClientIn, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    agency = _my_agency(db, actor, agency_id)
    group = _group(db, agency, body.group_id)
    m = add_member(db, actor, my_org(db, actor), "client", body.name, body.phone, ref_no=body.booking_ref, group_id=group.id)
    return _client_row(m, "waiting", group, None)


@router.patch("/agencies/{agency_id}/clients/{member_id}", response_model=ClientRowOut)
def edit_client(agency_id: str, member_id: uuid.UUID, body: ClientEditIn, actor: Actor = Depends(staff),
                db: Session = Depends(get_db)):
    agency = _my_agency(db, actor, agency_id)
    org = my_org(db, actor)
    m = member_of(db, org, member_id, "client")
    fields = body.model_dump(exclude_unset=True)
    if fields.get("name"):
        m.display_name = fields["name"]
    if "booking_ref" in fields:
        m.ref_no = fields["booking_ref"] or None
    if fields.get("group_id") and fields["group_id"] != m.group_id:
        new = _group(db, agency, fields["group_id"])
        if m.status == "linked" and m.person_id:
            if db.get(TravelMember, (new.id, m.person_id)) is not None:
                raise HTTPException(409, "This client is already in that group")
            old = db.get(TravelMember, (m.group_id, m.person_id))
            if old is not None:
                db.delete(old)
            db.add(TravelMember(group_id=new.id, person_id=m.person_id))
        m.group_id = new.id
    audit(db, actor.label, "roster.client.edit", str(m.id), actor.ip)
    commit_or_409(db)
    state = sharing_states(db, org, [m])[m.id]
    person = db.get(Person, m.person_id) if state == "shared" else None
    return _client_row(m, state, db.get(TravelGroup, m.group_id), person)


@router.delete("/agencies/{agency_id}/clients/{member_id}", status_code=204)
def remove_client(agency_id: str, member_id: uuid.UUID, actor: Actor = Depends(staff), db: Session = Depends(get_db)):
    _my_agency(db, actor, agency_id)
    org = my_org(db, actor)
    remove_member(db, actor, org, member_of(db, org, member_id, "client"))
    return Response(status_code=204)
