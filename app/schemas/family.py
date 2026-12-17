"""The signed-in person's household (Family home, Family tree, Family list)."""
from datetime import date

from app.schemas.common import AccessLevel, ApiModel, PersonStatus, Relation, TikaId
from app.schemas.person import PersonOut
from app.schemas.schedule import NextDoseOut


class FamilyMemberOut(PersonOut):
    relation: Relation
    is_caregiver_of_me: bool = False
    i_am_caregiver: bool = False
    access: AccessLevel
    generation: int  # 0 = grandparents, 1 = me and my spouse, 2 = children
    parents: list[TikaId]  # parents inside this household, for drawing the tree
    spouse: TikaId | None
    status: PersonStatus
    next: NextDoseOut | None


class FamilyOut(ApiModel):
    today: date  # demo clock's date, for relative labels such as "tomorrow"
    me: TikaId
    members: list[FamilyMemberOut]
    up_to_date: int
    total: int
