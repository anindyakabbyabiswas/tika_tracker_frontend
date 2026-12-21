"""Synthetic demo data (SRS section 5 "Demo data"). Every name, number and date here is made up.

Dates are relative to the demo clock, so the story is right on whatever day the seed runs:
Rafi's rabies dose 3 is due tomorrow, the newborn's BCG + OPV-0 are due, and 22 Ward 7 children are overdue
(23 once Rafi misses dose 3 in UC-3, back to 22 when the clinic confirms it in UC-5).

Run:  .venv/bin/python -m seed.seed          (wipes and re-seeds the tika schema, keeps audit log and knowledge base)
"""
from __future__ import annotations

import random
import uuid
from datetime import date, timedelta

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app import clock
from app.db import SessionLocal
from app.models import (Account, AdminUser, Agency, Invoice, OrgDocument, OrgMember, Payment, Plan, Subscription, DemoSimRegistry, Campaign, Clinic, Consent, Course, Dose, Organization, Permission, Person, Relationship,
                        TravelGroup, TravelMember)
from app.rules.engine import CourseInfo, GivenDose, Subject, compute_schedule, load_rules
from app.security import decrypt_phone, encrypt_phone, hash_identifier, phone_lookup_hash
from app.services.billing import seed_plans

RULES_VERSION = load_rules()["version"]
WARD = "Mugda Ward 7"
W7, MCH = "mugda-w7", "mugda-mch"

# Synthetic phone numbers. Only the "log" SMS provider is used with these.
PHONES = {"rina": "01700000001", "karim": "01700000002", "abdul": "01700000003",
          "clinic": "01700000100", "agency": "01700000200", "admin": "01700000300",
          # UC-6: the other admin roles, and staff of the second clinic (the paying one)
          "admin_verify": "01700000301", "admin_finance": "01700000302", "admin_content": "01700000303",
          "clinic2": "01700000110",
          # SRS 3.13: the Kamalapur applicant (signs in after approval) and the employer panel's HR contact
          "clinic3": "01700000120", "employer": "01700000500",
          # SRS 3.14: a garment worker with waiting sharing requests from her employer and an agency
          "morsheda": "01700000010"}

# Tables wiped on reseed. audit_log is append-only and kept; kb_* and assistant_log are kept too.
WIPE = ["price_observation", "price_source", "vaccine_price_research", "clinic_price_history",
        "notification", "appointment", "clinic_session", "stock_txn", "stock_lot", "clinic_vaccine_product", "clinic_vaccine",
        "vaccine_plan", "catalogue_change", "vaccine_source", "vaccine_antigen", "vaccine_product", "source", "vaccine_request", "vaccine", "disease",
        "org_member", "payment", "invoice", "subscription", "plan", "admin_user", "verification_decision", "org_document", "organization", "demo_sim_registry", "handoff", "campaign_flag", "campaign", "reminder", "travel_member", "travel_group", "dose", "course",
        "consent", "permission", "relationship", "otp", "account", "person", "agency", "clinic", "app_setting"]


def years_ago(today: date, years: int, days: int = 0) -> date:
    return today.replace(year=today.year - years) - timedelta(days=days)


def person(db: Session, tika_id: str, name_en: str, name_bn: str, dob: date, sex: str, *, phone: str | None = None,
           nid: str | None = None, brn: str | None = None, guardian: str | None = None, clinic: str | None = W7,
           area: str | None = WARD) -> Person:
    p = Person(id=uuid.uuid4(), tika_id=tika_id, name_en=name_en, name_bn=name_bn, dob=dob, sex=sex,
               nid_hash=hash_identifier("nid", nid) if nid else None,
               brn_hash=hash_identifier("brn", brn) if brn else None,
               phone_hash=phone_lookup_hash(phone) if phone else None,
               phone_enc=encrypt_phone(phone) if phone else None,
               guardian_name=guardian, clinic_id=clinic, area=area, language="bn")
    db.add(p)
    db.flush()  # no ORM relationships are declared, so insert the person before rows that reference it
    return p


def dose(db: Session, p: Person, code: str, no: int, on: date, place: str, source: str = "clinic",
         product: str | None = None, course: Course | None = None) -> None:
    db.add(Dose(person_id=p.id, vaccine_code=code, dose_no=no, date=on, place=place, source=source, product=product,
                course_id=course.id if course else None))


def link(db: Session, a: Person, b: Person, a_to_b: str, b_to_a: str) -> None:
    """One row per direction (SRS section 5)."""
    db.add(Relationship(from_id=a.id, to_id=b.id, type=a_to_b, verified=True))
    db.add(Relationship(from_id=b.id, to_id=a.id, type=b_to_a, verified=True))


def grant(db: Session, owner: Person, viewer: Person, level: str, source: str, alert_role: str = "none") -> None:
    db.add(Permission(owner_id=owner.id, viewer_id=viewer.id, level=level, source=source, alert_role=alert_role))


def consent(db: Session, p: Person, scope: str, granted_to: str) -> None:
    db.add(Consent(person_id=p.id, scope=scope, granted_to=granted_to))


def account(db: Session, phone: str, role: str, name: str, person_id=None, clinic=None, agency=None) -> None:
    db.add(Account(phone_hash=phone_lookup_hash(phone), role=role, display_name=name, person_id=person_id,
                   clinic_id=clinic, agency_id=agency))


