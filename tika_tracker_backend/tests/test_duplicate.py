"""Duplicate matcher (SRS 4.2): unit cases plus a 200-pair synthetic set with common Bangla spelling variants.
Targets from the plan: precision >= 0.9, recall >= 0.85 at the 0.85 threshold. All names are synthetic."""
import random
from datetime import date, timedelta

from app.services.duplicate import THRESHOLD, Probe, dob_score, name_similarity, normalise_name, score, transliterate


def test_transliterate_bangla_names():
    assert normalise_name("রিনা আক্তার") == normalise_name("Rina Akter")
    assert transliterate("রাফি") == "rafi"


def test_variants_normalise_to_same_name():
    assert normalise_name("Md. Hossain") == normalise_name("Mohammad Hosain")
    assert normalise_name("Mst. Rina Akhter") == normalise_name("Rina Akter")


def test_dob_score():
    d = date(2017, 3, 4)
    assert dob_score(d, d) == 1.0
    assert dob_score(d, date(2017, 4, 3)) == 0.8
    assert dob_score(d, date(2019, 3, 4)) == 0.0


def test_same_name_different_year_is_not_flagged():
    p = Probe(["Rafi Akter"], date(2017, 3, 4), [])
    assert score(p, ["Rafi Akter"], date(2012, 3, 4), []) < THRESHOLD


# ---------- 200 synthetic pairs ----------
FIRST = ["Rina", "Rafi", "Nusrat", "Karim", "Abdul", "Sadia", "Mahir", "Sumaiya", "Nabil", "Ayesha", "Tanim", "Farhan",
         "Jannat", "Rehana", "Shila", "Habib", "Jamal", "Rokeya", "Tania", "Imran", "Shirin", "Kamal", "Selina", "Arif"]
LAST = ["Akter", "Hossain", "Rahman", "Islam", "Begum", "Chowdhury", "Uddin", "Khatun", "Ahmed", "Kabir"]
BN = {"Rina": "রিনা", "Rafi": "রাফি", "Karim": "করিম", "Akter": "আক্তার", "Hossain": "হোসেন", "Rahman": "রহমান",
      "Islam": "ইসলাম", "Begum": "বেগম", "Sadia": "সাদিয়া", "Nabil": "নাবিল", "Kamal": "কামাল", "Jamal": "জামাল"}
SPELL = {"Akter": ["Akhter", "Aktar"], "Hossain": ["Hosain", "Hussain", "Hossen"], "Rahman": ["Rohman", "Rahaman"],
         "Chowdhury": ["Choudhury", "Chowdhuri"], "Begum": ["Begom"], "Uddin": ["Uddeen"], "Khatun": ["Khatoon"],
         "Rafi": ["Rafee"], "Rina": ["Reena"], "Ayesha": ["Aisha"], "Karim": ["Kareem"]}


def _variant(rng: random.Random, first: str, last: str) -> list[str]:
    kind = rng.randrange(4)
    if kind == 0 and first in BN and last in BN:
        return [f"{BN[first]} {BN[last]}"]                         # typed in Bangla
    if kind == 1:
        return [f"{rng.choice(SPELL.get(first, [first]))} {rng.choice(SPELL.get(last, [last]))}"]
    if kind == 2:
        return [f"{'Md.' if rng.random() < .5 else 'Mst.'} {first} {last}"]  # title prefix
    return [f"{first.lower()} {last.upper()}"]                      # case only


def _pairs():
    rng = random.Random(42)
    base = date(1950, 1, 1)
    pairs = []
    for _ in range(100):  # same person, different spelling
        f, l, dob = rng.choice(FIRST), rng.choice(LAST), base + timedelta(days=rng.randrange(27000))
        pairs.append((Probe(_variant(rng, f, l), dob, []), [f"{f} {l}"], dob, True))
    for i in range(100):  # different people
        f, l, dob = rng.choice(FIRST), rng.choice(LAST), base + timedelta(days=rng.randrange(27000))
        if i % 2:   # same name, born years apart (a namesake)
            other, odob = f"{f} {l}", dob + timedelta(days=rng.randrange(400, 9000))
        else:       # different first name, same surname, close birth date (siblings, neighbours)
            f2 = rng.choice([x for x in FIRST if x != f])
            other, odob = f"{f2} {l}", dob + timedelta(days=rng.randrange(0, 20))
        pairs.append((Probe([f"{f} {l}"], dob, []), [other], odob, False))
    return pairs


def test_synthetic_pair_set_meets_targets():
    tp = fp = fn = 0
    for probe, names, dob, same in _pairs():
        flagged = score(probe, names, dob, []) >= THRESHOLD
        tp += flagged and same
        fp += flagged and not same
        fn += (not flagged) and same
    precision, recall = tp / (tp + fp), tp / (tp + fn)
    print(f"duplicate matcher: precision={precision:.2f} recall={recall:.2f} (tp={tp} fp={fp} fn={fn})")
    assert precision >= 0.9 and recall >= 0.85


def test_bangla_and_english_names_match():
    assert name_similarity("রাফি আক্তার", "Rafi Akter") > 0.9
