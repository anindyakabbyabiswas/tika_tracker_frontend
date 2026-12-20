"""Seed data for the vaccine catalogue (SRS 3.15). Everything here is a *draft*: the content reviewer approves
each entry before users see it (FR-VAC-06). Medical facts come from sources listed below and are intentionally
short — they are enough to let the catalogue tables exist, be browsed in an admin review UI and be approved.
The Bangladesh class on every vaccine comes from the open points in SRS 12.2 and must still be verified against
current DGHS/EPI documents.
"""
from __future__ import annotations
from datetime import date

from sqlalchemy.orm import Session

from app.models import Disease, Source, Vaccine, VaccineAntigen, VaccineProduct, VaccineSource


# ------------------------------------------------------------- sources that back the catalogue
SOURCES = [
    # key -> (organisation, title, url, published_on, guideline_version, country, checked_on)
    ("dghs_epi", "DGHS Bangladesh", "National EPI schedule and routine vaccines", "https://old.dghs.gov.bd/", date(2024, 1, 1), "2024", "BD", date(2026, 12, 20)),
    ("who_ipp", "WHO", "Immunization, vaccines and biologicals — position papers", "https://www.who.int/teams/immunization-vaccines-and-biologicals/policies/position-papers", date(2023, 1, 1), "rolling", None, date(2026, 12, 20)),
    ("unicef_bd", "UNICEF", "Immunization resources (Bangladesh)", "https://www.unicef.org/bangladesh/en/health", date(2024, 1, 1), "current", "BD", date(2026, 12, 20)),
    ("who_rabies", "WHO", "Rabies vaccines: WHO position paper", "https://www.who.int/publications/i/item/who-wer-9316", date(2018, 4, 20), "2018", None, date(2026, 12, 20)),
    ("saudi_hajj", "Saudi Ministry of Health", "Health requirements for Hajj and Umrah", "https://www.moh.gov.sa/en/Hajj/HealthGuidelines/", date(2024, 1, 1), "yearly", "SA", date(2026, 12, 20)),
    ("cdc_pink", "CDC", "Pinkbook — epidemiology and prevention of vaccine-preventable diseases (supplementary)", "https://www.cdc.gov/vaccines/pubs/pinkbook/", date(2021, 8, 1), "14th edition", "US", date(2026, 12, 20)),
]

# ------------------------------------------------------------- diseases
DISEASES = [
    # code, name_en, name_bn
    ("tuberculosis", "Tuberculosis", "যক্ষ্মা"),
    ("hepatitis_b", "Hepatitis B", "হেপাটাইটিস বি"),
    ("hepatitis_a", "Hepatitis A", "হেপাটাইটিস এ"),
    ("diphtheria", "Diphtheria", "ডিপথেরিয়া"),
    ("pertussis", "Pertussis (whooping cough)", "হুপিং কাশি"),
    ("tetanus", "Tetanus", "ধনুষ্টঙ্কার"),
    ("hib", "Haemophilus influenzae type b disease", "এইচআইবি"),
    ("polio", "Poliomyelitis", "পোলিও"),
    ("pneumococcal", "Pneumococcal disease", "নিউমোকক্কাল রোগ"),
    ("measles", "Measles", "হাম"),
    ("mumps", "Mumps", "মাম্পস"),
    ("rubella", "Rubella", "রুবেলা"),
    ("varicella", "Varicella (chickenpox)", "চিকেন পক্স"),
    ("rotavirus", "Rotavirus gastroenteritis", "রোটাভাইরাস ডায়রিয়া"),
    ("typhoid", "Typhoid fever", "টাইফয়েড"),
    ("cholera", "Cholera", "কলেরা"),
    ("hpv", "Human papillomavirus infection and HPV-related cancers", "এইচপিভি সংক্রমণ ও সম্পর্কিত ক্যান্সার"),
    ("influenza", "Seasonal influenza", "ইনফ্লুয়েঞ্জা"),
    ("meningococcal", "Meningococcal disease", "মেনিনজাইটিস"),
    ("rabies", "Rabies", "জলাতঙ্ক"),
    ("yellow_fever", "Yellow fever", "ইয়েলো ফিভার"),
    ("japanese_encephalitis", "Japanese encephalitis", "জাপানি এনসেফালাইটিস"),
    ("covid19", "COVID-19", "কোভিড-১৯"),
    ("rsv", "Respiratory syncytial virus disease", "আরএসভি"),
    ("zoster", "Herpes zoster (shingles)", "হারপিস জোস্টার"),
    ("dengue", "Dengue", "ডেঙ্গু"),
    ("malaria", "Malaria", "ম্যালেরিয়া"),
    ("mpox", "Mpox", "এমপক্স"),
    ("ebola", "Ebola virus disease", "ইবোলা"),
]

