"""Request dependencies: the signed-in account and role checks (NFR-SEC-03)."""
from dataclasses import dataclass
import uuid

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Account

_bearer = HTTPBearer(auto_error=False)


@dataclass
class Actor:
    account: Account
    ip: str | None

    @property
    def role(self) -> str:
        return self.account.role

    @property
    def label(self) -> str:
        """Audit label: role and account id, never a name or phone number."""
        return f"{self.account.role}:{self.account.id}"


def current_actor(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
                  db: Session = Depends(get_db)) -> Actor:
    if creds is None:
        raise HTTPException(401, "Sign in required")
    try:
        claims = jwt.decode(creds.credentials, _secret(), algorithms=["HS256"])
        account = db.get(Account, uuid.UUID(claims["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired session")
    if account is None:
        raise HTTPException(401, "Account not found")
    return Actor(account, request.client.host if request.client else None)


def _secret() -> str:
    from app.config import get_settings
    return get_settings().jwt_secret


def require_role(*roles: str):
    def check(actor: Actor = Depends(current_actor)) -> Actor:
        if actor.role not in roles:
            raise HTTPException(403, "Not allowed for this role")
        return actor
    return check
