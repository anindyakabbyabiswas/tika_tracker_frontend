"""Read the child's name from the card header ON THIS MACHINE ONLY (NFR-PRV-02: no full names to external AI).
Order: local Ollama vision model -> local Tesseract (ben+eng) -> nothing (the user types the name).
Nothing here may call an external API. The guess only pre-fills an input the user can edit."""
from __future__ import annotations

import base64
import json
import logging
import re
import shutil
import subprocess
from urllib.parse import urlparse

import httpx

from app.config import get_settings

log = logging.getLogger("tika.name")
PROMPT = ('This is the top of a Bangladesh child vaccination card. Return JSON {"name": "<the child\'s name exactly as '
          'written>"} or {"name": ""} if there is no child\'s name. Nothing else.')
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _ollama(image: bytes) -> str | None:
    s = get_settings()
    if urlparse(s.ollama_url).hostname not in _LOCAL_HOSTS:
        log.error("OLLAMA_URL is not local; refusing to send a card header off this machine")
        return None
    r = httpx.post(f"{s.ollama_url.rstrip('/')}/api/generate", timeout=60.0, json={
        "model": s.ollama_vision_model, "prompt": PROMPT, "images": [base64.b64encode(image).decode()],
        "stream": False, "format": "json", "options": {"temperature": 0}})
    r.raise_for_status()
    return str(json.loads(r.json().get("response") or "{}").get("name", "")).strip() or None


def _tesseract(image: bytes) -> str | None:
    if not shutil.which("tesseract"):
        return None
    out = subprocess.run(["tesseract", "stdin", "stdout", "-l", "ben+eng", "--psm", "6"], input=image,
                         capture_output=True, timeout=30, check=False).stdout.decode("utf-8", "ignore")
    # A line like "Name: Rafi Akter" / "নাম: রাফি আক্তার"; otherwise give up rather than guess.
    m = re.search(r"(?:name|নাম|শিশুর নাম)\s*[:：\-]\s*(.+)", out, re.IGNORECASE)
    return m.group(1).strip()[:80] if m else None


def read_name(image: bytes | None) -> tuple[str | None, str]:
    """Returns (name guess, reader used: ollama | tesseract | none)."""
    if not image:
        return None, "none"
    mode = get_settings().name_reader
    if mode == "ollama":
        try:
            if name := _ollama(image):
                return name, "ollama"
        except Exception as e:  # noqa: BLE001 - Ollama not running or model missing: fall through
            log.info("ollama name reader unavailable (%s)", type(e).__name__)
    if mode in ("ollama", "tesseract"):
        try:
            if name := _tesseract(image):
                return name, "tesseract"
        except Exception as e:  # noqa: BLE001
            log.info("tesseract unavailable (%s)", type(e).__name__)
    return None, "none"
