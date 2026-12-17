"""The household as seen by one family member (FR-FAM-01): everyone whose record they may open, how each
person relates to them, and the generation / parent / spouse links the family tree needs."""
from __future__ import annotations

import uuid
from collections import deque
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Person, Relationship
from app.services.permissions import age_years

_GEN_STEP = {"parent": 1, "child": -1, "spouse": 0, "sibling": 0}


def _gendered(sex: str, male: str, female: str, neutral: str) -> str:
    return male if sex == "M" else female if sex == "F" else neutral


def relations(db: Session, me: uuid.UUID, people: dict[uuid.UUID, Person]) -> dict:
    """Returns, for each person id: relation, generation, parents (ids), spouse (id), caregiver flags."""
    ids = list(people)
    rows = db.scalars(select(Relationship).where(Relationship.from_id.in_(ids), Relationship.to_id.in_(ids))).all()
    edges: dict[uuid.UUID, list[tuple[uuid.UUID, str]]] = {i: [] for i in ids}
    for r in rows:
        edges[r.from_id].append((r.to_id, r.type))

    def has(a: uuid.UUID, b: uuid.UUID, t: str) -> bool:
        return (b, t) in edges.get(a, [])

    my_spouses = [b for b, t in edges[me] if t == "spouse"]

    # Generations by walking parent/child/spouse/sibling links out from me (me = 1).
    gen = {me: 1}
    queue = deque([me])
    while queue:
        a = queue.popleft()
        for b, t in edges[a]:
            if t in _GEN_STEP and b not in gen:
                gen[b] = gen[a] + _GEN_STEP[t]
                queue.append(b)
    low = min(gen.values())

    out = {}
    for pid, p in people.items():
        if pid == me:
            rel = "self"
        elif has(me, pid, "spouse"):
            rel = _gendered(p.sex, "husband", "wife", "spouse")
        elif has(me, pid, "parent"):
            rel = _gendered(p.sex, "son", "daughter", "child")
        elif has(me, pid, "child"):
            rel = _gendered(p.sex, "father", "mother", "parent")
        elif any(has(pid, s, "parent") for s in my_spouses):
            rel = _gendered(p.sex, "father_in_law", "mother_in_law", "parent_in_law")
        elif has(me, pid, "sibling"):
            rel = _gendered(p.sex, "brother", "sister", "sibling")
        elif has(me, pid, "caregiver"):
            rel = "cared_for"
        elif has(me, pid, "cared_for"):
            rel = "caregiver"
        else:
            rel = "linked"
        out[pid] = {
            "relation": rel,
            "generation": gen.get(pid, 1) - low,
            "parents": [a for a in ids if has(a, pid, "parent")],
            "spouse": next((b for b, t in edges[pid] if t == "spouse"), None),
            "i_am_caregiver": has(me, pid, "caregiver"),
            "is_caregiver_of_me": has(pid, me, "caregiver"),
        }
    return out


def age_parts(dob: date, today: date) -> tuple[int, int]:
    return age_years(dob, today), (today - dob).days