def fill_history(p: Person, today: date, skip: tuple[str, int] | None = None) -> list[GivenDose]:
    """Give every dose that is due or overdue on its due date, except `skip`, until nothing else is open.
    Uses the rules engine itself, so seeded children are consistent with the schedule."""
    given: list[GivenDose] = []
    subject = Subject(p.dob, p.sex)
    for _ in range(40):
        s = compute_schedule(subject, given, [], today)
        todo = [d for d in s.doses if d.status in ("due", "overdue", "missed") and (d.vaccine_code, d.dose_no) != skip]
        if not todo:
            break
        for d in todo:
            # On time when a target is skipped, so later doses keep the intended lateness.
            jitter = 0 if skip else random.randint(0, 6)
            given.append(GivenDose(d.vaccine_code, d.dose_no, min(d.due_date + timedelta(days=jitter), today)))
    return given


# 40 synthetic Ward 7 patients: (English name, Bangla name, sex)
WARD_NAMES = [
    ("Sadia Rahman", "সাদিয়া রহমান", "F"), ("Mahir Hossain", "মাহির হোসেন", "M"), ("Sumaiya Islam", "সুমাইয়া ইসলাম", "F"),
    ("Nabil Ahmed", "নাবিল আহমেদ", "M"), ("Tanim Chowdhury", "তানিম চৌধুরী", "M"), ("Farhan Kabir", "ফারহান কবির", "M"),
    ("Jannat Akter", "জান্নাত আক্তার", "F"), ("Ayaan Mia", "আয়ান মিয়া", "M"), ("Raisa Begum", "রাইসা বেগম", "F"),
    ("Tasnim Haque", "তাসনিম হক", "F"), ("Arif Sarkar", "আরিফ সরকার", "M"), ("Mim Khatun", "মিম খাতুন", "F"),
    ("Rayhan Uddin", "রায়হান উদ্দিন", "M"), ("Lamia Sultana", "লামিয়া সুলতানা", "F"), ("Ishan Das", "ঈশান দাস", "M"),
    ("Nafisa Parvin", "নাফিসা পারভীন", "F"), ("Sakib Molla", "সাকিব মোল্লা", "M"), ("Anika Roy", "অনিকা রায়", "F"),
    ("Hasib Talukder", "হাসিব তালুকদার", "M"), ("Maliha Noor", "মালিহা নূর", "F"), ("Zarif Ali", "জারিফ আলী", "M"),
    ("Ruhi Akhter", "রুহি আখতার", "F"), ("Imran Sheikh", "ইমরান শেখ", "M"), ("Afia Jahan", "আফিয়া জাহান", "F"),
    ("Tahsin Biswas", "তাহসিন বিশ্বাস", "M"), ("Orpa Dey", "অর্পা দে", "F"), ("Junaid Karim", "জুনায়েদ করিম", "M"),
    ("Samira Huda", "সামিরা হুদা", "F"), ("Fahim Bhuiyan", "ফাহিম ভূঁইয়া", "M"), ("Nusaiba Mollik", "নুসাইবা মল্লিক", "F"),
    ("Shirin Akhter", "শিরিন আখতার", "F"), ("Rokeya Begum", "রোকেয়া বেগম", "F"), ("Mizanur Rahman", "মিজানুর রহমান", "M"),
    ("Nasima Khatun", "নাসিমা খাতুন", "F"), ("Jahanara Parvin", "জাহানারা পারভীন", "F"), ("Kamal Uddin", "কামাল উদ্দিন", "M"),
    ("Lovely Akter", "লাভলী আক্তার", "F"), ("Rehana Mia", "রেহানা মিয়া", "F"), ("Sumi Das", "সুমি দাস", "F"),
    ("Abul Hossain", "আবুল হোসেন", "M"),
]

# The 22 overdue children: (vaccine, dose_no, days past the due date). Overdue starts after a 14-day window.
OVERDUE = [("MR", 1, 30), ("PENTA", 3, 24), ("MR", 2, 19), ("PENTA", 2, 16), ("OPV", 2, 17), ("MR", 1, 22),
           ("PCV", 3, 28), ("FIPV", 2, 20), ("PENTA", 1, 15), ("MR", 2, 40), ("OPV", 3, 18), ("PCV", 2, 21),
           ("MR", 1, 55), ("PENTA", 3, 33), ("BCG", 1, 19), ("MR", 2, 26), ("OPV", 1, 16), ("PCV", 1, 35),
           ("MR", 1, 17), ("PENTA", 2, 29), ("FIPV", 1, 23), ("MR", 2, 61)]



