"""Certificates and card photos on a record (SRS 3.15, FR-MYV-05).
A family member with manage access uploads, deletes and views; anyone who may view the record (including a clinic with
`clinic_share` consent) may view. Attaching a document never changes a dose's verification: only a clinic confirmation
makes a dose verified. The type is checked from the bytes (PDF, JPEG, PNG), never from the name; every read and write
of a document is audited, and a person that is not shared with the caller answers 404 like everywhere else."""
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_role, current_actor
from app.models import Dose, VaccineDocument
from app.services.records import load_person
from app.services.uploads import read_document

router = APIRouter(tags=["documents"])
MAX_BYTES = 5 * 1024 * 1024     # a phone photo of a certificate is larger than a licence scan
MAX_PER_PERSON = 20


class DocumentOut(BaseModel):
    id: uuid.UUID
    kind: str
    file_name: str
    mime: str
    size_bytes: int
    uploaded_at: datetime
    vaccine_code: str | None = None
    dose_no: int | None = None
    can_delete: bool = False


def _out(d: VaccineDocument, dose: Dose | None, can_delete: bool) -> DocumentOut:
    return DocumentOut(id=d.id, kind=d.kind, file_name=d.file_name, mime=d.mime, size_bytes=d.size_bytes,
                       uploaded_at=d.uploaded_at, vaccine_code=dose.vaccine_code if dose else None,
                       dose_no=dose.dose_no if dose else None, can_delete=can_delete)


@router.get("/persons/{tika_id}/documents", response_model=list[DocumentOut])
def list_documents(tika_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    person, access = load_person(db, actor, tika_id, "document.list")
    rows = db.execute(select(VaccineDocument, Dose).outerjoin(Dose, Dose.id == VaccineDocument.dose_id)
                      .where(VaccineDocument.person_id == person.id).order_by(VaccineDocument.uploaded_at.desc())).all()
    return [_out(d, dose, access.can_manage and actor.role == "family") for d, dose in rows]


@router.post("/persons/{tika_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_document(tika_id: str, file: UploadFile = File(), kind: str = Form("certificate", pattern="^(certificate|card)$"),
                          vaccine_code: str | None = Form(None, max_length=20), dose_no: int | None = Form(None, ge=0, le=60),
                          actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    person, _ = load_person(db, actor, tika_id, "document.write", need_manage=True)
    doc = await read_document(file, MAX_BYTES)
    if doc is None:
        raise HTTPException(422, "Attach a PDF, JPEG or PNG file")
    mime, data = doc
    if db.scalar(select(func.count()).select_from(VaccineDocument).where(VaccineDocument.person_id == person.id)) >= MAX_PER_PERSON:
        raise HTTPException(409, f"At most {MAX_PER_PERSON} documents per person: delete one first")
    dose = None
    if (vaccine_code is None) != (dose_no is None):
        raise HTTPException(422, "Give both the vaccine and the dose number, or neither")
    if vaccine_code is not None:
        dose = db.scalar(select(Dose).where(Dose.person_id == person.id, Dose.vaccine_code == vaccine_code, Dose.dose_no == dose_no)
                         .order_by(Dose.date.desc()))
        if dose is None:
            raise HTTPException(404, "That dose is not on the record yet: add it first, then attach the certificate")
    row = VaccineDocument(person_id=person.id, dose_id=dose.id if dose else None, kind=kind,
                          file_name=(file.filename or "certificate")[:100], mime=mime, size_bytes=len(data), content=data,
                          uploaded_by=actor.account.id)
    db.add(row)
    audit(db, actor.label, "document.write", tika_id, actor.ip)
    db.commit()
    return _out(row, dose, True)


@router.get("/persons/{tika_id}/documents/{doc_id}/file")
def download_document(tika_id: str, doc_id: uuid.UUID, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    person, _ = load_person(db, actor, tika_id, "document.read")
    doc = db.scalar(select(VaccineDocument).where(VaccineDocument.id == doc_id, VaccineDocument.person_id == person.id))
    if doc is None:
        raise HTTPException(404, "Document not found")
    audit(db, actor.label, "document.file.read", tika_id, actor.ip)
    db.commit()
    return Response(doc.content, media_type=doc.mime, headers={
        "Content-Disposition": 'inline; filename="certificate"', "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store"})


@router.delete("/persons/{tika_id}/documents/{doc_id}", status_code=204)
def delete_document(tika_id: str, doc_id: uuid.UUID, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    person, _ = load_person(db, actor, tika_id, "document.delete", need_manage=True)
    doc = db.scalar(select(VaccineDocument).where(VaccineDocument.id == doc_id, VaccineDocument.person_id == person.id))
    if doc is None:
        raise HTTPException(404, "Document not found")
    db.delete(doc)
    audit(db, actor.label, "document.delete", tika_id, actor.ip)
    db.commit()
    return Response(status_code=204)
