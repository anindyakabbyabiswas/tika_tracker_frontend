"""Accounts and sign-in (SRS 3.13): phone + password, one panel per role, lockout, password change.

OTP (FR-REG-02) is no longer a way to sign in: it only verifies the signed-in account's own phone, which a record
takeover needs (section 4.2). In demo mode the OTP code is fixed and no SMS is sent, and the sign-in pages may list
the seeded synthetic demo accounts with their shared password; signing in still goes through POST /auth/login.
"""
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import case, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.audit import audit
from app.config import get_settings
from app.db import get_db
from app.deps import Actor, current_actor
from app.models import Account, AdminUser, Organization, Otp, Person
from app.schemas.auth import (DemoAccountOut, DemoAccountsOut, LoginIn, MeAccountOut, OrgBrief, OtpOut, PasswordIn,
                              RegisterIn, TokenOut, VerifiedOut, VerifyIn)
from app.security import (decrypt_phone, encrypt_phone, hash_code, hash_password, issue_token, mask_phone, password_version,
                          normalise_phone, password_problem, phone_lookup_hash, verify_password)

router = APIRouter(prefix="/auth", tags=["auth"])
MAX_ATTEMPTS = 5
RESEND_AFTER = timedelta(seconds=30)
CODE_TTL = timedelta(minutes=10)
MAX_FAILED_LOGINS = 5
LOCK_FOR = timedelta(minutes=15)
PANEL_NAMES = {"family": "Family", "clinic": "Clinic", "employer": "Employer", "agency": "Pilgrimage agency", "admin": "Admin"}
WRONG = "Wrong phone number or password"


def _phone(phone: str) -> str:
    try:
        return normalise_phone(phone)
    except ValueError as e:
        raise HTTPException(422, str(e))


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _demo_only() -> None:
    if not get_settings().demo_mode:
        raise HTTPException(404, "Not found")


# ---------- FR-ACC-01: create an account ----------

@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    phone = _phone(body.phone)
    if (problem := password_problem(body.password, phone)) is not None:
        raise HTTPException(422, problem)
    account = Account(phone_hash=phone_lookup_hash(phone), phone_enc=encrypt_phone(phone), role=body.role,
                      display_name=body.display_name.strip(), password_hash=hash_password(body.password))
    db.add(account)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this phone number already exists. Sign in instead.")
    audit(db, f"{account.role}:{account.id}", "auth.register", None, _ip(request))
    db.commit()
    return TokenOut(token=issue_token(str(account.id), account.role, password_version(account.password_changed_at)), role=account.role)


# ---------- FR-ACC-02/04: sign in to one panel ----------

def _count_failure(db: Session, account: Account, label: str, ip: str | None) -> None:
    """One more wrong password; the fifth locks the account for 15 minutes. A single atomic UPDATE, so concurrent
    attempts cannot skip the counter and no row lock is held while passwords are hashed."""
    now = datetime.now(timezone.utc)
    locks = Account.failed_logins + 1 >= MAX_FAILED_LOGINS
    row = db.execute(update(Account).where(Account.id == account.id)
                     .values(failed_logins=case((locks, 0), else_=Account.failed_logins + 1),
                             locked_until=case((locks, now + LOCK_FOR), else_=Account.locked_until))
                     .returning(Account.locked_until)).one()
    audit(db, label, "auth.login.lock" if row.locked_until and row.locked_until > now else "auth.login.failed", None, ip)
    db.commit()


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = _ip(request)
    try:
        ph = phone_lookup_hash(body.phone)
    except ValueError:
        ph = None
    account = db.scalars(select(Account).where(Account.phone_hash == ph)).one_or_none() if ph else None
    # Demo accounts sign in only while demo mode is on (their password is public in the repo).
    if account is not None and account.is_demo and not get_settings().demo_mode:
        account = None
    ok = verify_password(body.password, account.password_hash if account else None)   # same cost either way
    if account is None:
        audit(db, "anonymous", "auth.login.failed.unknown", None, ip)   # probes are visible; no phone stored
        db.commit()
        raise HTTPException(401, WRONG)
    label = f"{account.role}:{account.id}"
    if account.locked_until is not None and account.locked_until > datetime.now(timezone.utc):
        audit(db, label, "auth.login.locked", None, ip)
        db.commit()
        raise HTTPException(423, "Too many wrong passwords. Try again in 15 minutes.")
    if not ok:
        _count_failure(db, account, label, ip)
        raise HTTPException(401, WRONG)
    account.failed_logins, account.locked_until = 0, None
    if account.role != body.panel:
        audit(db, label, f"auth.login.wrong_panel:{body.panel}", None, ip)
        db.commit()
        raise HTTPException(403, f"This account belongs to the {PANEL_NAMES[account.role]} panel. Sign in there.")
    audit(db, label, "auth.login", None, ip)
    db.commit()
    return TokenOut(token=issue_token(str(account.id), account.role, password_version(account.password_changed_at)), role=account.role)