def seed_organizations(db: Session) -> int:
    """Adds the demo organisations that are missing (by name); never deletes. Safe to run on the shared cloud DB:
    python -m seed.seed --orgs-only"""
    # Organisations (SRS 3.11). Approved: the demo clinic and agency, and a second clinic with no plan yet (UC-6
    # paid path). Pending: a new clinic application for the UC-6 approve-with-pilot step. Synthetic details.
    rows = [
        Organization(type="clinic", name="Mugda Ward 7 Clinic", address="Mugda, Dhaka", contact_name="Ward 7 EPI lead",
                     contact_phone_enc=encrypt_phone("01700000101"), licence_no="SAMPLE-FAC-0007", status="approved", clinic_id=W7),
        Organization(type="clinic", name="Mugda General Hospital", address="Mugda, Dhaka", contact_name="Hospital administrator",
                     contact_phone_enc=encrypt_phone("01700000102"), licence_no="SAMPLE-FAC-0006", status="approved", clinic_id="mugda-gen"),
        Organization(type="agency", name="Baitul Safar Hajj & Umrah", address="Paltan, Dhaka", contact_name="Agency manager",
                     contact_phone_enc=encrypt_phone("01700000201"), licence_no="SAMPLE-HAJJ-0101", status="approved", agency_id="baitul-safar"),
        Organization(type="clinic", name="Kamalapur Community Clinic", address="Kamalapur, Dhaka", contact_name="Clinic in-charge",
                     contact_phone_enc=encrypt_phone("01700000103"), licence_no="SAMPLE-FAC-0031", status="pending"),
        Organization(type="employer", name="Shapla Knitwear Ltd (sample)", address="Tejgaon, Dhaka", contact_name="HR manager",
                     contact_phone_enc=encrypt_phone("01700000501"), licence_no="SAMPLE-TRADE-2210", status="approved"),
    ]
    have = set(db.scalars(select(Organization.name)).all())
    new = [o for o in rows if o.name not in have]
    db.add_all(new)
    db.flush()
    return len(new)

def sample_licence_pdf(title: str, lines: list[str]) -> bytes:
    """A one-page synthetic PDF (no real document): the stand-in licence the verification officer opens."""
    def esc(t: str) -> str:
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    body = "BT /F1 20 Tf 60 760 Td (" + esc(title) + ") Tj /F1 12 Tf"
    for ln in lines:
        body += " 0 -26 Td (" + esc(ln) + ") Tj"
    body += " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
            f"<< /Length {len(body)} >>\nstream\n{body}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out.encode()))
        out += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(out.encode())
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode()


ADMINS = [("admin", "super_admin", "Tika admin"), ("admin_verify", "verification_officer", "Verification officer"),
          ("admin_finance", "finance_officer", "Finance officer"), ("admin_content", "content_reviewer", "Content reviewer (doctor)")]


TRAVELLER_IDS = ["TT-6512-1180", "TT-6803-2291", "TT-7104-0057", "TT-7709-3318", "TT-8202-4410", "TT-5408-7765",
                 "TT-7406-5521", "TT-7406-1123", "TT-7911-2208", "TT-8705-9931"]


def traveller_phone(i: int) -> str:
    """Synthetic mobile numbers for the sample pilgrims, so agency reminders reach the on-screen SMS log."""
    return f"01700000{400 + i}"


def backfill_traveller_phones(db: Session) -> int:
    """--orgs-only: give the sample pilgrims their synthetic phone where an older seed left it empty. Wipes nothing."""
    n = 0
    for i, tid in enumerate(TRAVELLER_IDS):
        p = db.scalar(select(Person).where(Person.tika_id == tid))
        if p is not None and p.phone_enc is None:
            phone = traveller_phone(i)
            p.phone_enc, p.phone_hash = encrypt_phone(phone), phone_lookup_hash(phone)
            n += 1
    return n


def seed_billing(db: Session) -> dict:
    """UC-6 demo state, added only where missing (safe on the shared cloud DB with --orgs-only):
    plan catalogue; the four admin roles; Mugda General staff (the clinic that will pay by bank draft);
    Ward 7 on a paid Clinic plan; Baitul Safar on a complimentary pilot; Kamalapur's licence for the officer to check."""
    added = {"plans": seed_plans(db), "admins": 0}
    today = clock.today(db)

    def acc_for(key: str, role: str, name: str, **kw) -> Account:
        a = db.scalar(select(Account).where(Account.phone_hash == phone_lookup_hash(PHONES[key])))
        if a is None:
            a = Account(phone_hash=phone_lookup_hash(PHONES[key]), role=role, display_name=name, **kw)
            db.add(a)
            db.flush()
        return a

    for key, admin_role, name in ADMINS:
        a = acc_for(key, "admin", name)
        if db.get(AdminUser, a.id) is None:
            db.add(AdminUser(account_id=a.id, admin_role=admin_role))
            added["admins"] += 1
    acc_for("clinic2", "clinic", "Mugda General billing desk", clinic_id="mugda-gen")
    finance = acc_for("admin_finance", "admin", "Finance officer")
    orgs = {o.name: o for o in db.scalars(select(Organization))}

    def has_plan(org: Organization) -> bool:
        return db.scalar(select(Subscription.id).where(Subscription.owner_org_id == org.id)) is not None

    w7, bs = orgs.get("Mugda Ward 7 Clinic"), orgs.get("Baitul Safar Hajj & Umrah")
    if w7 and not has_plan(w7):
        plan = db.get(Plan, ("clinic", 1))
        sub = Subscription(owner_org_id=w7.id, plan_code="clinic", plan_version=1, state="active", source="payment",
                           period_start=today - timedelta(days=12), period_end=today + timedelta(days=18))
        db.add(sub)
        db.flush()
        inv = Invoice(number="TT-INV-SAMPLE-0007", subscription_id=sub.id, amount_paisa=plan.price_paisa, status="paid",
                      created_by=finance.id)
        db.add(inv)
        db.flush()
        db.add(Payment(invoice_id=inv.id, method="bank_draft", reference_id="SAMPLE-PO-0007", amount_paisa=plan.price_paisa,
                       paid_on=today - timedelta(days=12), status="verified", verified_by=finance.id))
    if bs and not has_plan(bs):
        db.add(Subscription(owner_org_id=bs.id, plan_code="pilgrimage", plan_version=1, state="active", source="admin_grant",
                            period_start=today, granted_by=finance.id, grant_reason="pilot", grant_ends_at=today + timedelta(days=60)))
    kp = orgs.get("Kamalapur Community Clinic")
    if kp and db.scalar(select(OrgDocument.id).where(OrgDocument.org_id == kp.id)) is None:
        pdf = sample_licence_pdf("SAMPLE FACILITY LICENCE", [
            "Synthetic demo document - not a real licence.", f"Facility: {kp.name}", f"Licence no: {kp.licence_no}",
            "Address: Kamalapur, Dhaka", "Issued by: (sample) Directorate General of Health Services"])
        db.add(OrgDocument(org_id=kp.id, kind="facility_licence", file_name="kamalapur-licence-sample.pdf", mime="application/pdf",
                           size_bytes=len(pdf), content=pdf))
    db.flush()
    return added


