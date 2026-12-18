"""Duplicate matcher (SRS 4.2, FR-REG-04). It only *flags* a possible second record; it never merges.

score = 0.5 x name similarity + 0.3 x date-of-birth match + 0.2 x parent-name similarity
When neither side has a parent name (most adults), the parent term is dropped and the other two are rescaled over 0.8,
otherwise an adult could never reach the 0.85 threshold. An exact hashed NID/BRN match is always "same person".
Pure functions here; the database lookup is in `find_candidates`.
"""
from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import date

import jellyfish
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Person, Relationship

THRESHOLD = 0.85

# ---------- Bangla -> Latin (enough for names; not a general transliterator) ----------
_VOWELS = {"অ": "o", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u", "ঊ": "u", "ঋ": "ri", "এ": "e", "ঐ": "oi", "ও": "o", "ঔ": "ou"}
_SIGNS = {"া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u", "ৃ": "ri", "ে": "e", "ৈ": "oi", "ো": "o", "ৌ": "ou"}
_CONS = {
    "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "ঙ": "ng", "চ": "ch", "ছ": "chh", "জ": "j", "ঝ": "jh", "ঞ": "n",
    "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh", "ণ": "n", "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n",
    "প": "p", "ফ": "f", "ব": "b", "ভ": "bh", "ম": "m", "য": "j", "র": "r", "ল": "l", "শ": "sh", "ষ": "sh",
    "স": "s", "হ": "h", "ড়": "r", "ঢ়": "rh", "য়": "y", "ৎ": "t", "ং": "ng", "ঃ": "h", "ঁ": "",
}
_HASANT = "্"


def transliterate(text: str) -> str:
    """Bangla script to a rough Latin spelling; Latin text passes through. A consonant carries an implicit 'o'
    unless a vowel sign or hasant follows, or it ends the word (as in spoken Bangla names)."""
    out: list[str] = []
    chars = list(unicodedata.normalize("NFC", text))
    for i, ch in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if ch in _CONS:
            out.append(_CONS[ch])
            if ch not in "ংঃঁৎ" and nxt not in _SIGNS and nxt != _HASANT and nxt not in ("", " ") and nxt in _CONS:
                out.append("o")
        elif ch in _SIGNS:
            out.append(_SIGNS[ch])
        elif ch in _VOWELS:
            out.append(_VOWELS[ch])
        elif ch == _HASANT:
            continue
        else:
            out.append(ch)
    return "".join(out)


# ---------- Spelling variants common in Bangladeshi names ----------
_VARIANTS = {
    "md": "mohammad", "mohd": "mohammad", "muhammad": "mohammad", "mohammed": "mohammad", "muhammed": "mohammad",
    "mohamad": "mohammad", "mohommod": "mohammad", "mohammod": "mohammad",
    "akhter": "akter", "aktar": "akter", "akhtar": "akter", "aktor": "akter", "akhtor": "akter",
    "hossain": "hossain", "hosain": "hossain", "hussain": "hossain", "husain": "hossain", "hosen": "hossain",
    "hossen": "hossain", "hosson": "hossain", "hoshen": "hossain",
    "rahman": "rahman", "rohman": "rahman", "rahaman": "rahman", "rehman": "rahman", "rohoman": "rahman",
    "begom": "begum", "begam": "begum", "bagum": "begum",
    "chowdhury": "chowdhury", "choudhury": "chowdhury", "chowdhuri": "chowdhury", "chaudhury": "chowdhury",
    "choudhuri": "chowdhury", "chowdhori": "chowdhury",
    "uddeen": "uddin", "uddine": "uddin", "uddun": "uddin",
    "islam": "islam", "islom": "islam", "eslam": "islam",
    "abdool": "abdul", "abdur": "abdul", "abdus": "abdul",
    "nushrat": "nusrat", "nusrath": "nusrat", "rafee": "rafi", "raffi": "rafi", "reena": "rina", "rena": "rina",
    "karin": "karim", "kareem": "karim", "fatema": "fatima", "fatma": "fatima", "ayesha": "aysha", "aisha": "aysha",
    "sultna": "sultana", "khatun": "khatun", "khatoon": "khatun", "kahtun": "khatun",
}
# Words that say who someone is, not their name ("Baby" for an unnamed newborn is kept: it is how cards write it).
_DROP = {"mst", "mosammat", "mosammot", "mrs", "mr", "sk", "sheikh"}


def _normalise_word(w: str) -> str:
    w = _VARIANTS.get(w, w)
    w = w.replace("ph", "f").replace("ee", "i").replace("oo", "u").replace("w", "o").replace("z", "j").replace("q", "k")
    w = re.sub(r"(.)\1+", r"\1", w)  # doubled letters: "hossain" == "hosain"
    return w


def normalise_name(name: str) -> str:
    latin = transliterate(name.lower())
    words = [w for w in re.findall(r"[a-z]+", latin) if w not in _DROP]
    return " ".join(sorted(_normalise_word(w) for w in words))


def name_similarity(a: str, b: str) -> float:
    na, nb = normalise_name(a), normalise_name(b)
    if not na or not nb:
        return 0.0
    whole = jellyfish.jaro_winkler_similarity(na, nb)
    # Also compare word by word, so a dropped middle name ("Rina Akter" vs "Rina Begum Akter") still scores well.
    wa, wb = na.split(), nb.split()
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    per_word = sum(max(jellyfish.jaro_winkler_similarity(s, l) for l in long_) for s in short) / len(short)
    return max(whole, per_word * (0.9 if len(short) < len(long_) else 1.0))


def dob_score(a: date, b: date) -> float:
    if a == b:
        return 1.0
    if a.year == b.year and (a.month, a.day) == (b.day, b.month):
        return 0.8  # day and month swapped on a card
    if abs((a - b).days) <= 31:
        return 0.5
    return 0.0


def best_name(names: list[str], other: list[str]) -> float:
    return max((name_similarity(x, y) for x in names for y in other), default=0.0)


@dataclass(frozen=True)
class Probe:
    names: list[str]            # the English and/or Bangla names typed
    dob: date
    parent_names: list[str]     # the registering parent's names, for a child
    id_hash: str | None = None  # salted NID/BRN hash


@dataclass(frozen=True)
class Candidate:
    person: Person
    score: float
    reason: str  # "id" | "name_dob"


def score(probe: Probe, names: list[str], dob: date, parent_names: list[str]) -> float:
    n, d = best_name(probe.names, names), dob_score(probe.dob, dob)
    if probe.parent_names and parent_names:
        return 0.5 * n + 0.3 * d + 0.2 * best_name(probe.parent_names, parent_names)
    return (0.5 * n + 0.3 * d) / 0.8


def find_candidates(db: Session, probe: Probe, limit: int = 3) -> list[Candidate]:
    """Exact ID-hash matches first, then name + DOB matches at or above the threshold.
    Only people born within a year of the probe are scored (one indexed query), plus any ID match."""
    lo, hi = date(probe.dob.year - 1, 1, 1), date(probe.dob.year + 1, 12, 31)
    conds = [Person.dob.between(lo, hi) & (Person.status == "active")]
    if probe.id_hash:  # an ID match counts whatever the record's status, so an ID can never be registered twice
        conds.append(or_(Person.nid_hash == probe.id_hash, Person.brn_hash == probe.id_hash))
    people = db.scalars(select(Person).where(or_(*conds))).all()
    if not people:
        return []
    # Parent names of every candidate in one query.
    ids = [p.id for p in people]
    parents: dict[uuid.UUID, list[str]] = {}
    for rel, parent in db.execute(select(Relationship, Person).join(Person, Person.id == Relationship.from_id)
                                  .where(Relationship.to_id.in_(ids), Relationship.type == "parent")).all():
        parents.setdefault(rel.to_id, []).extend([parent.name_en, parent.name_bn])
    out: list[Candidate] = []
    for p in people:
        if probe.id_hash and probe.id_hash in (p.nid_hash, p.brn_hash):
            out.append(Candidate(p, 1.0, "id"))
            continue
        pn = parents.get(p.id, []) + ([p.guardian_name] if p.guardian_name else [])
        s = score(probe, [p.name_en, p.name_bn], p.dob, pn)
        if s >= THRESHOLD:
            out.append(Candidate(p, round(s, 3), "name_dob"))
    out.sort(key=lambda c: (c.reason != "id", -c.score))
    return out[:limit]
