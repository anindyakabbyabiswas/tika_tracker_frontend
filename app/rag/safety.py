"""Ask Tika guardrails that need no AI (FR-AST-04, NFR-PRV-02, SRS 4.3).

1. `emergency_screen`: Bangla + English phrases for danger signs happening *now* -> fixed "go to hospital" message,
   before any model runs. The AI classifier is a second layer that can only *add* emergencies, never remove them.
2. `redact`: phone numbers, NID/BRN-like digit runs, Tika IDs and known household names are removed before a
   question is sent to an external model.
3. `unsafe_output`: answers that give a medicine dose or a diagnosis are blocked and replaced by a referral.
The fixed texts below are written by the team, not by a model. They need a doctor's review (SRS 12.2).
"""
from __future__ import annotations

import re
import unicodedata

# ---------- 1. emergency screen ----------
# Each entry is a danger sign described as happening now. Kept deliberately broad: a false alarm costs a tap,
# a missed emergency costs much more.
_EMERGENCY_EN = [
    r"(can'?t|cannot|not able to|unable to|hard to|difficult(y)? (to )?|trouble) breath", r"not breathing", r"stopped breathing",
    r"short(ness)? of breath", r"gasping", r"(having|had) a (seizure|fit|convulsion)", r"seiz(ing|ure now)", r"convuls",
    r"fitting", r"unconscious", r"passed out", r"fainted", r"not waking", r"won'?t wake", r"unresponsive",
    r"turning (blue|purple)", r"blue lips", r"lips are blue", r"swollen (face|lips|tongue|throat)", r"throat (is )?(closing|swelling)",
    r"anaphyla", r"bleeding (heavily|a lot|won'?t stop|that won'?t stop)", r"won'?t stop bleeding",
    r"(dog|cat|monkey|animal|bat|jackal|fox) (bit|bite|scratch)", r"bitten by", r"\bbit (me|him|her|my)",
    r"(newborn|baby|infant).{0,30}(high )?(fever|temperature)", r"fever.{0,20}(newborn|baby|infant)", r"(very|high) fever.{0,20}(won'?t|not) (go|come) down",
    r"stiff neck", r"floppy", r"limp and", r"vomiting blood", r"chest pain", r"suicid", r"poison",
]
_EMERGENCY_BN = [
    r"শ্বাস (নিতে|নেওয়া).{0,10}(পারছে না|পারছেন না|পারছি না|কষ্ট|সমস্যা)", r"শ্বাসকষ্ট", r"নিঃশ্বাস (বন্ধ|নিচ্ছে না)", r"দম (বন্ধ|আটকে)",
    r"খিঁচুনি", r"খিচুনি", r"অজ্ঞান", r"জ্ঞান (নেই|হারিয়ে|ফিরছে না)", r"সাড়া দিচ্ছে না", r"নীল হয়ে",
    r"(মুখ|ঠোঁট|জিহ্বা|গলা) ফুলে", r"রক্ত(পাত)? (বন্ধ হচ্ছে না|থামছে না)", r"অনেক রক্ত",
    r"(কুকুর|বিড়াল|বিড়াল|বানর|বাদুড়|শিয়াল).{0,15}(কামড়|কামড়|আঁচড়|আচড়)", r"কামড়ে(ছে|দিয়েছে)", r"কামড়ে(ছে|দিয়েছে)",
    r"(নবজাতক|শিশুর|বাচ্চার).{0,25}(জ্বর|তাপমাত্রা)", r"প্রচণ্ড জ্বর", r"খুব জ্বর", r"ঘাড় শক্ত", r"রক্ত বমি", r"বুকে ব্যথা", r"বিষ(?!য)",  # বিষ = poison, but not বিষয় ("about")
]
def _norm(text: str) -> str:
    """Bangla letters such as ড় have two Unicode spellings; NFC makes patterns and input agree."""
    return unicodedata.normalize("NFC", text).replace("’", "'")


_BITE = re.compile(_norm(r"\b(bit|bite|bitten|scratch\w*)\b|কামড়|কামড়|আঁচড়|আচড়"), re.IGNORECASE)
_EMERGENCY = [re.compile(_norm(p), re.IGNORECASE) for p in _EMERGENCY_EN + _EMERGENCY_BN]