# ---------- FR-ACC-04: who is signed in ----------

@router.get("/me", response_model=MeAccountOut)
def me(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    acc = actor.account
    person = db.get(Person, acc.person_id) if acc.person_id else None
    org = None
    if acc.org_id is not None:
        org = db.get(Organization, acc.org_id)
    elif acc.clinic_id or acc.agency_id:
        col, val = (Organization.clinic_id, acc.clinic_id) if acc.clinic_id else (Organization.agency_id, acc.agency_id)
        org = db.scalar(select(Organization).where(col == val))
    admin = db.get(AdminUser, acc.id) if acc.role == "admin" else None
    phone = decrypt_phone(acc.phone_enc) if acc.phone_enc else None
    return MeAccountOut(display_name=acc.display_name, role=acc.role, phone_masked=mask_phone(phone) if phone else None,
                        phone_verified=acc.phone_verified_at is not None, tika_id=person.tika_id if person else None,
                        clinic_id=acc.clinic_id, agency_id=acc.agency_id, admin_role=admin.admin_role if admin else None,
                        org=OrgBrief(id=str(org.id), type=org.type, name=org.name, status=org.status) if org else None,
                        created_at=acc.created_at)


# ---------- FR-ACC-07: change password ----------

@router.post("/password", response_model=TokenOut)
def change_password(body: PasswordIn, request: Request, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    acc = actor.account
    if acc.locked_until is not None and acc.locked_until > datetime.now(timezone.utc):
        raise HTTPException(423, "Too many wrong passwords. Try again in 15 minutes.")
    if not verify_password(body.current_password, acc.password_hash):
        _count_failure(db, acc, actor.label, _ip(request))   # same lockout as sign-in
        raise HTTPException(403, "The current password is wrong")
    phone = decrypt_phone(acc.phone_enc) if acc.phone_enc else None
    if (problem := password_problem(body.new_password, phone)) is not None:
        raise HTTPException(422, problem)
    acc.password_hash = hash_password(body.new_password)
    # Whole seconds: tokens carry iat in seconds, and every token issued before this moment stops working.
    acc.password_changed_at = datetime.now(timezone.utc)
    acc.failed_logins = 0
    audit(db, actor.label, "auth.password.changed", None, _ip(request))
    db.commit()
    # Older tokens carry the old password version and stop working; this one carries the new version.
    return TokenOut(token=issue_token(str(acc.id), acc.role, password_version(acc.password_changed_at)), role=acc.role)


# ---------- FR-ACC-06: demo accounts list (demo mode only) ----------

@router.get("/demo-accounts", response_model=DemoAccountsOut, dependencies=[Depends(_demo_only)])
def demo_accounts(panel: str | None = None, db: Session = Depends(get_db)):
    """The seeded synthetic accounts and their shared demo password, so a presenter can pick one on the sign-in
    page. Signing in still goes through POST /auth/login."""
    q = select(Account).where(Account.is_demo.is_(True)).order_by(Account.role, Account.display_name)
    if panel:
        q = q.where(Account.role == panel)
    out = []
    for acc in db.scalars(q):
        if acc.phone_enc is None:
            continue
        detail = None
        if acc.role == "admin" and (a := db.get(AdminUser, acc.id)) is not None:
            detail = a.admin_role
        elif acc.org_id is not None and (o := db.get(Organization, acc.org_id)) is not None:
            detail = o.name
        out.append(DemoAccountOut(phone="0" + decrypt_phone(acc.phone_enc).removeprefix("+880"),
                                  display_name=acc.display_name, role=acc.role, detail=detail))
    return DemoAccountsOut(password=get_settings().demo_password, accounts=out)


# ---------- FR-REG-02: verify the signed-in account's own phone ----------

@router.post("/otp", response_model=OtpOut)
def request_otp(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    s = get_settings()
    acc = actor.account
    if acc.phone_enc is None:
        raise HTTPException(409, "This account has no phone number to verify")
    ph = acc.phone_hash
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


@router.post("/verify", response_model=VerifiedOut)
def verify_otp(body: VerifyIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    acc = db.scalars(select(Account).where(Account.id == actor.account.id).with_for_update()).one()
    row = db.get(Otp, acc.phone_hash)
    if row is None or row.expires_at < clock.now(db) or row.attempts >= MAX_ATTEMPTS:
        raise HTTPException(400, "Code expired. Ask for a new one.")
    if not secrets.compare_digest(row.code_hash, hash_code(body.code)):
        row.attempts += 1
        db.commit()
        raise HTTPException(400, "Wrong code")
    db.delete(row)
    acc.phone_verified_at = clock.now(db)
    audit(db, actor.label, "auth.phone_verified")
    db.commit()
    return VerifiedOut(phone_verified=True)
