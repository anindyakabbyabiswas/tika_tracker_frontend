"""SMS delivery (FR-REM-01, SRS 6.3). Every message is a Reminder row, which is also the on-screen SMS log.
Provider "log" records only (no phone gets it). Provider "twilio" also sends through the Twilio API (trial: only to
verified numbers). A failed send keeps the row with status "failed" so the log shows it."""
from __future__ import annotations

import logging

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Person, Reminder
from app.security import decrypt_phone

log = logging.getLogger("tika.sms")
logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO line would log the request URL


def _to_e164(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    return f"+880{digits[1:]}" if digits.startswith("01") else f"+{digits}"


def deliver(db: Session, r: Reminder) -> None:
    s = get_settings()
    r.attempt += 1
    if s.sms_provider != "twilio":
        r.status, r.provider_ref = "sent", "log"
        return
    recipient = db.get(Person, r.recipient_id)
    if recipient is None or not recipient.phone_enc:
        r.status, r.provider_ref = "not_sent", "no-phone"
        return
    try:
        res = httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{s.twilio_account_sid}/Messages.json",
                         auth=(s.twilio_account_sid, s.twilio_auth_token), timeout=10,
                         data={"From": s.twilio_from, "To": _to_e164(decrypt_phone(recipient.phone_enc)),
                               "Body": r.body_bn if recipient.language == "bn" else r.body_en})
        res.raise_for_status()
        r.status, r.provider_ref = "sent", res.json().get("sid")
    except Exception as e:  # noqa: BLE001 - never log the number or body
        log.warning("twilio send failed (%s)", type(e).__name__)
        r.status, r.provider_ref = "failed", "twilio"