def emergency_screen(question: str) -> str | None:
    """Returns "bite" for an animal bite, "emergency" for another danger sign, else None."""
    q = _norm(question)
    for p in _EMERGENCY:
        if p.search(q):
            return "bite" if _BITE.search(p.pattern) and _BITE.search(q) else "emergency"
    return None


def emergency_message(kind: str, lang: str, number: str, helpline: str) -> str:
    if lang == "bn":
        base = (f"এটি জরুরি অবস্থা হতে পারে। এখনই নিকটস্থ হাসপাতালে যান অথবা {number}-এ ফোন করুন। "
                f"স্বাস্থ্য বাতায়ন: {helpline}।")
        if kind == "bite":
            base += " প্রাণীর কামড় বা আঁচড়ে দেরি করবেন না: আজই জলাতঙ্কের টিকার জন্য হাসপাতালে যান।"
        return base
    base = (f"This may be an emergency. Go to the nearest hospital now or call {number}. "
            f"Health helpline (Shastho Batayon): {helpline}.")
    if kind == "bite":
        base += " After an animal bite or scratch, do not wait: go to a hospital today for rabies vaccine."
    return base


# ---------- 2. redaction ----------
_DIGITS = re.compile(r"[+০-৯\d][০-৯\d\s\-]{8,}[০-৯\d]")
_TIKA = re.compile(r"TT-\d{4}-\d{4}", re.IGNORECASE)


def redact(text: str, names: list[str]) -> str:
    """Remove identifiers before text goes to an external model (NFR-PRV-02)."""
    out = _TIKA.sub("[id]", _norm(text))
    out = _DIGITS.sub("[number]", out)
    for name in sorted({n for full in names for n in [_norm(full), *_norm(full).split()] if len(n) >= 3}, key=len, reverse=True):
        out = re.sub(re.escape(name), "[name]", out, flags=re.IGNORECASE)
    return out


# ---------- 3. output checks ----------
_UNSAFE = [re.compile(_norm(p), re.IGNORECASE) for p in [
    r"\d+(\.\d+)?\s?(mg|mcg|ml|milligram|millilit|iu|units?)\b", r"(tablet|syrup|capsule)s?\b.{0,20}\b(times|daily|every)",
    r"\b(take|give)\b.{0,30}\b(paracetamol|ibuprofen|napa|antibiotic|aspirin)\b.{0,20}\d",
    r"\byou (have|probably have|likely have|are suffering from)\b", r"\b(he|she|they|your (child|son|daughter|baby|father|mother|husband|wife)) (has|have|probably has|may have|is suffering from) (an? )?"
    r"(infection|disease|meningitis|pneumonia|measles|polio|tetanus|rabies|diphtheria|pertussis|hepatitis|tuberculosis|tb|"
    r"flu|influenza|covid|dengue|typhoid|allergy|sepsis)",
    r"[০-৯\d]+\s?(মি\.?গ্রা|মিলিগ্রাম|এমজি|মিলি|এমএল)", r"(ট্যাবলেট|সিরাপ|ক্যাপসুল).{0,20}(বার|দিনে)",
    r"আপনার .{0,20}(রোগ|অসুখ) (হয়েছে|হয়েছে)", r"(তার|শিশুর|বাচ্চার) .{0,20}(রোগ|সংক্রমণ) (হয়েছে|হয়েছে)",
]]


def unsafe_output(answer: str) -> bool:
    return any(p.search(_norm(answer)) for p in _UNSAFE)


_SENTENCE = re.compile(r"(?<=[.!?।])\s+")
_CITE = re.compile(r"\[(\d+|R)\]")


def citations_ok(answer: str, allowed: set[str]) -> bool:
    """Every sentence of more than three words must cite at least one provided source, and only those."""
    for s in _SENTENCE.split(answer.strip()):
        if len(s.split()) <= 3:
            continue
        cites = _CITE.findall(s)
        if not cites or any(c not in allowed for c in cites):
            return False
    return bool(answer.strip())