# SRS 3.13 / FR-ACC-06: every seeded account is a real account (phone + password) marked demo.
# (key, role, display name, organisation name for staff, admin role)
DEMO_ACCOUNTS = [
    ("rina", "family", "Rina Akter", None, None), ("karim", "family", "Karim Akter", None, None),
    ("morsheda", "family", "Morsheda Begum", None, None),
    ("clinic", "clinic", "Mugda Ward 7 care team", "Mugda Ward 7 Clinic", None),
    ("clinic2", "clinic", "Mugda General billing desk", "Mugda General Hospital", None),
    ("clinic3", "clinic", "Kamalapur clinic in-charge", "Kamalapur Community Clinic", None),
    ("employer", "employer", "Shapla Knitwear HR", "Shapla Knitwear Ltd (sample)", None),
    ("agency", "agency", "Baitul Safar staff", "Baitul Safar Hajj & Umrah", None),
    *[(key, "admin", name, None, admin_role) for key, admin_role, name in ADMINS],
]


def seed_accounts(db: Session) -> int:
    """Makes every demo account a real sign-in: phone (encrypted), the demo password, demo flag and its organisation.
    Adds missing accounts; never overwrites a password someone changed. Safe on the shared cloud DB (--orgs-only)."""
    from app.config import get_settings
    from app.security import hash_password
    pw = hash_password(get_settings().demo_password)
    orgs = {o.name: o for o in db.scalars(select(Organization))}
    changed = 0
    for key, role, name, org_name, admin_role in DEMO_ACCOUNTS:
        phone = PHONES[key]
        a = db.scalar(select(Account).where(Account.phone_hash == phone_lookup_hash(phone)))
        org = orgs.get(org_name) if org_name else None
        if a is None:
            a = Account(phone_hash=phone_lookup_hash(phone), role=role, display_name=name)
            db.add(a)
        if a.password_hash is None:
            a.password_hash = pw
            changed += 1
        a.phone_enc = a.phone_enc or encrypt_phone(phone)
        a.is_demo = True
        if org is not None and a.org_id is None and org.type == role:
            a.org_id = org.id
            if org.status == "approved":   # staff of an approved org also carry its directory link
                a.clinic_id = a.clinic_id or (org.clinic_id if role == "clinic" else None)
                a.agency_id = a.agency_id or (org.agency_id if role == "agency" else None)
        db.flush()
        if admin_role and db.get(AdminUser, a.id) is None:
            db.add(AdminUser(account_id=a.id, admin_role=admin_role))
    db.flush()
    return changed


# ---------------- Organisation rosters (SRS 3.14) ----------------
# Shapla Knitwear employees: (name_en, name_bn, sex, age, department, staff no, state, Td dose left undone)
# state: shared | stopped (shared, then withdrew) | declined | waiting (no account yet)
WORKERS = [
    ("Shirin Akhter", "শিরিন আখতার", "F", 27, "Sewing", "SK-04821", "shared", ("TD", 3)),
    ("Rokeya Khatun", "রোকেয়া খাতুন", "F", 34, "Sewing", "SK-03310", "shared", None),
    ("Mizanur Rahman", "মিজানুর রহমান", "M", 41, "Cutting", "SK-01977", "shared", None),
    ("Nasrin Sultana", "নাসরিন সুলতানা", "F", 23, "Finishing", "SK-05502", "shared", ("TD", 2)),
    ("Jahanara Begum", "জাহানারা বেগম", "F", 38, "Finishing", "SK-02246", "shared", None),
    ("Abul Kalam", "আবুল কালাম", "M", 52, "Quality and admin", "SK-00418", "shared", None),
    ("Sumi Rani Das", "সুমি রানী দাস", "F", 29, "Sewing", "SK-06013", "shared", None),
    ("Kamrul Hasan", "কামরুল হাসান", "M", 33, "Canteen", "SK-03877", "stopped", None),
    ("Lovely Akter", "লাভলী আক্তার", "F", 25, "Finishing", "SK-04409", "declined", None),
    ("Rashed Mia", "রাশেদ মিয়া", "M", 30, "Cutting", "SK-01205", "waiting", None),
    ("Parul Begum", "পারুল বেগম", "F", 36, "Sewing", "SK-02718", "waiting", None),
]
# Mugda General's own patients: (name_en, name_bn, sex, age in days, Td/EPI dose left undone)
MGH_PATIENTS = [
    ("Tamanna Islam", "তামান্না ইসলাম", "F", 300, ("MR", 1)), ("Rifat Hossain", "রিফাত হোসেন", "M", 150, None),
    ("Sabina Yasmin", "সাবিনা ইয়াসমিন", "F", 26 * 365, ("TD", 2)), ("Ayan Chowdhury", "আয়ান চৌধুরী", "M", 2 * 365, None),
    ("Fahmida Akter", "ফাহমিদা আক্তার", "F", 19 * 365, None), ("Nazmul Huda", "নাজমুল হুদা", "M", 68 * 365, None),
    ("Mehjabin Noor", "মেহজাবিন নূর", "F", 95, ("PENTA", 1)), ("Tanvir Ahmed", "তানভীর আহমেদ", "M", 7 * 365, None),
]
MORSHEDA_TIKA = "TT-1994-5520"


