"""POST /scans: read dose rows from a card photo (FR-OCR-01/02). GET /vaccines: the codes a row can be mapped to.

Privacy (NFR-PRV-02): the client sends two crops. `dose_table` (vaccines and dates only) may go to the external
vision model; `header` (the child's name) is read only on this server (Ollama/Tesseract). Images are never stored."""
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.db import get_db
from app.deps import Actor, require_role
from app.rules.engine import load_rules
from app.schemas.common import LocalisedName
from app.schemas.scan import LOW_CONFIDENCE, FieldConfidence, ScanOut, ScanRowOut, VaccineOut
from app.services.card_reader import read_dose_table
from app.services.doses import vaccine_doses
from app.services.name_reader import read_name
from app.services.records import load_person

router = APIRouter(tags=["card scan"])
MAX_BYTES = 5 * 1024 * 1024
_MAGIC = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


async def _image(upload: UploadFile | None, required: bool) -> tuple[bytes, str] | None:
    if upload is None:
        if required:
            raise HTTPException(422, "Add a photo of the dose table")
        return None
    data = await upload.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The photo is larger than 5 MB")
    for magic, mime in _MAGIC.items():
        if data.startswith(magic):
            return data, mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return data, "image/webp"
    raise HTTPException(415, "Use a JPEG, PNG or WebP photo")


@router.get("/vaccines", response_model=list[VaccineOut])
def vaccines():
    v = load_rules()["vaccines"]
    return [VaccineOut(code=c, name=LocalisedName(en=v[c]["en"], bn=v[c]["bn"]), min_dose=min(nos), max_dose=max(nos))
            for c, nos in vaccine_doses().items()]


@router.post("/scans", response_model=ScanOut)
async def scan_card(tika_id: str = Form(pattern=r"^TT-\d{4}-\d{4}$"), dose_table: UploadFile | None = File(None),
                    header: UploadFile | None = File(None), actor: Actor = Depends(require_role("family")),
                    db: Session = Depends(get_db)):
    person, _ = load_person(db, actor, tika_id, "scan.create", need_manage=True)
    table = await _image(dose_table, required=True)
    head = await _image(header, required=False)
    result = read_dose_table(*table, dob=person.dob, today=clock.today(db))
    name, reader = read_name(head[0] if head else None)
    audit(db, actor.label, f"scan.read.{result.provider}", tika_id, actor.ip)
    db.commit()
    rows = [ScanRowOut(vaccine_text=r.vaccine_text, vaccine_code=r.vaccine_code, dose_no=r.dose_no, date=r.date,
                       place=r.place, confidence=FieldConfidence(**{k: r.confidence.get(k, 0.0) for k in ("vaccine", "dose", "date")}),
                       low=[k for k in ("vaccine", "dose", "date") if r.confidence.get(k, 0.0) < LOW_CONFIDENCE
                            or (k == "vaccine" and r.vaccine_code is None) or (k == "date" and r.date is None)
                            or (k == "dose" and r.dose_no is None)])
            for r in result.rows]
    return ScanOut(rows=rows, provider=result.provider, name_guess=name, name_reader=reader)
