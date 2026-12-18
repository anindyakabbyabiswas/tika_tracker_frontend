"""POST /persons: register a person after the duplicate check (FR-REG-01/03/04/06, FR-FAM-01). SRS 6.2."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import clock
from app.db import get_db
from app.deps import Actor, require_role
from app.schemas.common import LocalisedName
from app.schemas.person import PersonOut
from app.schemas.registration import DuplicateCandidateOut, RegisterIn, RegisterOut
from app.services.family import age_parts
from app.services.registration import register

router = APIRouter(prefix="/persons", tags=["registration"])


def _initials(name: str) -> str:
    return " ".join(w[0] + "." for w in name.split() if w)


def candidate_out(c, in_family: bool) -> DuplicateCandidateOut:
    p = c.person
    if in_family:
        return DuplicateCandidateOut(tika_id=p.tika_id, name=LocalisedName(en=p.name_en, bn=p.name_bn),
                                     birth_year=p.dob.year, area=p.area, score=c.score, reason=c.reason, in_my_family=True)
    if c.reason == "id":  # someone else's NID/BRN: say only that it is registered
        return DuplicateCandidateOut(tika_id=None, name=LocalisedName(en="", bn=""), birth_year=0, area=None,
                                     score=1.0, reason="id", in_my_family=False)
    return DuplicateCandidateOut(tika_id=None, name=LocalisedName(en=_initials(p.name_en), bn=_initials(p.name_bn)),
                                 birth_year=p.dob.year, area=p.area, score=c.score, reason=c.reason, in_my_family=False)


@router.post("", response_model=RegisterOut, status_code=200)
def create_person(body: RegisterIn, actor: Actor = Depends(require_role("family")), db: Session = Depends(get_db)):
    """Runs the duplicate check first. If it finds a possible match, nothing is created and the candidates come back
    ("Is this the same person?"). Send `confirm_new: true` to create anyway; an NID/BRN that is already registered
    can never be registered twice."""
    person, found, mine, claimed = register(db, actor, body)
    if person is None:
        return RegisterOut(status="possible_duplicate", candidates=[candidate_out(c, c.person.id in mine) for c in found])
    years, days = age_parts(person.dob, clock.today(db))
    return RegisterOut(status="claimed" if claimed else "created", person=PersonOut(
        tika_id=person.tika_id, name_en=person.name_en, name_bn=person.name_bn, dob=person.dob, age_years=years,
        age_days=days, sex=person.sex, area=person.area))