def _roster_person(db: Session, tika_id: str, name_en: str, name_bn: str, dob: date, sex: str, phone: str, *,
                   clinic: str | None, area: str, skip: tuple[str, int] | None, place: str, today: date,
                   guardian: str | None = None, nid: str | None = None) -> Person:
    """The person with this Tika ID, created once with a rules-engine history (idempotent)."""
    p = db.scalar(select(Person).where(Person.tika_id == tika_id))
    if p is not None:
        return p
    p = person(db, tika_id, name_en, name_bn, dob, sex, phone=phone, clinic=clinic, area=area, guardian=guardian, nid=nid)
    for g in fill_history(p, today, skip=skip):
        dose(db, p, g.vaccine_code, g.dose_no, g.date, place)
    return p


def _grant_once(db: Session, p: Person, scope: str, to: str) -> None:
    if db.scalar(select(Consent.id).where(Consent.person_id == p.id, Consent.scope == scope, Consent.granted_to == to,
                                          Consent.withdrawn_at.is_(None))) is None:
        consent(db, p, scope, to)


def _member_once(db: Session, org: Organization, kind: str, name: str, phone: str | None, *, person_: Person | None = None,
                 status: str = "invited", ref_no: str | None = None, department: str | None = None,
                 group_id: str | None = None) -> bool:
    ph = phone_lookup_hash(phone) if phone else None
    q = select(OrgMember.id).where(OrgMember.org_id == org.id, OrgMember.kind == kind)
    q = q.where(OrgMember.group_id == group_id) if group_id else q
    same = [OrgMember.phone_hash == ph] if ph else []
    same += [OrgMember.person_id == person_.id] if person_ is not None else []
    q = q.where(or_(*same))
    if db.scalar(q) is not None:
        return False
    db.add(OrgMember(id=uuid.uuid4(), org_id=org.id, kind=kind, display_name=name, ref_no=ref_no, department=department,
                     group_id=group_id, phone_hash=ph, phone_enc=encrypt_phone(phone) if phone else None,
                     person_id=person_.id if person_ else None, status=status,
                     linked_at=clock.now(db) if status == "linked" else None))
    db.flush()
    return True


