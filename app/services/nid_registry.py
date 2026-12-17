"""Does the government record say this mobile number is registered to this NID? Used only to let an adult take over
a record a relative created (services.registration.claimable). The caller has already proved the phone by OTP.

- "demo": reads `tika.demo_sim_registry`, synthetic salted-hash pairs from the seed. Nothing leaves this machine.
- "none": always "unknown", so only the stored-phone route works.
- Production: call the official phone-NID verification service here (to be arranged with the authority; needs a
  legal basis and the person's consent). Send only what that service requires, never to an AI provider.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DemoSimRegistry
from app.security import phone_lookup_hash


def phone_registered_to(db: Session, phone: str, nid_hash: str) -> bool:
    mode = get_settings().nid_registry
    if mode == "demo":
        row = db.get(DemoSimRegistry, phone_lookup_hash(phone))
        return row is not None and row.nid_hash == nid_hash
    return False
