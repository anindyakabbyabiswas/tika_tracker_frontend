"""Request dependencies: the signed-in account and role checks (NFR-SEC-03)."""
from dataclasses import dataclass
import uuid

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.security import read_token, password_version
from app.models import Account

_bearer = HTTPBearer(auto_error=False)


@dataclass
class Actor:
    account: Account
    ip: str | None
    admin_role: str | None = None

    @property
    def role(self) -> str:
        return self.account.role

    @property
    def label(self) -> str:
        """Audit label: role and account id, never a name or phone number."""
        return f"{self.account.role}:{self.account.id}" if not self.admin_role else f"admin.{self.admin_role}:{self.account.id}"


def current_actor(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
                  db: Session = Depends(get_db)) -> Actor:
    if creds is None:
        raise HTTPException(401, "Sign in required")
    try:
        claims = read_token(creds.credentials)
        account = db.get(Account, uuid.UUID(claims["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired session")
    if account is None:
        raise HTTPException(401, "Account not found")
    # FR-ACC-07: a password change ends every session issued before it.
    if claims.get("pv", 0) != password_version(account.password_changed_at):
        raise HTTPException(401, "Invalid or expired session")
    return Actor(account, request.client.host if request.client else None)


def require_role(*roles: str):
    def check(actor: Actor = Depends(current_actor)) -> Actor:
        if actor.role not in roles:
            raise HTTPException(403, "Not allowed for this role")
        return actor
    return check


def require_org_approved(*roles: str):
    """Clinic/agency/employer routes: the right role AND an organisation an admin has approved (FR-ADM-03).
    Checked on every request, so a suspension blocks access at once."""
    def check(actor: Actor = Depends(require_role(*roles)), db: Session = Depends(get_db)) -> Actor:
        from app.services.permissions import org_approved  # permissions imports this module
        if not org_approved(db, actor.account):
            raise HTTPException(403, "Your organisation is not approved yet")
        return actor
    return check


ADMIN_ROLES = ("super_admin", "verification_officer", "finance_officer", "content_reviewer")


def require_admin(*admin_roles: str):
    """FR-ADM-01: an admin account with one of these admin roles (a super admin may do everything). Each role
    reaches only its own endpoints, so each sees only its own screens."""
    def check(actor: Actor = Depends(require_role("admin")), db: Session = Depends(get_db)) -> Actor:
        from app.models import AdminUser
        row = db.get(AdminUser, actor.account.id)
        if row is None or (row.admin_role != "super_admin" and admin_roles and row.admin_role not in admin_roles):
            raise HTTPException(403, "Your admin role cannot do this")
        actor.admin_role = row.admin_role
        return actor
    return check