def seed_rosters(db: Session) -> dict:
    """Employees, clients, Mugda General's patients and Morsheda's waiting requests. Adds only what is missing, so it
    is safe on the shared cloud DB (python -m seed.seed --orgs-only). Run after seed_accounts."""
    rng_state = random.getstate()
    random.seed(1220)
    today = clock.today(db)
    orgs = {o.name: o for o in db.scalars(select(Organization))}
    shapla, baitul, mgh = orgs.get("Shapla Knitwear Ltd (sample)"), orgs.get("Baitul Safar Hajj & Umrah"), orgs.get("Mugda General Hospital")
    added = {"employees": 0, "clients": 0, "mgh_patients": 0}

    # Morsheda: a garment worker with her own account and two waiting requests (FR-ORG-02 on stage).
    morsheda = _roster_person(db, MORSHEDA_TIKA, "Morsheda Begum", "মোরশেদা বেগম", years_ago(today, 31, 70), "F",
                              PHONES["morsheda"], clinic=None, area="Tejgaon, Dhaka", skip=None,
                              place="Tejgaon Urban Health Centre", today=today, nid="19942694511055200")
    _grant_once(db, morsheda, "family_share", "linked_family")
    acc = db.scalar(select(Account).where(Account.phone_hash == phone_lookup_hash(PHONES["morsheda"])))
    if acc is not None and acc.person_id is None:
        acc.person_id, acc.display_name = morsheda.id, "Morsheda Begum"

    if shapla is not None:
        for i, (en, bn, sex, age, dept, staff_no, state, skip) in enumerate(WORKERS):
            phone = f"01700000{600 + i}"
            p = None
            if state in ("shared", "stopped"):
                p = _roster_person(db, f"TT-41{i:02d}-{(3571 * (i + 7)) % 10000:04d}", en, bn, years_ago(today, age, 40 + i * 9),
                                   sex, phone, clinic=None, area="Tejgaon, Dhaka", skip=skip,
                                   place="Tejgaon Urban Health Centre", today=today)
                if state == "shared":
                    _grant_once(db, p, "employer_status", f"employer:{shapla.id}")
                elif db.scalar(select(Consent.id).where(Consent.person_id == p.id, Consent.scope == "employer_status")) is None:
                    # shared once, then withdrew it in Manage access (FR-ORG-07)
                    db.add(Consent(person_id=p.id, scope="employer_status", granted_to=f"employer:{shapla.id}",
                                   granted_at=clock.now(db) - timedelta(days=40), withdrawn_at=clock.now(db) - timedelta(days=9)))
            status = {"shared": "linked", "stopped": "linked", "declined": "declined", "waiting": "invited"}[state]
            added["employees"] += _member_once(db, shapla, "employee", en, phone, person_=p, status=status,
                                               ref_no=staff_no, department=dept)
        added["employees"] += _member_once(db, shapla, "employee", "Morsheda Begum", PHONES["morsheda"],
                                           ref_no="SK-05120", department="Sewing")

    if baitul is not None:
        # Every pilgrim already in a group is a client: linked when they shared, otherwise still waiting.
        rows = db.execute(select(TravelMember, Person, TravelGroup).join(Person, Person.id == TravelMember.person_id)
                          .join(TravelGroup, TravelGroup.id == TravelMember.group_id)
                          .where(TravelGroup.agency_id == baitul.agency_id).order_by(TravelGroup.id, Person.name_en)).all()
        for n, (tm, p, g) in enumerate(rows):
            shared = db.scalar(select(Consent.id).where(Consent.person_id == p.id, Consent.scope == "agency_status",
                                                        Consent.granted_to == f"agency:{baitul.agency_id}",
                                                        Consent.withdrawn_at.is_(None)).limit(1)) is not None
            phone = decrypt_phone(p.phone_enc) if p.phone_enc else None
            if not shared and phone is None:
                continue
            added["clients"] += _member_once(db, baitul, "client", p.name_en, phone, person_=p,
                                             status="linked" if shared else "invited", ref_no=f"BS-27-{101 + n:03d}",
                                             group_id=g.id)
        if db.get(TravelGroup, "umrah-feb") is not None:
            added["clients"] += _member_once(db, baitul, "client", "Morsheda Begum", PHONES["morsheda"],
                                             ref_no="BS-27-131", group_id="umrah-feb")
        if db.get(TravelGroup, "hajj-a") is not None:
            added["clients"] += _member_once(db, baitul, "client", "Jamal Uddin", "01700000620",
                                             ref_no="BS-27-132", group_id="hajj-a")

    if mgh is not None and mgh.clinic_id:
        for i, (en, bn, sex, days, skip) in enumerate(MGH_PATIENTS):
            tid = f"TT-52{i:02d}-{(4409 * (i + 5)) % 10000:04d}"
            if db.scalar(select(Person.id).where(Person.tika_id == tid)) is None:
                p = _roster_person(db, tid, en, bn, today - timedelta(days=days), sex, f"0171100{i:04d}",
                                   clinic=mgh.clinic_id, area="Mugda Ward 6", skip=skip, place="Mugda General Hospital",
                                   today=today, guardian="Guardian (synthetic)" if days < 18 * 365 else None)
                _grant_once(db, p, "clinic_share", f"clinic:{mgh.clinic_id}")
                added["mgh_patients"] += 1
    db.flush()
    random.setstate(rng_state)
    return added