# ------------------------------------------------------------- vaccines (drafts)
# (code, name_en, name_bn, generic, abbr, category, bd_class, route, dose_amount, dose_unit,
#  schedule_series ids in rules file, antigens [disease_code], sources [key, field_group], purpose_en)
VACCINES = [
    # Bangladesh national programme
    {
        "code": "BCG", "name_en": "BCG vaccine", "name_bn": "বিসিজি টিকা", "generic": "BCG", "abbr": "BCG",
        "category": "childhood", "bd_class": "epi", "route": "intradermal", "dose_amount": 0.05, "dose_unit": "mL",
        "series": ["bcg"], "antigens": [("tuberculosis", "live attenuated M. bovis BCG")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Protects infants against severe forms of tuberculosis, especially miliary TB and TB meningitis.",
    },
    {
        "code": "PENTA", "name_en": "Pentavalent vaccine (DTP-HepB-Hib)", "name_bn": "পেন্টাভ্যালেন্ট টিকা",
        "generic": "Pentavalent", "abbr": "DTP-HepB-Hib", "category": "combination", "bd_class": "epi",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": ["penta"],
        "antigens": [("diphtheria", "Diphtheria toxoid"), ("pertussis", "Whole-cell pertussis"),
                     ("tetanus", "Tetanus toxoid"), ("hepatitis_b", "HBsAg"), ("hib", "Hib conjugate")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "One vaccine that protects infants against five diseases in a single injection.",
    },
    {
        "code": "OPV", "name_en": "Oral poliovirus vaccine", "name_bn": "ওরাল পোলিও ভ্যাকসিন",
        "generic": "OPV", "abbr": "OPV", "category": "childhood", "bd_class": "epi",
        "route": "oral", "dose_amount": 2.0, "dose_unit": "drops",
        "series": ["opv"], "antigens": [("polio", "Live attenuated poliovirus")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Protects children against poliomyelitis; dose 0 at birth and the primary doses with Pentavalent.",
    },
    {
        "code": "FIPV", "name_en": "Fractional inactivated polio vaccine", "name_bn": "এফআইপিভি",
        "generic": "fIPV", "abbr": "fIPV", "category": "childhood", "bd_class": "epi",
        "route": "intradermal", "dose_amount": 0.1, "dose_unit": "mL",
        "series": ["fipv"], "antigens": [("polio", "Inactivated poliovirus")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Injectable polio vaccine used alongside OPV in the current Bangladesh schedule.",
    },
    {
        "code": "PCV", "name_en": "Pneumococcal conjugate vaccine", "name_bn": "পিসিভি",
        "generic": "PCV", "abbr": "PCV", "category": "childhood", "bd_class": "epi",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": ["pcv"], "antigens": [("pneumococcal", "Conjugated capsular polysaccharides")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Protects against pneumococcal pneumonia, meningitis and bloodstream infection.",
    },
    {
        "code": "MR", "name_en": "Measles-rubella vaccine", "name_bn": "এমআর টিকা",
        "generic": "MR", "abbr": "MR", "category": "childhood", "bd_class": "epi",
        "route": "subcutaneous", "dose_amount": 0.5, "dose_unit": "mL",
        "series": ["mr"], "antigens": [("measles", "Live attenuated measles"), ("rubella", "Live attenuated rubella")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Protects against measles and rubella in the EPI schedule.",
    },
    {
        "code": "TD", "name_en": "Tetanus-diphtheria vaccine", "name_bn": "টিডি টিকা",
        "generic": "Td", "abbr": "Td", "category": "adult", "bd_class": "epi",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": ["td_women"], "antigens": [("tetanus", "Tetanus toxoid"), ("diphtheria", "Diphtheria toxoid")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Five-dose Td schedule for women of child-bearing age (15–49) in the EPI programme.",
    },
    {
        "code": "HPV", "name_en": "Human papillomavirus vaccine", "name_bn": "এইচপিভি টিকা",
        "generic": "HPV", "abbr": "HPV", "category": "adolescent", "bd_class": "epi",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": ["hpv_girls"], "antigens": [("hpv", "HPV virus-like particles")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Protects against HPV infection and HPV-related cancers (campaign started 2023).",
    },
    {
        "code": "TCV", "name_en": "Typhoid conjugate vaccine", "name_bn": "টাইফয়েড কনজুগেট টিকা",
        "generic": "TCV", "abbr": "TCV", "category": "childhood", "bd_class": "epi",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": [], "antigens": [("typhoid", "Vi conjugate")],
        "sources": [("dghs_epi", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Reported introduction into the Bangladesh schedule from August 2026 — confirm the age and catch-up in SRS 12.2.",
    },
    # Rabies — PEP and PrEP are two entries (FR-VAC-07)
    {
        "code": "RABIES", "name_en": "Rabies vaccine (post-exposure prophylaxis)", "name_bn": "জলাতঙ্ক টিকা (এক্সপোজারের পর)",
        "generic": "Rabies PEP", "abbr": "Rabies PEP", "category": "special_risk", "bd_class": "recommended",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": ["rabies_pep"], "antigens": [("rabies", "Inactivated rabies virus")],
        "sources": [("who_rabies", "schedule"), ("dghs_epi", "schedule")],
        "purpose_en": "Prevents rabies after a bite from an animal that may be rabid. Start as soon as possible after the bite.",
    },
    {
        "code": "RABIES_PREP", "name_en": "Rabies vaccine (pre-exposure)", "name_bn": "জলাতঙ্ক টিকা (এক্সপোজারের আগে)",
        "generic": "Rabies PrEP", "abbr": "Rabies PrEP", "category": "travel", "bd_class": "risk_based",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": [], "antigens": [("rabies", "Inactivated rabies virus")],
        "sources": [("who_rabies", "schedule")],
        "purpose_en": "For people at ongoing risk: veterinarians, animal handlers, travellers to areas with limited PEP access.",
    },
    # Adult / travel
    {
        "code": "FLU", "name_en": "Influenza vaccine", "name_bn": "ইনফ্লুয়েঞ্জা টিকা",
        "generic": "Influenza", "abbr": "Flu", "category": "adult", "bd_class": "optional",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": ["flu_older"], "antigens": [("influenza", "Inactivated influenza virus")],
        "sources": [("who_ipp", "schedule")],
        "purpose_en": "Protects against seasonal influenza; recommended yearly for older adults and other priority groups.",
    },
    {
        "code": "MEN_ACWY", "name_en": "Meningococcal ACWY vaccine", "name_bn": "মেনিনজাইটিস এসিডব্লিউওয়াই টিকা",
        "generic": "MenACWY", "abbr": "MenACWY", "category": "travel", "bd_class": "travel",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": ["acwy_hajj"], "antigens": [("meningococcal", "Meningococcal polysaccharide/conjugate serogroups A, C, W, Y")],
        "sources": [("saudi_hajj", "schedule"), ("who_ipp", "schedule")],
        "purpose_en": "Required by Saudi Arabia for Hajj and Umrah visas; conjugate valid 5 years, polysaccharide 3 years.",
    },
    {
        "code": "HEPB", "name_en": "Hepatitis B vaccine (adult)", "name_bn": "হেপাটাইটিস বি টিকা (প্রাপ্তবয়স্ক)",
        "generic": "Hep B", "abbr": "HepB", "category": "adult", "bd_class": "recommended",
        "route": "intramuscular", "dose_amount": 1.0, "dose_unit": "mL",
        "series": [], "antigens": [("hepatitis_b", "HBsAg")],
        "sources": [("who_ipp", "schedule")],
        "purpose_en": "Standalone adult hepatitis B series for people not immunised as infants.",
    },
    {
        "code": "HEPA", "name_en": "Hepatitis A vaccine", "name_bn": "হেপাটাইটিস এ টিকা",
        "generic": "Hep A", "abbr": "HepA", "category": "travel", "bd_class": "optional",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": [], "antigens": [("hepatitis_a", "Inactivated hepatitis A virus")],
        "sources": [("who_ipp", "schedule")],
        "purpose_en": "Recommended for travellers to areas with high hepatitis A transmission.",
    },
    {
        "code": "YF", "name_en": "Yellow fever vaccine", "name_bn": "ইয়েলো ফিভার টিকা",
        "generic": "YF", "abbr": "YF-VAX", "category": "travel", "bd_class": "travel",
        "route": "subcutaneous", "dose_amount": 0.5, "dose_unit": "mL",
        "series": [], "antigens": [("yellow_fever", "Live attenuated yellow fever virus")],
        "sources": [("who_ipp", "schedule")],
        "purpose_en": "Required by many African and South American countries; one dose gives lifelong protection.",
    },
    {
        "code": "COVID19", "name_en": "COVID-19 vaccine", "name_bn": "কোভিড-১৯ টিকা",
        "generic": "COVID-19", "abbr": "COVID", "category": "adult", "bd_class": "recommended",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": [], "antigens": [("covid19", "SARS-CoV-2 spike protein")],
        "sources": [("who_ipp", "schedule"), ("dghs_epi", "schedule")],
        "purpose_en": "Protects against severe COVID-19; current boosters and products as advised by DGHS.",
    },
    # Special risk / emerging — never shown as "recommended" by the app (FR-SCH-10)
    {
        "code": "DENGUE", "name_en": "Dengue vaccine", "name_bn": "ডেঙ্গু টিকা",
        "generic": "Dengue", "abbr": "Dengue", "category": "special_risk", "bd_class": "limited",
        "route": "subcutaneous", "dose_amount": 0.5, "dose_unit": "mL",
        "series": [], "antigens": [("dengue", "Live attenuated dengue")],
        "sources": [("who_ipp", "schedule")],
        "purpose_en": "Product-specific eligibility: age range and prior dengue infection must be confirmed by a health professional before use.",
    },
    {
        "code": "MALARIA", "name_en": "Malaria vaccine", "name_bn": "ম্যালেরিয়া টিকা",
        "generic": "Malaria", "abbr": "RTS,S/R21", "category": "special_risk", "bd_class": "not_available",
        "route": "intramuscular", "dose_amount": 0.5, "dose_unit": "mL",
        "series": [], "antigens": [("malaria", "P. falciparum antigens")],
        "sources": [("who_ipp", "schedule")],
        "purpose_en": "Not part of Bangladesh's routine schedule; used in specific African countries.",
    },
]


# Name-only drafts (added 20 Dec for pricing research, SRS 3.15.6): vaccines that observed brands belong to, and the
# vaccines named in the pricing research brief. No medical text, no route or dose, Bangladesh class 'unknown': the
# editor fills them from cited sources and the content reviewer approves them before anyone sees them (FR-VAC-06).
# (code, name_en, name_bn, category, [disease codes])
NAME_ONLY_DRAFTS = [
    ("ROTA", "Rotavirus vaccine", "রোটাভাইরাস টিকা", "childhood", ["rotavirus"]),
    ("PPSV23", "Pneumococcal polysaccharide vaccine (PPSV23)", "নিউমোকক্কাল পলিস্যাকারাইড টিকা (পিপিএসভি২৩)", "adult", ["pneumococcal"]),
    ("MMR", "Measles-mumps-rubella vaccine", "এমএমআর টিকা", "childhood", ["measles", "mumps", "rubella"]),
    ("MMRV", "Measles-mumps-rubella-varicella vaccine", "এমএমআরভি টিকা", "childhood", ["measles", "mumps", "rubella", "varicella"]),
    ("TT", "Tetanus toxoid vaccine", "টিটি টিকা", "adult", ["tetanus"]),
    ("TDAP", "Tetanus-diphtheria-acellular pertussis vaccine (Tdap)", "টিড্যাপ টিকা", "adult", ["tetanus", "diphtheria", "pertussis"]),
    ("DTP", "DTP-containing combination vaccine", "ডিটিপি কম্বিনেশন টিকা", "combination", ["diphtheria", "tetanus", "pertussis"]),
    ("DTAP", "DTaP vaccine", "ডিটাপ টিকা", "childhood", ["diphtheria", "tetanus", "pertussis"]),
    ("HIB", "Hib vaccine", "এইচআইবি টিকা", "childhood", ["hib"]),
    ("IPV", "Inactivated polio vaccine (full dose)", "আইপিভি টিকা", "childhood", ["polio"]),
    ("TYPHOID_VI", "Typhoid Vi polysaccharide vaccine", "টাইফয়েড ভিআই পলিস্যাকারাইড টিকা", "travel", ["typhoid"]),
    ("VARICELLA", "Varicella vaccine", "চিকেন পক্স টিকা", "childhood", ["varicella"]),
    ("ZOSTER", "Herpes zoster vaccine", "হারপিস জোস্টার টিকা", "adult", ["zoster"]),
    ("CHOLERA", "Oral cholera vaccine", "মুখে খাওয়ার কলেরা টিকা", "travel", ["cholera"]),
    ("JE", "Japanese encephalitis vaccine", "জাপানি এনসেফালাইটিস টিকা", "travel", ["japanese_encephalitis"]),
    ("MEN_B", "Meningococcal B vaccine", "মেনিনজাইটিস বি টিকা", "special_risk", ["meningococcal"]),
    ("RSV", "RSV vaccine", "আরএসভি টিকা", "special_risk", ["rsv"]),
    ("MPOX", "Mpox vaccine", "এমপক্স টিকা", "special_risk", ["mpox"]),
    ("RIG", "Rabies immunoglobulin", "জলাতঙ্ক ইমিউনোগ্লোবুলিন", "special_risk", ["rabies"]),
    ("TIG", "Tetanus immunoglobulin", "টিটেনাস ইমিউনোগ্লোবুলিন", "special_risk", ["tetanus"]),
]


def seed_name_only_drafts(db) -> int:
    added = 0
    for code, en, bn, category, diseases in NAME_ONLY_DRAFTS:
        if db.get(Vaccine, code) is not None:
            continue
        db.add(Vaccine(code=code, name_en=en, name_bn=bn, category=category, bd_class="unknown",
                       schedule_series=[], status="draft", active=True))
        db.flush()
        for d in diseases:
            db.add(VaccineAntigen(vaccine_code=code, disease_code=d, antigen_label=None))
        added += 1
    db.flush()
    return added


def seed_catalogue(db) -> dict:
    """Idempotent: adds missing rows, keeps existing. Status 'draft' until the reviewer approves."""
    src_ids: dict[str, str] = {}
    for key, org, title, url, pub, ver, country, checked in SOURCES:
        existing = db.query(Source).filter_by(organisation=org, title=title).one_or_none()
        if existing is None:
            s = Source(organisation=org, title=title, url=url, published_on=pub,
                       guideline_version=ver, country=country, checked_on=checked)
            db.add(s); db.flush()
            src_ids[key] = s.id
        else:
            src_ids[key] = existing.id

    for code, en, bn in DISEASES:
        if db.get(Disease, code) is None:
            db.add(Disease(code=code, name_en=en, name_bn=bn))

    added = 0
    for v in VACCINES:
        if db.get(Vaccine, v["code"]) is not None:
            continue
        db.add(Vaccine(code=v["code"], name_en=v["name_en"], name_bn=v["name_bn"], generic_name=v["generic"],
                       abbreviation=v["abbr"], category=v["category"], bd_class=v["bd_class"],
                       route=v["route"], dose_amount=v["dose_amount"], dose_unit=v["dose_unit"],
                       purpose_en=v["purpose_en"], schedule_series=v["series"], status="draft", active=True))
        for disease_code, label in v["antigens"]:
            db.add(VaccineAntigen(vaccine_code=v["code"], disease_code=disease_code, antigen_label=label))
        for src_key, group in v["sources"]:
            db.add(VaccineSource(vaccine_code=v["code"], source_id=src_ids[src_key], field_group=group))
        added += 1

    # One licensed product per vaccine (placeholder brand), for the clinic offer tests.
    for v in VACCINES:
        if db.query(VaccineProduct).filter_by(vaccine_code=v["code"]).first() is None:
            db.add(VaccineProduct(vaccine_code=v["code"], brand=f"{v['generic']} (generic)",
                                  manufacturer="To be confirmed", formulation="standard", presentation="single dose",
                                  dose_volume=f"{v['dose_amount']} {v['dose_unit']}",
                                  licensed_bd=("yes" if v["bd_class"] == "epi" else "unknown"),
                                  status="draft"))

    db.flush()
    added += seed_name_only_drafts(db)
    return {"vaccines_added": added, "diseases_total": db.query(Disease).count(),
            "sources_total": db.query(Source).count()}
