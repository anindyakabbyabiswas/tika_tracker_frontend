"""Phone sign-in with a one-time password (FR-REG-02). In demo mode the code is fixed and no SMS is sent."""
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.config import get_settings
from app.db import get_db
from app.models import Account, Otp, Person
from app.schemas.auth import OtpIn, OtpOut, TokenOut, VerifyIn
from app.security import hash_code, issue_token, phone_lookup_hash

router = APIRouter(prefix="/auth", tags=["auth"])
MAX_ATTEMPTS = 5
RESEND_AFTER = timedelta(seconds=30)
CODE_TTL = timedelta(minutes=10)


def _phone_hash(phone: str) -> str:
    try:
        return phone_lookup_hash(phone)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/otp", response_model=OtpOut)
def request_otp(body: OtpIn, db: Session = Depends(get_db)):
    s = get_settings()
    ph = _phone_hash(body.phone)
    code = s.demo_otp_code if s.demo_mode else f"{secrets.randbelow(10**6):06d}"
    now = clock.now(db)
    row = db.get(Otp, ph)
    if row is not None and row.expires_at > now:
        if row.expires_at - CODE_TTL + RESEND_AFTER > now:
            raise HTTPException(429, "Please wait 30 seconds before asking for a new code")
        # Wrong guesses still count against the new code until the old one would have expired.
    else:
        row = Otp(phone_hash=ph, attempts=0)
    row.code_hash, row.expires_at = hash_code(code), now + CODE_TTL
    db.merge(row)
    try:
        db.commit()
    except IntegrityError:  # two requests for the same phone at once: the other one already sent a code
        db.rollback()
        raise HTTPException(429, "Please wait 30 seconds before asking for a new code")
    # Real SMS delivery of the code is out of scope for the demo (SRS: "simulated in the demo").
    return OtpOut(sent=True, demo_code=code if s.demo_mode else None)


@router.post("/verify", response_model=TokenOut)
def verify_otp(body: VerifyIn, db: Session = Depends(get_db)):
    ph = _phone_hash(body.phone)
    row = db.get(Otp, ph)
    if row is None or row.expires_at < clock.now(db) or row.attempts >= MAX_ATTEMPTS:
        raise HTTPException(400, "Code expired. Ask for a new one.")
    if not secrets.compare_digest(row.code_hash, hash_code(body.code)):
        row.attempts += 1
        db.commit()
        raise HTTPException(400, "Wrong code")
    db.delete(row)
    account = db.scalars(select(Account).where(Account.phone_hash == ph)).one_or_none()
    is_new = account is None
    if is_new:
        # A new family account; its person record is created by POST /persons (self registration).
        account = Account(phone_hash=ph, role="family", display_name="New user")
        db.add(account)
        db.flush()
    person = db.get(Person, account.person_id) if account.person_id else None
    audit(db, f"{account.role}:{account.id}", "auth.verify")
    db.commit()
    return TokenOut(token=issue_token(str(account.id), account.role), role=account.role, new_account=is_new,
                    tika_id=person.tika_id if person else None, clinic_id=account.clinic_id,
                    agency_id=account.agency_id)
