"""Reference price observations for Bangladesh (SRS 3.15.6, FR-PRC-01..04). Idempotent.

The figures below are the team's research observations of 20 Dec 2026, as supplied, in BDT. Each figure is a range
seen across the reference list (MedEx, ePharma, Arogga, Ship Hospital, Popular Diagnostic, Central Hospital, Dr PAD),
and the provider behind each end of the range was not recorded. So every row is stored as:
  price_type 'unclassified', no single source, unit 'unknown' (dose or pack not stated), availability 'unknown' (a
  published price does not prove stock), verification 'unverified'.
Such a row can never be marked verified (database check): verifying means recording a new observation from one named
provider with its URL and price type. Nothing here is averaged, merged or invented.
"""
from __future__ import annotations
from datetime import date

from app.models import PriceObservation, PriceSource, Vaccine, VaccinePriceResearch, VaccineProduct

OBSERVED_ON = date(2026, 12, 20)
POOLED_NOTE = ("Range observed on 20 Dec 2026 across the team's reference list (MedEx, ePharma, Arogga, Ship Hospital, "
               "Popular Diagnostic, Central Hospital, Dr PAD). The provider of each price was not recorded, so this "
               "row cannot be verified as is.")

PRICE_SOURCES = [
    # name, url, kind
    ("MedEx", "https://medex.com.bd/index.php/special-segments/vaccine", "pharmacy_catalogue"),
    ("ePharma Bangladesh", "https://epharma.com.bd/en/medicines/vaccines", "pharmacy_catalogue"),
    ("Arogga", "https://www.arogga.com/category/medicine/6385/vaccines-anti-sera-immunoglobulin", "pharmacy_catalogue"),
    ("Ship Hospital", "https://shiphospitalbd.com/center/vaccination-centre/", "hospital"),
    ("Popular Diagnostic", "https://old.populardiagnostic.com/our-price-list", "diagnostic_centre"),
    ("Central Hospital", "https://centralhospitalltdbd.com/vaccination/", "hospital"),
    ("Dr PAD", "https://drpad.com.bd/drug-class/vaccines-anti-sera-immunoglobulin/", "pharmacy_catalogue"),
]

# (observed label, vaccine code, formulation note, mapping status, min BDT, max BDT, mapping note)
OBSERVATIONS = [
    ("BCG", "BCG", None, "confirmed", 150, 150, None),
    ("OPV", "OPV", None, "confirmed", 150, 150, None),
    ("Hepa-B Adult", "HEPB", "adult", "confirmed", 400, 550, None),
    ("Hepa-B Pediatric", "HEPB", "paediatric", "confirmed", 400, 450, None),
    ("Engerix-B", "HEPB", None, "confirmed", 371, 386, "Adult or paediatric strength not stated"),
    ("Pentavalent / Infanrix", "PENTA", None, "to_verify", 2500, 2500,
     "Observed label combines 'Pentavalent' and 'Infanrix'; the Infanrix family has several formulations. Confirm the product"),
    ("Tritanrix", "DTP", None, "to_verify", 500, 500, "Confirm whether the product includes hepatitis B"),
    ("TT Vax", "TT", None, "confirmed", 85.50, 200, None),
    ("Vaxitet", "TT", None, "confirmed", 85.50, 95, None),
    ("Rotarix", "ROTA", None, "confirmed", 3399, 3999, None),
    ("RotaTeq", "ROTA", None, "confirmed", 3050, 3050, None),
    ("Rotasil", "ROTA", None, "confirmed", 1200, 1200, None),
    ("Prevenar 13", "PCV", "PCV13", "confirmed", 8069, 8234, None),
    ("Evimar 13", "PCV", "PCV13", "to_verify", 3600, 4100, "Valency read from the brand name; confirm"),
    ("Prenovax 23", "PPSV23", "PPSV23", "to_verify", 2250, 2600, "Valency read from the brand name; confirm"),
    ("Pneumovax 23", "PPSV23", "PPSV23", "confirmed", 3488, 3488, None),
    ("MMR / Priorix", "MMR", None, "confirmed", 600, 700, None),
    ("HPV / Papilovax", "HPV", None, "to_verify", 2250, 2600, "Valency (bivalent/quadrivalent/nonavalent) not stated"),
    ("Gardasil", "HPV", None, "to_verify", 7891, 8737, "Gardasil (4-valent) and Gardasil 9 are different products; confirm"),
    ("Influvax Tetra", "FLU", "quadrivalent", "confirmed", 855, 1450, None),
    ("Vaxigrip", "FLU", None, "to_verify", 700, 1165, "Trivalent or Tetra formulation not stated"),
    ("Avaxim Pediatric", "HEPA", "paediatric", "confirmed", 1536, 1600, None),
    ("Preva HAV Adult", "HEPA", "adult", "confirmed", 800, 1200, None),
    ("Typhocon", "TYPHOID_VI", None, "to_verify", 1260, 1600, "Vi polysaccharide or conjugate not confirmed"),
    ("Typhim Vi", "TYPHOID_VI", "Vi polysaccharide", "confirmed", 819, 910, None),
    ("Typar TCV", "TCV", "conjugate", "confirmed", 2500, 2500, None),
    ("Vaxphoid", "TYPHOID_VI", None, "to_verify", 500, 500, "Vi polysaccharide or conjugate not confirmed"),
    ("Varizost", "VARICELLA", None, "to_verify", 1260, 1500, "Confirm varicella (not zoster) indication"),
    ("Varilrix", "VARICELLA", None, "confirmed", 1440, 1600, None),
    ("Ingovax ACWY", "MEN_ACWY", None, "to_verify", 900, 1200, "Conjugate or polysaccharide not stated (affects Hajj validity)"),
    ("Nimenrix", "MEN_ACWY", "conjugate", "confirmed", 4600, 5524, None),
    ("Menactra", "MEN_ACWY", "conjugate", "confirmed", 4265, 4265, None),
    ("Rabix-VC", "RABIES", None, "confirmed", 450, 600, "The same product is used for PEP and PrEP"),
    ("Rabivax", "RABIES", None, "confirmed", 450, 450, "The same product is used for PEP and PrEP"),
    ("Verorab", "RABIES", None, "confirmed", 898, 998, "The same product is used for PEP and PrEP"),
    ("Rabix-IG", "RIG", None, "confirmed", 900, 1100, None),
    ("Cholvax", "CHOLERA", None, "confirmed", 900, 1000, None),
    ("Imojev", "JE", None, "confirmed", 2040, 2040, None),
    ("Vaxitet-IG", "TIG", None, "confirmed", 367, 500, None),
]

