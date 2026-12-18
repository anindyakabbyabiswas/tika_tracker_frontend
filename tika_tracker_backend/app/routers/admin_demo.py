"""Demo-only admin helpers (DEMO_MODE=true). Absent (404) in any other mode."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.audit import audit
from app.config import get_settings
from app.db import get_db
from app.deps import Actor, require_admin
from app.services.demo_reset import reset_uc6

router = APIRouter(prefix="/admin/demo", tags=["admin"])


def _demo_only() -> None:
    if not get_settings().demo_mode:
        raise HTTPException(404, "Not found")


class ResetUc6Out(BaseModel):
    pending_org: bool
    paying_org: bool
    plans_removed: int
    clinic_row_kept: bool


@router.post("/reset-uc6", response_model=ResetUc6Out, dependencies=[Depends(_demo_only)])
def reset(actor: Actor = Depends(require_admin("super_admin")), db: Session = Depends(get_db)):
    """Kamalapur pending again, Mugda General with no plan or payment, Rina's family on the free core."""
    out = reset_uc6(db)
    audit(db, actor.label, f"demo.reset_uc6:plans_removed={out['plans_removed']}", None, actor.ip)
    db.commit()
    return ResetUc6Out(**out)
