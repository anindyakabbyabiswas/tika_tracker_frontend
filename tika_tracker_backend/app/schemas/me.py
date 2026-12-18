"""GET /me: the signed-in account."""
from app.schemas.common import ApiModel, Role, TikaId


class MeOut(ApiModel):
    role: Role
    display_name: str
    tika_id: TikaId | None = None
    name_en: str | None = None
    name_bn: str | None = None
    clinic_id: str | None = None
    agency_id: str | None = None