# Explicit research gaps: vaccines named in the research brief with no observation yet.
RESEARCH_GAPS = {
    "DTAP": "No observation in the 20 Dec reference list.",
    "HIB": "No standalone Hib observation in the 20 Dec reference list.",
    "IPV": "No full-dose IPV observation in the 20 Dec reference list.",
    "FIPV": "No observation; fIPV is used in the EPI programme.",
    "MR": "No observation in the 20 Dec reference list.",
    "MMRV": "No observation in the 20 Dec reference list.",
    "TD": "No Td observation; TT observations exist separately.",
    "TDAP": "No observation in the 20 Dec reference list.",
    "PCV": "Only PCV13 brands observed; PCV10, PCV15 and PCV20 not researched.",
    "MEN_B": "No observation; check importers and specialised channels.",
    "YF": "No observation; yellow fever vaccination may only be given at designated centres. Check before listing.",
    "RSV": "No observation; check whether any RSV vaccine is registered in Bangladesh.",
    "DENGUE": "No observation; check registration status and eligibility rules before listing.",
    "MALARIA": "No observation in the 20 Dec reference list.",
    "MPOX": "No observation; check registration status and specialised channels.",
    "ZOSTER": "No observation in the 20 Dec reference list.",
    "COVID19": "No observation in the 20 Dec reference list.",
    "RABIES_PREP": "Uses the rabies vaccine products priced under RABIES.",
}


def _paisa(bdt: float) -> int:
    return int(round(bdt * 100))


def seed_pricing(db) -> dict:
    for name, url, kind in PRICE_SOURCES:
        if db.query(PriceSource).filter_by(name=name).one_or_none() is None:
            db.add(PriceSource(name=name, url=url, kind=kind,
                               note="Listed in the team's 20 Dec 2026 reference list."))
    db.flush()

    added = 0
    for label, code, form, mapping, lo, hi, map_note in OBSERVATIONS:
        if db.get(Vaccine, code) is None:
            raise RuntimeError(f"pricing seed: vaccine {code} missing; run seed_catalogue first")
        if db.query(PriceObservation).filter_by(vaccine_code=code, brand_label=label,
                                                observed_on=OBSERVED_ON).first() is not None:
            continue
        product = db.query(VaccineProduct).filter_by(vaccine_code=code, brand=label).one_or_none()
        if product is None:
            product = VaccineProduct(vaccine_code=code, brand=label, formulation=form, licensed_bd="unknown",
                                     status="draft")
            db.add(product)
            db.flush()
        note = POOLED_NOTE if map_note is None else f"{POOLED_NOTE} Mapping: {map_note}."
        db.add(PriceObservation(
            vaccine_code=code, product_id=product.id, brand_label=label, formulation_note=form,
            mapping_status=mapping, price_type="unclassified", currency="BDT",
            price_min_paisa=_paisa(lo), price_max_paisa=_paisa(hi), unit="unknown", includes_admin_fee="unknown",
            source_note=note, observed_on=OBSERVED_ON, availability="unknown", verification="unverified"))
        added += 1

    for code, note in RESEARCH_GAPS.items():
        if db.get(Vaccine, code) is None:
            continue
        if db.get(VaccinePriceResearch, code) is None:
            db.add(VaccinePriceResearch(vaccine_code=code, status="not_researched", note=note, checked_on=OBSERVED_ON))
    db.flush()
    return {"observations_added": added, "observations_total": db.query(PriceObservation).count(),
            "price_sources": db.query(PriceSource).count()}
