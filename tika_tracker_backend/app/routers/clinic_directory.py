"""GET /clinics: the approved clinics a person can choose to share their record with (registration, Manage access).
Only clinics whose organisation an admin approved are listed; nothing about patients is exposed here."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import Actor, require_role
from app.models import Clinic, Organization

router = APIRouter(tags=["clinics"])


class ClinicChoiceOut(BaseModel):
    id: str
    name: str
    ward: str
    hours: str | None = None


def approved_clinic_ids(db: Session) -> set[str]:
    return set(db.scalars(select(Organization.clinic_id).where(Organization.type == "clinic", Organization.status == "approved",
                                                                Organization.clinic_id.is_not(None))))


@router.get("/clinics", response_model=list[ClinicChoiceOut])
def list_clinics(_: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    ids = approved_clinic_ids(db)
    rows = db.scalars(select(Clinic).where(Clinic.id.in_(ids)).order_by(Clinic.name)).all() if ids else []
    return [ClinicChoiceOut(id=c.id, name=c.name, ward=c.ward, hours=c.hours) for c in rows]
