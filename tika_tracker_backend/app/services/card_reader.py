"""Read dose rows from the cropped dose table of a paper EPI card (FR-OCR-01..03, SRS 4.1).

Only the crop the user drew around the dose table is sent to the vision model; the header with the child's name is
read locally (services.name_reader). Output rows are normalised here: vaccine names to rules codes, dates to ISO,
Bangla digits to Latin. An unknown vaccine gets code None and the user must pick one before saving.
If no provider is available the seeded demo result is returned, marked provider="sample" (NFR-AVL-01).
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date

from app.services.llm import Image, ProviderUnavailable, generate, parse_json

log = logging.getLogger("tika.card")
LOW_CONFIDENCE = 0.8

PROMPT = """You read a cropped photo of the dose table from a Bangladesh EPI vaccination card. The text may be Bangla,
English or both, handwritten or stamped. Return JSON only:
{"rows": [{"vaccine": "<name as written>", "dose": "<dose number as written, e.g. 1, 2, 0, booster>",
"date": "<date as written>", "place": "<clinic name if written, else empty>",
"confidence": {"vaccine": 0-1, "dose": 0-1, "date": 0-1}}]}
One row per dose that has a date filled in. Skip empty boxes. Do not guess a missing date. Do not add anything else."""

# Names on Bangladeshi cards -> codes in app/rules/schedule.v1.json
ALIASES: list[tuple[str, str]] = [
    (r"\bbcg\b|বিসিজি", "BCG"),
    (r"penta|পেন্টা|dpt.?hep|hib", "PENTA"),
    (r"\bopv\b|polio|পোলিও|ওপিভি", "OPV"),
    (r"\bpcv\b|pneumo|নিউমো|পিসিভি", "PCV"),
    (r"\bf?ipv\b|আইপিভি", "FIPV"),
    (r"\bmr\b|measles|rubella|হাম|এমআর", "MR"),
    (r"\btt\b|\btd\b|tetanus|টিটি|টিডি", "TD"),
    (r"\bhpv\b|এইচপিভি", "HPV"),
    (r"rabies|জলাতঙ্ক|arv", "RABIES"),
    (r"influenza|\bflu\b|ফ্লু", "FLU"),
    (r"mening|acwy", "MEN_ACWY"),
]
_BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


@dataclass
class Row:
    vaccine_text: str
    vaccine_code: str | None
    dose_no: int | None
    date: date | None
    place: str
    confidence: dict[str, float] = field(default_factory=dict)


@dataclass
class ScanResult:
    rows: list[Row]
    provider: str  # gemini | openrouter | sample


def vaccine_code(text: str) -> str | None:
    t = text.lower()
    for pattern, code in ALIASES:
        if re.search(pattern, t):
            return code
    return None


def parse_date(text: str) -> date | None:
    t = text.translate(_BN).strip().lower()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        y, mo, d = map(int, m.groups())
    elif m := re.search(r"(\d{1,2})[./\- ]+(\d{1,2})[./\- ]+(\d{2,4})", t):
        d, mo, y = map(int, m.groups())  # Bangladesh writes day first
    elif m := re.search(r"(\d{1,2})[ \-]*([a-z]{3})[a-z]*[ \-,]*(\d{2,4})", t):
        d, y = int(m.group(1)), int(m.group(3))
        mo = _MONTHS.get(m.group(2), 0)
    else:
        return None
    if y < 100:
        y += 2000 if y < 50 else 1900
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def dose_number(text: str, code: str | None) -> int | None:
    t = str(text).translate(_BN).lower()
    m = re.search(r"\d+", t)
    if m is None:
        return 1 if code in ("BCG", "HPV", "MEN_ACWY") else None
    n = int(m.group())
    # Cards number OPV from 0 (the birth dose), as the rules file does; other vaccines start at 1.
    from app.services.doses import vaccine_doses
    return n if n in vaccine_doses().get(code or "", ()) else max(n, 1)


def _conf(v: object) -> float:
    try:
        return max(0.0, min(1.0, float(v)))
    except (TypeError, ValueError):
        return 0.0


def normalise(raw: dict) -> list[Row]:
    rows = []
    for r in raw.get("rows", [])[:30]:
        text = str(r.get("vaccine", ""))[:60]
        code = vaccine_code(text)
        conf = r.get("confidence") or {}
        rows.append(Row(vaccine_text=text, vaccine_code=code, dose_no=dose_number(r.get("dose", ""), code),
                        date=parse_date(str(r.get("date", ""))), place=str(r.get("place", ""))[:80],
                        confidence={k: _conf(conf.get(k)) for k in ("vaccine", "dose", "date")}))
    return rows


# The stage fallback card: the first infant doses, dated from the person's birth with the due ages in the rules file,
# so the sample always fits the person shown. (vaccine on card, code, dose, confidence of the date)
SAMPLE_CARD = [("BCG", "BCG", 1, 0.95), ("OPV", "OPV", 0, 0.93), ("Pentavalent", "PENTA", 1, 0.92),
               ("OPV", "OPV", 1, 0.90), ("PCV", "PCV", 1, 0.91), ("Pentavalent", "PENTA", 2, 0.74)]   # one date to check
SAMPLE_PLACE = "Mugda Ward 7 Clinic"


def sample_rows(dob: date | None = None, today: date | None = None) -> list[Row]:
    """The seeded demo card (synthetic), used when no AI provider answers (NFR-AVL-01)."""
    from datetime import timedelta
    from app.rules.engine import load_rules
    due = {(s["vaccine"], d["no"]): d.get("min_age_days", 0) for s in load_rules()["series"] for d in s["doses"]}
    today = today or date.today()
    born = dob or today - timedelta(days=365)
    rows = [Row(text, code, no, born + timedelta(days=due[(code, no)]), SAMPLE_PLACE,
                {"vaccine": 0.96, "dose": 0.94, "date": conf}) for text, code, no, conf in SAMPLE_CARD]
    return [r for r in rows if r.date <= today]   # a young baby's card holds only the doses already given


def read_dose_table(image: bytes, mime: str, dob: date | None = None, today: date | None = None) -> ScanResult:
    try:
        result = generate(PROMPT, images=[Image(image, mime)], json_out=True)
        return ScanResult(normalise(parse_json(result.text)), result.provider)
    except (ProviderUnavailable, ValueError) as e:
        log.warning("card reader fallback to sample (%s)", type(e).__name__)
        return ScanResult(sample_rows(dob, today), "sample")