def seed(db: Session) -> dict:
    random.seed(21)  # same data every run
    db.execute(text("truncate " + ", ".join(f"tika.{t}" for t in WIPE) + " cascade"))
    today = clock.today(db)
    rules = load_rules()
    series_by_code = {}
    for s in rules["series"]:
        series_by_code.setdefault(s["vaccine"], s)

    # Facilities (FR-RAB-01 nearest rabies vaccine). Coordinates are approximate and synthetic.
    db.add_all([
        Clinic(id=W7, name="Mugda Ward 7 Clinic", ward=WARD, lat=23.7311, lng=90.4296, services=["epi", "td", "hpv", "travel"], hours="Sat–Thu 9:00 AM–5:00 PM"),
        Clinic(id=MCH, name="Mugda Medical College Hospital", ward=WARD, lat=23.7325, lng=90.4319, services=["rabies", "epi"], hours="Open 24 hours"),
        Clinic(id="mugda-gen", name="Mugda General Hospital", ward="Mugda Ward 6", lat=23.7362, lng=90.4362, services=["rabies"], hours="Open until 8:00 PM"),
        Clinic(id="shishu", name="Dhaka Shishu Hospital", ward="Sher-e-Bangla Nagar", lat=23.7738, lng=90.3713, services=["rabies", "epi"], hours="Open 24 hours"),
    ])
    db.add(Agency(id="baitul-safar", name="Baitul Safar Hajj & Umrah", licence="Sample licence · Dhaka"))
    db.flush()
    seed_organizations(db)

    # ---------------- Rina's household ----------------
    rina = person(db, "TT-2048-0312", "Rina Akter", "রিনা আক্তার", years_ago(today, 32, 40), "F",
                  phone=PHONES["rina"], nid="4612049871")
    karim = person(db, "TT-1082-4951", "Karim Akter", "করিম আক্তার", years_ago(today, 38, 90), "M",
                   phone=PHONES["karim"], nid="1988269451234", area="Dubai (abroad)")
    abdul = person(db, "TT-7701-6204", "Abdul Karim", "আবদুল করিম", years_ago(today, 67, 200), "M",
                   phone=PHONES["abdul"], nid="19592694511054321")
    rafi = person(db, "TT-2017-0834", "Rafi Akter", "রাফি আক্তার", years_ago(today, 9, 120), "M",
                  phone=PHONES["rina"], brn="20172694511023456", guardian="Rina Akter")
    nusrat = person(db, "TT-2012-7716", "Nusrat Akter", "নুসরাত আক্তার", years_ago(today, 14, 60), "F",
                    phone=PHONES["rina"], brn="20122694511077160", guardian="Rina Akter")
    baby = person(db, "TT-2026-1201", "Baby Akter", "শিশু আক্তার", today - timedelta(days=6), "F",
                  phone=PHONES["rina"], guardian="Rina Akter")
    db.flush()

    for i, d in enumerate([years_ago(today, 16), years_ago(today, 16, -30), years_ago(today, 15, 120),
                           years_ago(today, 14, 120), years_ago(today, 13, 100)]):
        dose(db, rina, "TD", i + 1, d, "Mugda Ward 7 Clinic")
    dose(db, karim, "TD", 2, years_ago(today, 1, 200), "Mugda Ward 7 Clinic")  # history: no Td rule for men
    dose(db, abdul, "FLU", 1, today - timedelta(days=360), "Mugda Ward 7 Clinic")
    dose(db, abdul, "MEN_ACWY", 1, today - timedelta(days=28), "Mugda Ward 7 Clinic", product="conjugate")
    pep_start = today - timedelta(days=6)
    pep = Course(id=uuid.uuid4(), person_id=rafi.id, type="rabies_pep", start_date=pep_start, rules_version=RULES_VERSION, facility_id=MCH)
    db.add(pep)
    db.flush()
    dose(db, rafi, "RABIES", 1, pep_start, "Mugda Medical College Hospital", course=pep)
    dose(db, rafi, "RABIES", 2, pep_start + timedelta(days=3), "Mugda Medical College Hospital", course=pep)
    dose(db, nusrat, "HPV", 1, today - timedelta(days=109), "Mugda Ward 7 Clinic")

    link(db, rina, karim, "spouse", "spouse")
    for child in (rafi, nusrat, baby):
        link(db, rina, child, "parent", "child")
        link(db, karim, child, "parent", "child")
    link(db, abdul, karim, "parent", "child")
    link(db, rina, abdul, "caregiver", "cared_for")

    # Minors: parents manage automatically until 18 (FR-FAM-02). Rina gets the first reminder, Karim the escalation.
    for child in (rafi, nusrat, baby):
        grant(db, child, rina, "manage", "auto", "first")
        grant(db, child, karim, "manage", "auto", "escalation")
    # Adults share only by invite + consent (FR-FAM-03).
    grant(db, abdul, rina, "manage", "invite", "first")       # Rina is Abdul's caregiver
    grant(db, abdul, karim, "view", "invite", "escalation")
    grant(db, rina, karim, "view", "invite", "escalation")
    grant(db, karim, rina, "view", "invite", "none")
    for p in (rina, karim, abdul):
        consent(db, p, "family_share", "linked_family")
    consent(db, abdul, "manage", f"person:{rina.tika_id}")
    for p in (rina, karim, abdul, rafi, nusrat, baby):
        consent(db, p, "clinic_share", f"clinic:{W7}")  # registered at Ward 7, clinic may see the record
    consent(db, abdul, "agency_status", "agency:baitul-safar")

    account(db, PHONES["rina"], "family", "Rina Akter", person_id=rina.id)
    account(db, PHONES["karim"], "family", "Karim Akter", person_id=karim.id)
    account(db, PHONES["clinic"], "clinic", "Mugda Ward 7 care team", clinic=W7)
    account(db, PHONES["agency"], "agency", "Baitul Safar staff", agency="baitul-safar")
    account(db, PHONES["admin"], "admin", "Tika admin")
    db.flush()
    seed_billing(db)
    seed_accounts(db)
    # Synthetic stand-in for the government SIM registry: each household adult's phone is registered to their NID.
    for key, nid in (("rina", "4612049871"), ("karim", "1988269451234"), ("abdul", "19592694511054321")):
        db.add(DemoSimRegistry(phone_hash=phone_lookup_hash(PHONES[key]), nid_hash=hash_identifier("nid", nid)))

    # ---------------- 40 Ward 7 patients ----------------
    overdue_count = 0
    for i, (name_en, name_bn, sex) in enumerate(WARD_NAMES):
        phone = f"0171000{i:04d}"
        tika_id = f"TT-{3000 + i:04d}-{(7919 * (i + 3)) % 10000:04d}"
        if i < len(OVERDUE):
            code, no, late = OVERDUE[i]
            d = next(x for x in series_by_code[code]["doses"] if x["no"] == no)
            dob = today - timedelta(days=d.get("min_age_days", 0) + late)
            p = person(db, tika_id, name_en, name_bn, dob, sex, phone=phone, guardian="Guardian (synthetic)")
            history = fill_history(p, today, skip=(code, no))
            overdue_count += 1
        else:
            kind = i % 4
            if kind == 0:   # child up to date
                dob = today - timedelta(days=random.randint(60, 700))
            elif kind == 1:  # woman 15-49 on her Td course
                dob = years_ago(today, random.randint(18, 40), random.randint(0, 300)); sex = "F"
            elif kind == 2:  # older adult with flu
                dob = years_ago(today, random.randint(66, 80), random.randint(0, 300))
            else:            # school-age child, nothing open
                dob = years_ago(today, random.randint(6, 9), random.randint(0, 300))
            p = person(db, tika_id, name_en, name_bn, dob, sex, phone=phone,
                       guardian="Guardian (synthetic)" if kind in (0, 3) else None)
            history = fill_history(p, today)
        for g in history:
            dose(db, p, g.vaccine_code, g.dose_no, g.date, "Mugda Ward 7 Clinic")
        consent(db, p, "clinic_share", f"clinic:{W7}")

    # ---------------- Pilgrimage agency (same travellers as the Round 1 portal) ----------------
    groups = [TravelGroup(id="hajj-a", agency_id="baitul-safar", label="Hajj 2027 · Group A", departs=date(2027, 5, 10), size=45),
              TravelGroup(id="umrah-feb", agency_id="baitul-safar", label="Umrah · February", departs=date(2027, 2, 8), size=28)]
    db.add_all(groups)
    db.flush()
    db.add(TravelMember(group_id="hajj-a", person_id=abdul.id))
    travellers = [
        # group, name_en, name_bn, age, tika_id, (acwy date, product) | None, flu date | None, consented
        ("hajj-a", "Rahima Khatun", "রহিমা খাতুন", 61, "TT-6512-1180", (date(2023, 2, 14), "polysaccharide"), None, True),
        ("hajj-a", "Golam Mostafa", "গোলাম মোস্তফা", 58, "TT-6803-2291", (date(2024, 6, 2), "conjugate"), date(2026, 10, 30), True),
        ("hajj-a", "Hasina Begum", "হাসিনা বেগম", 55, "TT-7104-0057", None, None, True),
        ("hajj-a", "Anwar Hossain", "আনোয়ার হোসেন", 49, "TT-7709-3318", (date(2022, 1, 10), "conjugate"), None, True),
        ("hajj-a", "Fatema Zohra", "ফাতেমা জোহরা", 44, "TT-8202-4410", (date(2026, 9, 15), "conjugate"), None, True),
        ("hajj-a", "Nurul Islam", "নুরুল ইসলাম", 72, "TT-5408-7765", None, None, True),
        ("hajj-a", "Selina Parvin", "সেলিনা পারভীন", 52, "TT-7406-5521", (date(2026, 8, 1), "conjugate"), None, False),
        ("umrah-feb", "Shahidul Alam", "শহিদুল আলম", 52, "TT-7406-1123", (date(2026, 12, 1), "conjugate"), None, True),
        ("umrah-feb", "Morium Nesa", "মরিয়ম নেসা", 47, "TT-7911-2208", (date(2025, 12, 20), "conjugate"), date(2026, 11, 2), True),
        ("umrah-feb", "Tariqul Islam", "তরিকুল ইসলাম", 39, "TT-8705-9931", None, None, True),
    ]
    for i, (gid, en, bn, age, tid, acwy, flu, ok) in enumerate(travellers):
        t = person(db, tid, en, bn, years_ago(today, age, 50), "F" if en.split()[0] in ("Rahima", "Hasina", "Fatema", "Selina", "Morium") else "M",
                   phone=traveller_phone(i), clinic=None, area="Dhaka")
        db.flush()
        db.add(TravelMember(group_id=gid, person_id=t.id))
        if acwy:
            dose(db, t, "MEN_ACWY", 1, acwy[0], "Dhaka travel clinic", product=acwy[1])
        if flu:
            dose(db, t, "FLU", 1, flu, "Dhaka travel clinic")
        if ok:  # status-only sharing with the agency, withdrawable (NFR-PRV-01)
            consent(db, t, "agency_status", "agency:baitul-safar")

    # ---------------- Campaign (FR-NEW-02) ----------------
    db.add(Campaign(vaccine_code="OPV", title_en="Polio drops campaign", title_bn="পোলিও টিকা ক্যাম্পেইন",
                    age_min_days=0, age_max_days=1825, area=WARD,
                    start_date=today + timedelta(days=3), end_date=today + timedelta(days=5)))
    from seed.catalogue import seed_catalogue
    from seed.pricing import seed_pricing
    cat = seed_catalogue(db)
    prices = seed_pricing(db)
    from seed.stock import seed_stock
    prices["stock_lots"] = seed_stock(db)
    from seed.stock import seed_sessions
    prices["sessions"] = seed_sessions(db)
    rosters = seed_rosters(db)
    db.commit()
    return {"today": today.isoformat(), "household": 6, "ward_patients": len(WARD_NAMES),
            "overdue_children": overdue_count, "travellers": len(travellers) + 1, **rosters, **cat, **prices}


if __name__ == "__main__":
    import sys
    with SessionLocal() as session:
        if "--orgs-only" in sys.argv:  # adds missing demo organisations, plans, admin roles; wipes nothing
            from seed.catalogue import seed_catalogue
            from seed.pricing import seed_pricing
            print({"organizations_added": seed_organizations(session), **seed_billing(session),
                   "traveller_phones_added": backfill_traveller_phones(session),
                   "demo_accounts_ready": seed_accounts(session), **seed_rosters(session),
                   **seed_catalogue(session), **seed_pricing(session)})
            from seed.stock import seed_stock
            print({"stock_lots_added": seed_stock(session)})
            from seed.stock import seed_sessions
            print({"sessions_added": seed_sessions(session)})
            session.commit()
        else:
            print(seed(session))
