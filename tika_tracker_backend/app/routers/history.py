"""Download the vaccination history as a PDF (SRS 3.15, FR-MYV-07).

Anyone who may view the record (themselves, or a family member with manage or view access) can download it. Every
dose is listed with how it is known: clinic-verified, self-reported, scanned or imported are labelled differently, and
the document says that only a clinic confirmation verifies a dose. It carries the Tika ID but never an NID, BRN or
phone number. Every download is audited."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.db import get_db
from app.deps import Actor, require_role
from app.models import Clinic, Dose, Vaccine
from app.services.pdf import Doc
from app.services.records import load_person
from app.services.schedule import vaccine_name

router = APIRouter(tags=["history"])
COLS = [("Vaccine", 150), ("Dose", 38), ("Date", 68), ("Where", 120), ("How it is known", 135)]


def _how(d: Dose) -> str:
    if d.verification == "verified":
        return "Verified by a clinic"
    if d.source == "scan":
        return "Self-reported (card scan)"
    return "Imported" if d.verification == "imported" else "Self-reported"


@router.get("/persons/{tika_id}/history.pdf")
def history_pdf(tika_id: str, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    person, _ = load_person(db, actor, tika_id, "history.pdf")
    doses = db.scalars(select(Dose).where(Dose.person_id == person.id).order_by(Dose.date, Dose.vaccine_code, Dose.dose_no)).all()
    names = {v.code: v.name_en for v in db.scalars(select(Vaccine).where(Vaccine.code.in_({d.vaccine_code for d in doses})))} if doses else {}
    clinics = {c.id: c.name for c in db.scalars(select(Clinic).where(Clinic.id.in_({d.clinic_id for d in doses if d.clinic_id})))} if doses else {}
    today = clock.today(db)

    doc = Doc()
    doc.line("Vaccination history", 20, True, 26)
    doc.line("Tika Tracker", 10, False, 18)
    doc.rule(doc.y + 6, 0.2)
    doc.y -= 6
    doc.line(f"Name: {person.name_en}", 11, True)
    doc.line(f"Tika ID: {person.tika_id}      Date of birth: {person.dob.isoformat()}      Sex: {person.sex}", 10)
    doc.line(f"Prepared on: {today.isoformat()}", 10, gap=22)
    verified = sum(1 for d in doses if d.verification == "verified")
    doc.line(f"{len(doses)} dose(s) on record: {verified} verified by a clinic, {len(doses) - verified} reported by the family.", 10, gap=22)
    if doses:
        doc.table_head(COLS)
        for d in doses:
            where = clinics.get(d.clinic_id or "") or d.place or "-"
            vac = names.get(d.vaccine_code) or vaccine_name(d.vaccine_code).en
            if d.product:
                vac = f"{vac} ({d.product})"
            doc.table_row(COLS, [vac, str(d.dose_no), d.date.isoformat(), where, _how(d)], COLS)
    else:
        doc.line("No doses have been recorded yet.", 10)
    doc.y -= 14
    for note in ("Only a clinic's confirmation makes a dose verified. Doses reported by the family or read from a card photo",
                 "are shown as such, even when a certificate is attached.",
                 "This document is a copy of a family record. It is not a medical certificate and does not say what anyone should take.",
                 "Ask a health professional about any vaccine decision."):
        doc.line(note, 8, False, 12)
    body = doc.render(f"Tika {person.tika_id}  -  prepared {today.isoformat()}")
    return Response(body, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="vaccination-history-{person.tika_id}.pdf"',
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})
