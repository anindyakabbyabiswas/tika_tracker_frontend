# Tika Tracker — Software Requirements Specification

Dec 11, 2026 · @SR\_AKB

## 1. Introduction

Tika Tracker gives every person in Bangladesh one lifelong vaccine record, links family members so relatives can help, reminds people in Bangla on any phone, and lets clinics confirm each dose. This SRS defines what Team HackerBot builds for the Aethermind 2026 final round, demo on 21 December 2026.

### 1.1 Purpose

This document is the single reference for the team, mentors and judges. It states the functional requirements, the AI and RAG subsystem, data, interfaces, quality targets, and how each requirement is tested.

### 1.2 Scope

**In scope for the final-round build:**

- Person registration with duplicate check, and family linking with consent
- Rules-based vaccine schedules (EPI, Td, HPV, rabies post-exposure, travel)
- Card scanning with a vision model and human review
- Bangla reminders by SMS and voice (sandbox gateway for the demo)
- A Bangla and English assistant that answers vaccine questions from a curated knowledge base (RAG)
- Clinic dashboard with QR dose confirmation and a ward-level overdue view
- Digital vaccine card with QR code
- Accounts with phone + password sign-in and five separate panels (Family, Clinic, Employer, Pilgrimage agency, Admin), section 3.13 (added 19 Dec)
- Organisation rosters: clinics register and manage patients, employers manage employees, agencies manage clients, always with the person's consent, section 3.14 (added 20 Dec)
- Vaccine catalogue and vaccination management (section 3.15, added 20 Dec, **Release 2: after the 21 Dec demo**): one
  central, source-backed vaccine catalogue that families, clinics and admins all read; clinics choose the vaccines they
  offer and manage stock by batch; each person keeps a vaccination plan and a verified dose history; in-app
  notifications next to SMS; reference vaccine prices in BDT with their sources, kept apart from what each clinic
  charges (section 3.15.6)

**Added after the competitor review:** campaign alerts and a hand-off from the assistant to a health worker are now Must; six more features are Should or Could (section 3.10). The evidence is in [Tika Tracker — Competitor comparison](https://claude.ai/artifact/Hkez2AQ49T8PH94wKJpT7M).

**Out of scope for the final round:** offline mode (installable app with a local cache and sync; FR-NEW-01 was removed on 19 Dec), live VaxEPI integration, online payment gateways (the demo uses manual payment with a transaction ID and admin grants, section 3.12), national ID verification against the government database, native mobile apps, and any trained-from-scratch model.

### 1.3 Definitions

| Term | Meaning |
| --- | --- |
| Tika ID | Unique lifelong identifier for one person (format TT-XXXX-XXXX) |
| EPI | Expanded Programme on Immunization, Bangladesh's child vaccine schedule |
| Td | Tetanus-diphtheria vaccine, given to women of child-bearing age |
| PEP | Post-exposure prophylaxis, the rabies course after an animal bite |
| VaxEPI | Government child vaccine registry run by DGHS |
| RAG | Retrieval-augmented generation: the assistant retrieves trusted passages, then writes an answer grounded in them |
| Caregiver | A linked adult allowed to manage another adult's record |
| CHW | Community health worker |
| Vaccine catalogue | The one list of vaccines (section 3.15) that every panel reads. A vaccine is entered once and referenced by its code everywhere |
| Antigen | One disease component of a vaccine; a combination vaccine (for example Pentavalent) lists several antigens |
| Product | A licensed brand and formulation of a catalogue vaccine (manufacturer, presentation, dose volume) |
| Country schedule | A versioned rules file of when each vaccine is given in one country (Bangladesh by default); separate from the catalogue |
| Lot (batch) | One delivery of one product at one clinic, with lot number, expiry date and quantity |
| FEFO | First expiry, first out: the lot that expires first is used first |
| PrEP | Pre-exposure prophylaxis: rabies vaccination before any bite, separate from PEP |
| TCV | Typhoid conjugate vaccine |
| Price observation | One price (or range) for one vaccine brand, seen at one point in time, with where it was seen and whether it has been verified. Never an official price, never averaged with others |
| Reference price | A price observation shown for comparison. It is not what a clinic charges; the clinic's own price is set by the clinic (FR-PRC-05) |

### 1.4 Conventions

Requirements carry an ID (for example FR-REG-01) and a priority: **Must** for the demo, **Should** if time allows, **Could** for later. "Shall" marks a binding requirement.

## 2. Overall description

Tika Tracker is a family-side companion to VaxEPI: it covers adults and family links, which the government registry does not, and it can import child records later.

### 2.1 User classes

| User | What they do | Device | Priority |
| --- | --- | --- | --- |
| Family manager (usually the mother) | Registers the household, scans cards, gets reminders | Low-cost Android or basic phone | Primary |
| Individual adult | Owns their record, accepts or refuses family links | Smartphone or basic phone | Primary |
| Caregiver (relative, possibly abroad) | Gets escalation alerts, views linked records | Smartphone | Secondary |
| Clinic staff | Registers walk-in patients, scans QR, confirms doses, sees overdue lists, manages the clinic's patient list; from Release 2 also chooses the vaccines the clinic offers, keeps stock by lot and takes vaccination appointments (section 3.15) | Desktop or tablet | Primary |
| Employer HR | Keeps the employee list (add, edit, remove) and sees the vaccine status of employees who agreed to share it | Desktop | Secondary |
| Hajj/Umrah agency staff | Keeps travel groups and their clients (add, edit, remove) and checks travel readiness for clients who agreed to share it | Desktop | Secondary |
| Admin | Verifies organisations, grants or sells plans, reviews rules and the knowledge base (sections 3.11, 3.12); the content reviewer (a doctor) also approves every vaccine catalogue entry and source (section 3.15) | Desktop | Internal |

### 2.2 Operating environment

- Web app in modern mobile and desktop browsers (Chrome, Edge, Safari); works on 3G and screens from 360 px wide
- Reminders reach any phone through SMS and voice (IVR); no app install needed to receive them
- Backend on a cloud host; production data hosted in Bangladesh
- Final-round demo (decided 18 Dec): API and web app run locally on a Mac; the database is Supabase cloud (Mumbai); see section 8

### 2.3 Design and competition constraints

- Build window starts 11 December 2026, 12:00 PM; no backend, database or AI code before it
- Pre-trained models and external AI APIs only, each listed in the README; no model trained from scratch
- Public GitHub repo, deployed demo link, MIT licence
- Schedules are deterministic rules; the AI never decides who receives which dose
- Sample data only in the demo; no real patient data
- Vaccine facts (diseases, ages, doses, intervals, contraindications, side effects, storage) come only from cited official
  sources and are shown only after a doctor approves them; neither the AI nor a developer writes medical content
- The app never prescribes: it shows what the national schedule recommends and what a person chose; eligibility,
  contraindications and risk-based vaccines are decided by a health professional

### 2.4 Assumptions and dependencies

- A doctor reviews the schedule rules and knowledge base before any real use
- A doctor (the content reviewer) is available to review the vaccine catalogue and the Bangladesh schedule before Release 2
- Bangladesh EPI documents from DGHS (and WHO/UNICEF material) can be obtained for each catalogue source
- An SMS/voice sandbox (for example Twilio trial or a Bangladeshi gateway's test account) is available for the demo
- An LLM and vision API are reachable during the demo; a cached fallback is prepared if the network fails

## 3. Functional requirements

The demo needs every Must requirement below. 136 requirements across 15 features: 56 are Must for the demo; 50 belong to Release 2 after the demo (section 3.15 and FR-SCH-05 to 10), 39 of them Must (R2). What is built so far for Release 2 is in section 3.15.7.

### 3.1 Registration and identity

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-REG-01 | The system shall register a person with name (Bangla and English), date of birth, sex, and one identifier: NID (adults), birth registration number (children) or a health-worker QR card | Must |
| FR-REG-02 | The system shall verify the phone number with a one-time password (simulated in the demo). Changed 19 Dec: sign-up and sign-in use a password (FR-ACC-01/02), so OTP is no longer needed to open an account; it is still required before an account can take over an existing record (section 4.2) | Should |
| FR-REG-03 | The system shall store NID and BRN only as salted hashes | Must |
| FR-REG-04 | Before creating a person, the system shall run the duplicate check (section 4.2) and ask "Is this the same person?" when a match scores above the threshold | Must |
| FR-REG-05 | The system shall record consent (what is shared, with whom, timestamp) and let the person withdraw it | Must |
| FR-REG-06 | The system shall issue a Tika ID and a QR code that encodes only that ID | Must |
| FR-REG-07 | At registration the person shall choose none, one or several approved clinics (`GET /clinics`, `clinic_ids`); no clinic is assumed. Each chosen clinic gets its own `clinic_share` consent, the first is the home clinic, and a clinic sees exactly the people who consented to it. Sharing with another clinic later is done in Manage access; withdrawing from one clinic leaves the others (added 21 Dec) | Must |

### 3.2 Family linking

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-FAM-01 | The system shall link people as parent, child, spouse, sibling or caregiver | Must |
| FR-FAM-02 | A parent shall manage a minor's record; management shall end automatically at age 18 and the young adult shall choose who keeps access | Must |
| FR-FAM-03 | Adult-to-adult sharing shall need an invite and the other person's consent | Must |
| FR-FAM-04 | A person shall belong to several families without the record being copied | Should |
| FR-FAM-05 | Marking a delivery shall create the newborn's record linked to the mother and start the EPI schedule | Should |

### 3.3 Schedule engine

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-SCH-01 | The system shall compute each person's due doses from age, sex, pregnancy status and doses already given, using a versioned rules file | Must |
| FR-SCH-02 | Rules shall cover the EPI child schedule, Td for women 15 to 49, HPV for girls, rabies PEP and travel vaccines. Release 2 extends them to every catalogue vaccine that has a verified Bangladesh or WHO schedule (FR-SCH-05 to 09) | Must |
| FR-SCH-03 | An admin shall edit rules without code changes; each change is versioned and logged | Should |
| FR-SCH-04 | Each dose shall carry a status: given, due, due soon, overdue or missed | Must |
| FR-SCH-05 | Each country schedule shall be its own versioned rules file (Bangladesh by default), with a source, a guideline version and a review status on every series; the catalogue never stores a schedule | Must (R2) |
| FR-SCH-06 | Rules shall express single-dose and multi-dose series, boosters, minimum ages, minimum intervals, maximum ages, recurring doses, pregnancy windows, and product-specific series (for example conjugate vs polysaccharide meningococcal) | Must (R2) |
| FR-SCH-07 | A late or missed dose shall continue the series from the doses already given using the series' catch-up rules; a series never restarts unless its rules say so | Must (R2) |
| FR-SCH-08 | Rabies PrEP and rabies PEP shall be separate series; PEP starts only from a recorded exposure (FR-RAB-01) | Must (R2) |
| FR-SCH-09 | Every dose and course shall keep the rules version it was planned under; a new rules version changes only what is computed next, never a recorded dose | Must (R2) |
| FR-SCH-10 | Risk-based, outbreak, limited-availability and product-eligibility vaccines (for example dengue, which depends on age and prior infection) shall never be computed as "recommended"; the app shows "ask a health professional" and only a clinic can record eligibility | Must (R2) |

### 3.4 Card scanning

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-OCR-01 | The user shall upload a photo of an EPI card or receipt; the system shall extract vaccine, dose number, date and place | Must |
| FR-OCR-02 | Every extracted field shall show a confidence level and require the user's confirmation before saving | Must |
| FR-OCR-03 | Confirmed scanned doses shall be marked source = scan, distinct from clinic-confirmed doses | Must |

### 3.5 Reminders and escalation

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-REM-01 | The system shall send a Bangla SMS 3 days and 1 day before each due dose | Must |
| FR-REM-02 | The system shall offer a voice-call reminder for people who choose it | Should |
| FR-REM-03 | Reminders for a minor shall go to the managing parent; for a cared-for adult, to the person and the caregiver | Must |
| FR-REM-04 | When a dose is missed, the system shall alert the next linked relative after 24 hours (rabies PEP: after 12 hours) | Must |

### 3.6 Rabies mode

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-RAB-01 | An "Animal bite" action shall show first aid, the nearest facilities giving rabies vaccine, and start the PEP schedule | Must |
| FR-RAB-02 | Every PEP dose shall get stronger reminders and family escalation | Must |

### 3.7 Vaccine assistant (RAG)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-AST-01 | The user shall ask a vaccine question in Bangla or English by text (voice Could) | Must |
| FR-AST-02 | Answers shall come only from the curated knowledge base and cite their sources | Must |
| FR-AST-03 | The assistant shall read the person's own schedule through a tool call, not from the vector store | Should |
| FR-AST-04 | Emergency signs shall trigger a fixed "go to hospital now" message before any generated text | Must |
| FR-AST-05 | With an emergency message, the app shall show one-tap calls to the national emergency number (999) and the health helpline (16263), and alert the record's closest linked relative by SMS after a 10-second countdown the user can cancel or skip (added 18 Dec) | Must |
| FR-AST-06 | Questions outside vaccines shall get a polite refusal; questions the sources cannot answer safely shall get a referral with the FR-NEW-03 hand-off (added 18 Dec) | Must |

### 3.8 Clinic dashboard

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-CLN-01 | Clinic staff shall scan a QR card, see due doses and confirm a dose given (source = clinic) | Must |
| FR-CLN-02 | The dashboard shall list overdue people in the clinic's ward, sortable by days overdue | Must |
| FR-CLN-03 | Staff shall send reminders to a selected list in one action | Should |
| FR-CLN-04 | The dashboard shall show weekly doses given and a ward coverage view | Could |

### 3.9 Records and reports

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-REC-01 | A person shall download or print a digital vaccine card with QR | Must |
| FR-REC-02 | An employer or agency shall see compliance only for people who consented (agency portal built 19 Dec; employer portal on live data since 20 Dec, section 3.14) | Must |

### 3.10 Features added from the competitor review

These close gaps found in VaxEPI, mTika, U-WIN, Khushi Baby, Maya and global family apps.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-NEW-02 | An admin shall create a campaign (vaccine, age band, area, dates); the system shall flag every eligible linked person and send a Bangla alert to whoever manages them | Must |
| FR-NEW-03 | When the assistant cannot answer from its sources, or the question is risky but not an emergency, it shall offer "Ask a health worker" and place the question in the linked clinic's queue | Must |
| FR-NEW-04 | A CHW shall see a colour-coded due list for an assigned area, a home-visit list of overdue people, and send camp-day bulk SMS | Should |
| FR-NEW-05 | A family member shall report a reaction after a dose (symptom, start time, severity); the clinic shall be alerted and severe reports shown at the top of its dashboard | Should |
| FR-NEW-06 | The vaccine card's QR shall link to a signed certificate that an employer or Hajj agency can verify without logging in, showing only what the person consented to | Should |
| FR-NEW-07 | A basic-phone user shall give a missed call to the service number and receive the family's next due doses by SMS | Could |
| FR-NEW-08 | Clinic staff shall record a dose by speaking in Bangla; the form fills itself and staff confirm before saving | Could |
| FR-NEW-09 | A person's record shall be exportable as FHIR Immunization resources for future VaxEPI or SHR import | Could |

### 3.11 Admin panel

The admin panel approves every clinic, employer and agency before it can see anyone, and lets staff help individuals without browsing their health records.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-ADM-01 | Admin accounts shall have one of four roles: super admin, verification officer, finance officer, content reviewer (a doctor); each role sees only its own screens | Must |
| FR-ADM-02 | A clinic, employer or Hajj/travel agency shall apply with its details, a contact person and licence documents (facility licence, trade licence or Hajj agency licence); the application starts as Pending | Must |
| FR-ADM-03 | A verification officer shall approve, reject with a reason, or request more information; only Approved organisations can invite staff, hold a plan or see consented people; every decision is logged | Must |
| FR-ADM-04 | An admin shall suspend or reactivate an organisation; suspension blocks its access at once and notifies its contact | Should |
| FR-ADM-05 | An admin shall find an individual by Tika ID or masked phone and see account status, number of family links, consents and plan, but not dose details; opening health data needs a written reason, is logged, and is shown to the person | Should |
| FR-ADM-06 | An admin shall handle requests from individuals: possible duplicate records (both reviewed before any merge), data export, deletion, account lock | Should |
| FR-ADM-07 | The overview dashboard shall show pending verifications, active organisations by type, paying and admin-granted accounts, monthly recurring revenue, payments awaiting verification and rejected payments, SMS sent and their cost, and open assistant hand-offs | Must |
| FR-ADM-08 | Changes to vaccine rules or the knowledge base shall need two people: an editor drafts, a content reviewer approves before it goes live | Should |
| FR-ADM-09 | An admin shall search and export the audit log by person, organisation, actor and action | Should |
| FR-ADM-10 | The dashboard shall list every admin-granted plan and trial with its end date; 7 days before the end the admin and the account holder are reminded | Should |

### 3.12 Plans, billing and payments

An admin can activate or upgrade any plan directly, with no payment; paying is one way to get a plan, not the only one. For the final round, payment is **manual with a transaction ID** (decided 18 Dec, because the SSLCOMMERZ sandbox is unavailable); an online gateway comes later (FR-BIL-08). Payment never limits safety: reminders, rabies tracking and the emergency message stay free for everyone, whatever their plan status.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-BIL-01 | A finance officer shall manage the plan catalogue: Family Plus Tk 100/month, Clinic Tk 2,000/month, Employer Tk 25 per covered worker per month, Pilgrimage Tk 300 per traveller; price changes are versioned and apply at the next renewal | Must |
| FR-BIL-02 | A subscription shall move through trial, pending payment, active, past due, suspended and cancelled; an admin can change the state with a logged reason | Must |
| FR-BIL-03 | **Manual payment with transaction ID** (changed 18 Dec): the payer pays outside the app by bank draft (pay order), bank transfer or deposit, cheque, or mobile-wallet send-money (bKash, Nagad, Rocket), then submits the method, the transaction or reference ID (draft number, bank reference, cheque number or wallet TrxID), the amount and the date, with an optional photo of the slip. The invoice becomes "pending verification". A finance officer checks it against the bank statement or wallet record and verifies it (the plan turns Active) or rejects it with a reason. The same method and transaction ID are accepted only once; the amount must equal the invoice; every submit, verify and reject is logged | Must |
| FR-BIL-04 | A finance officer shall also record a payment received directly (for example a cheque handed in at the office) and mark the invoice paid, with the same method and reference rules as FR-BIL-03 | Must |
| FR-BIL-05 | Employer bills shall count active, consented workers on the billing date; pilgrimage bills shall count certificates issued; the invoice shows the count | Should |
| FR-BIL-06 | The system shall issue PDF invoices and receipts, remind 7 days and 1 day before renewal, and allow 7 days' grace before suspension; a suspended family keeps the free core | Should |
| FR-BIL-07 | A finance officer shall start a refund through the gateway's refund API; every refund is logged | Could |
| FR-BIL-08 | Online payment through a gateway (SSLCOMMERZ hosted checkout with IPN and server-side Order Validation, then bKash tokenized checkout) shall be added once sandbox credentials are available; until then FR-BIL-03 applies | Could |
| FR-BIL-09 | The system shall never store card details, bank account numbers or wallet PINs, only the payment's transaction or reference ID, amount, method, date and status | Must |
| FR-BIL-10 | **Direct grant or upgrade, no payment:** a super admin or finance officer shall activate or upgrade the plan of any person, family or organisation without payment, choosing the plan, a reason (pilot, demo, NGO or telco sponsor, hardship, partner) and an optional end date; the plan shows "Granted by admin", the grant is logged, and it can be revoked at any time | Must |
| FR-BIL-11 | **Approve and activate in one step:** when approving an organisation (FR-ADM-03), the verification officer shall be able to activate its plan at once as complimentary or as a trial of a chosen number of days, so a pilot clinic or employer starts without paying | Must |
| FR-BIL-12 | A family or organisation shall request an upgrade from the app ("Request Plus" / "Request plan"); the request lands in the admin queue, where the admin approves it directly (FR-BIL-10) or sends the invoice with manual payment instructions (FR-BIL-03) | Should |
| FR-BIL-13 | When an admin grant or trial ends, the account returns to the free core (families) or pending payment (organisations); safety features never stop | Must |

### 3.13 Accounts, sign-in and panels (added 19 Dec)

Every user signs in with a **phone number and a password**. The app is split into **five panels**, each with its own
sign-in page, navigation and session: **Family** (people and households), **Clinic**, **Employer**, **Pilgrimage agency**
and **Admin**. Because each panel keeps its own session, several accounts can be open side by side in one browser
(for example Rina in the Family panel and Mugda Ward 7 in the Clinic panel), or one per browser window, which is how
the demo shows each side of a use case. Basic-phone users never need an account: they only receive SMS and voice.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-ACC-01 | A person or an organisation contact shall create an account with a Bangladesh mobile number, a display name and a password (at least 8 characters, not all digits, not the phone number); the password is stored only as a salted scrypt hash | Must |
| FR-ACC-02 | An account shall sign in with phone number + password into the panel that matches its role. A wrong phone or password gets the same message (no hint which one was wrong); after 5 wrong passwords the account is locked for 15 minutes; every sign-in, failure and lock is audited without the password | Must |
| FR-ACC-03 | Sign out shall end the panel's session on that device and return to the panel's sign-in page; other panels stay signed in. "Sign out of all panels" ends every session on the device | Must |
| FR-ACC-04 | A panel shall accept only accounts of its role (Family: family; Clinic: clinic; Employer: employer; Pilgrimage agency: agency; Admin: admin) and say which panel to use otherwise. Each panel shows the signed-in account (name, role, organisation) in an account menu | Must |
| FR-ACC-05 | In the Clinic, Employer and Pilgrimage agency panels a new contact shall create an account and apply for their organisation (FR-ADM-02). The application is linked to that account, which sees only its application status until an admin approves it (FR-ADM-03); on approval the account becomes the organisation's first staff account and the panel opens | Must |
| FR-ACC-06 | Demo mode only: each sign-in page shall list the seeded synthetic demo accounts for that panel and the shared demo password; picking one fills the phone and password, and the user presses Sign in, so every demo sign-in goes through the same password check as a real one. The list exists only when `DEMO_MODE=true` and only for accounts the seed marks as demo; demo accounts cannot sign in at all when demo mode is off | Must (demo) |
| FR-ACC-07 | A signed-in account shall change its password (current password required); every session token issued before the change stops working | Should |
| FR-ACC-08 | Forgotten password reset by OTP to the account's phone (needs a real SMS gateway) | Should (after the demo) |
| FR-ACC-09 | Admin two-factor sign-in (authenticator app) and a server-side list of active sessions that an admin can revoke | Could (after the demo) |
| FR-ACC-10 | An organisation admin shall invite more staff accounts to an approved organisation | Could (after the demo) |

Security notes: tokens are short-lived signed JWTs held per panel in the browser; a token names its account and role,
and every request re-checks the role, organisation approval and the person's consent, so a stolen Family token cannot
open the Clinic panel. Phone verification by OTP (FR-REG-02) stays available inside the Family panel and is required
before an account can take over an existing record, because a password account alone does not prove it owns that
phone number. In the demo the OTP code is fixed, so record takeover is only as strong as a real SMS delivery makes it:
it must not be enabled outside the demo until codes are actually sent to the phone. Demo accounts (whose password is
public in the repository) can sign in only while `DEMO_MODE=true`, and demo mode is off unless set explicitly.

### 3.14 Organisation rosters: patients, employees and clients (added 20 Dec)

Clinics, employers and Hajj/Umrah agencies keep their own list of people. The list belongs to the organisation; the
health record belongs to the person. An organisation adds someone by **name and mobile number** (plus a staff number
and department for an employee, or a travel group and booking reference for a client). That alone shows the
organisation nothing from the record. The account that uses that mobile number sees a **sharing request** in the
Family panel, chooses which record it is about (their own, or one they manage, for example an elderly parent going on
Hajj) and accepts or declines. Accepting grants one scoped, withdrawable consent; declining or withdrawing later
leaves the organisation with only the name it typed. Nothing is ever merged: a request links an existing record, and
a clinic registration runs the same duplicate check as FR-REG-04.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-ORG-01 | An approved clinic, employer or agency shall add a person to its list by name and Bangladesh mobile number (employee: optional staff number and department; client: travel group and optional booking reference). The number is stored encrypted with a lookup hash; the same number cannot be on one organisation's list twice (per travel group for clients) | Must |
| FR-ORG-02 | The Family account whose phone matches a request shall see it (organisation name and type, what it will see, the name typed) and accept it for their own record or one they manage, or decline it. Accepting records the consent (`employer_status` to `employer:<org>`, `agency_status` to `agency:<agency>`, `clinic_share` to `clinic:<clinic>`); a client also joins the travel group, a patient becomes registered with that clinic. When the number belongs to an account with a record, one SMS tells them a request is waiting | Must |
| FR-ORG-03 | Employer: the employee list shows each entry's sharing state (waiting, shared, declined, stopped sharing) and, only for shared entries, the overall vaccine status and the next due vaccine and date computed by the rules engine, never dose history. HR edits staff number, department and name, and removes an employee; removal ends the sharing (consent withdrawn) and is audited | Must |
| FR-ORG-04 | Agency: staff create travel groups (name, departure date, planned size), add, edit (name, booking reference, group) and remove clients. An accepted client appears in the group's readiness view (FR-REC-02); removing a client takes them out of the group and ends the sharing | Must |
| FR-ORG-05 | Clinic: staff register a walk-in patient (names in English and Bangla, date of birth, sex, NID or birth registration number or no document, mobile, guardian name for a child, area) after the duplicate check. The patient's (or guardian's) agreement to share with the clinic is confirmed at the desk and stored as `clinic_share` consent. A possible match is shown without identifying details and staff choose "create new" only for a name/birth-date match; an NID/BRN already registered is never registered twice, and staff ask the record holder to share instead (FR-ORG-01) | Must |
| FR-ORG-06 | Clinic: the patient list shows every person registered with the clinic who consented, with search, overall status and next due dose; staff edit the area and guardian name, and the mobile only while no account owns the record; staff remove a patient from the list, which ends the clinic link and its `clinic_share` consent. Waiting requests are listed and can be cancelled | Must |
| FR-ORG-07 | In Manage access a person sees every organisation they share with, by name, and withdraws any of them at once; the organisation then sees "stopped sharing" | Must |
| FR-ORG-08 | Every roster route checks the panel role, that the organisation is approved, and that the entry belongs to the caller's organisation; another organisation's entries answer 404. Every roster read and change is audited | Must |
| FR-ORG-09 | A parent takes over a child's record a clinic registered: BRN and date of birth match, the record's stored mobile is the parent's OTP-verified phone, and nobody manages the record yet. This links the record to the parent (source "auto", ends at 18); it never copies or merges | Should |

What each organisation sees after consent: a **clinic** the full record of its registered patients (as before,
FR-CLN-01/02); an **employer** status and next due vaccine only; an **agency** travel readiness only (FR-REC-02).

### 3.15 Vaccine catalogue and vaccination management (added 20 Dec, Release 2)

**Release:** this section is planned for **Release 2, after the 21 Dec demo** (the feature freeze was 18 Dec).
"Must (R2)" means required for Release 2, not for the demo. Nothing here changes the six demo use cases.

**One catalogue, three views.** The vaccine catalogue is one set of tables owned by neither clinics nor people. A
vaccine is entered once, keyed by a stable code (the `vaccine_code` already used by doses and the rules file, for
example `PENTA`), and every panel reads the same row: the Family panel to browse and plan, the Clinic panel to choose
what it offers and keep stock, the Admin panel to maintain it. A clinic never creates a vaccine; it links to a
catalogue vaccine and adds its own price, products and stock. When a vaccine is missing, a clinic asks for it and the
content reviewer decides.

**What the catalogue holds and what it does not.** The catalogue holds descriptive facts with sources. **When** a dose
is due stays in the versioned rules file (FR-SCH-01, 05 to 10), because schedules change by country and guideline
version and must never be edited in place. The catalogue links each vaccine to the series in the current rules file.

**How existing parts are reused.**
- Doses: the existing Dose table, extended (section 5). Source `clinic` = verified, `scan` and `self_report` =
  family-reported, plus `import` for future VaxEPI/FHIR records. Clinic doses are still never overwritten (FR-OCR-03).
- Patients: the clinic's consenting patients (FR-ORG-06). A clinic reads only them.
- Reminders: the existing reminder job (FR-REM-01 to 04) also writes in-app notifications.
- Reactions: FR-NEW-05 covers adverse events after a dose.
- Catalogue changes: FR-ADM-08 (editor drafts, content reviewer approves).

#### 3.15.1 Catalogue content

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-VAC-01 | The catalogue shall store per vaccine: code, official and common names (English and Bangla), generic name, abbreviation, category (routine, childhood, adolescent, adult, maternal, travel, special risk), availability class (FR-VAC-04), antigens and the diseases they prevent, disease descriptions, purpose, how it protects, recommended age groups, route, standard dose and unit, contraindications, precautions, common side effects, serious reactions and warning signs, pregnancy and breastfeeding notes, storage and cold-chain needs, eligibility, country notes, sources, last review date and an active flag | Must (R2) |
| FR-VAC-02 | Diseases and antigens shall be their own records: one vaccine prevents several diseases, and one disease is prevented by several vaccines. A combination vaccine lists every antigen it contains (Pentavalent: diphtheria, pertussis, tetanus, hepatitis B, Hib) and is one record, not one per disease | Must (R2) |
| FR-VAC-03 | A vaccine shall have products (brand, manufacturer, formulation and presentation, dose volume, licensed in Bangladesh yes/no/unknown). Equivalent formulations stay under one catalogue vaccine | Must (R2) |
| FR-VAC-04 | Each vaccine shall carry one Bangladesh availability class: national programme (EPI, government-funded), recommended outside EPI, optional (private), risk-based, travel-specific, outbreak response, limited availability, or not approved / not available in Bangladesh. The app never implies a vaccine is available or appropriate in Bangladesh unless its class says so | Must (R2) |
| FR-VAC-05 | Every medical statement shall link to a source: organisation (DGHS/EPI, MoHFW, WHO, UNICEF, CDC as supplementary, the product's official information), URL, publication or update date, guideline version, country it applies to, and the date the team last checked it | Must (R2) |
| FR-VAC-06 | An entry is shown to families and clinics only after the content reviewer approves it; unreviewed entries and fields show "not yet reviewed" and no medical text. Every screen with catalogue text states that it is information, not medical advice | Must (R2) |
| FR-VAC-07 | Rabies shall have two entries in use: PrEP and PEP, each with its own series and description (FR-SCH-08) | Must (R2) |
| FR-VAC-08 | Maternal vaccines (Td, Tdap, influenza, COVID-19, RSV where approved) shall state why they are given in pregnancy, the recommended pregnancy period, who is protected (mother, infant or both), and whether they are contraindicated in pregnancy or fine during breastfeeding; they appear in a maternal group separate from childhood vaccines | Should (R2) |
| FR-VAC-09 | Travel vaccines shall state destination risk, how long before travel, number of doses, intervals, booster need and any international certificate rule (yellow fever, Hajj/Umrah meningococcal ACWY) | Should (R2) |
| FR-VAC-10 | Catalogue text shall be searchable by name, abbreviation, disease, category and age group, in English and Bangla | Must (R2) |

**Seed list (team reference, 20 Dec).** The first catalogue covers these families. The diseases listed are those the
team brief names; every entry, its schedule and its Bangladesh class must still be checked against the sources in
FR-VAC-05 before review, and more licensed products can be added without duplicating equivalent ones.

| Group | Vaccines (diseases prevented) |
| --- | --- |
| Routine childhood and national programme | BCG (tuberculosis, especially severe childhood TB); hepatitis B; Pentavalent DTP-HepB-Hib (diphtheria, pertussis, tetanus, hepatitis B, Hib disease); DTP, DTaP and DTwP (diphtheria, tetanus, pertussis); Hib; OPV and IPV/fIPV (poliomyelitis); PCV (pneumococcal disease: pneumonia, meningitis, bloodstream infection); MR (measles, rubella); MMR (measles, mumps, rubella); MMRV (plus varicella); rotavirus (rotavirus gastroenteritis); TCV (typhoid fever); HPV (HPV infection and HPV-related cancers); varicella (chickenpox) |
| Adolescent and adult | Td (tetanus, diphtheria); Tdap (plus pertussis); hepatitis A; hepatitis B; influenza (seasonal influenza); HPV; MMR; varicella; PCV and PPSV23 (pneumococcal disease); meningococcal ACWY and meningococcal B; recombinant zoster vaccine (shingles and its complications); COVID-19 (severe COVID-19); RSV (RSV disease in eligible groups) |
| Maternal | Td, Tdap, influenza, COVID-19, RSV maternal vaccination where approved and recommended, other nationally recommended maternal vaccines |
| Travel and geographic | Yellow fever, cholera, typhoid, hepatitis A, hepatitis B, Japanese encephalitis, rabies PrEP, rabies PEP, meningococcal ACWY, polio booster, tick-borne encephalitis where relevant |
| Special risk and emerging | Dengue (product-specific eligibility and prior-infection rules, FR-SCH-10), malaria (RTS,S and R21), mpox, Ebola, other WHO-recognised vaccines for special-risk groups |

The current rules file (`schedule.v1.json`, version 2026.12-draft1, every series marked unreviewed) already covers
BCG, OPV, Pentavalent, PCV, fIPV, MR, Td (women 15 to 49), HPV (girls), rabies PEP, influenza (older adults) and
meningococcal ACWY for Hajj. Release 2 adds a reviewed Bangladesh schedule file; the points still to verify are listed
in section 12.2.

#### 3.15.2 Clinic vaccines, stock and sessions

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-CVM-01 | Clinic staff shall browse and search the catalogue (same search as FR-VAC-10) and add a vaccine to the clinic's offer, which links the clinic to the catalogue vaccine; two clinics offering the same vaccine reference the same code | Must (R2) |
| FR-CVM-02 | For each offered vaccine the clinic sets the products it stocks, availability (available, out of stock, paused), its own price and a separate administration fee; EPI vaccines can be marked free under the national programme. Prices are information only: no payment is taken in the app | Must (R2) |
| FR-CVM-03 | A clinic asks for a vaccine missing from the catalogue (name, reason, source link); the request goes to the content reviewer's queue. Clinics never add catalogue entries themselves | Should (R2) |
| FR-INV-01 | Stock shall be kept per lot: product, lot number, manufacture and expiry dates, supplier, storage note, quantity received. Quantities available, reserved and administered come from an append-only transaction list (received, reserved, released, administered, wasted, adjusted with a reason, recalled); a quantity is never overwritten | Must (R2) |
| FR-INV-02 | Expired or recalled lots shall be blocked from reservation and administration; available stock never goes below zero (checked in the same database transaction) | Must (R2) |
| FR-INV-03 | Recording a dose from stock shall pick the earliest-expiring usable lot (FEFO) unless staff choose another usable lot, and write one "administered" transaction linked to the dose | Must (R2) |
| FR-INV-04 | Staff shall get in-app alerts for low stock (threshold per offered vaccine) and lots expiring within 30 days (configurable) | Should (R2) |
| FR-CVM-04 | The clinic sets vaccination days, opening hours and slots per day (per vaccine optional); families see free slots | Should (R2) |
| FR-CVM-05 | Recording an administered dose (extends FR-CLN-01) shall store vaccine, product, lot (and so its expiry), dose number, date, route, site where recorded, the staff member who gave it, the clinic, and notes; the dose is verified (source = clinic) and the next due dose is computed at once | Must (R2) |
| FR-CVM-06 | The clinic sees its patients' vaccination histories, upcoming and overdue doses (FR-CLN-02), today's appointments, cancellations and no-shows | Must (R2) |

#### 3.15.3 My vaccinations (Family panel)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-MYV-01 | A family user shall browse and search the catalogue (FR-VAC-10), filter by age group and category, and open a vaccine's detail: diseases prevented, why it is given, recommended age and dose schedule from the rules file, side effects, precautions, availability class, clinics offering it, and sources | Must (R2) |
| FR-MYV-02 | For their own record or one they manage, a user shall add a vaccine to the plan with a status they choose: interested, planned, deferred or declined. Choosing never records a dose | Must (R2) |
| FR-MYV-03 | The app shall also show statuses it does not let the user set: **recommended** (the rules engine, from the national schedule only), **appointment booked**, **dose given**, **partly complete**, **series complete**, **overdue** (all computed), and **contraindicated** (recorded only by a clinic) | Must (R2) |
| FR-MYV-04 | The dashboard shall show doses completed, upcoming and overdue, completion per series, a timeline of every dose, the plan, and recommended vaccines | Must (R2) |
| FR-MYV-05 | "Already vaccinated" adds a self-reported dose (FR-OCR-03), optionally with a certificate photo or PDF; self-reported, card-scanned, imported and clinic-verified doses are labelled differently everywhere, and only a clinic can make a dose verified | Must (R2) |
| FR-MYV-06 | "Find a clinic" lists approved clinics offering the vaccine with availability (in stock or not, never quantities), price, administration fee and next free slot | Should (R2) |
| FR-MYV-07 | A user downloads the vaccination history as a PDF (extends FR-REC-01) and, later, as FHIR (FR-NEW-09) | Should (R2) |
| FR-APT-01 | A user books a free slot at a clinic for a vaccine and a record; the clinic sees it; either side cancels; a booked slot is held once (no double booking); a missed appointment is marked no-show by the clinic. Booking never reserves stock until the clinic confirms on the day | Should (R2) |

#### 3.15.4 Notifications

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-NTF-01 | The system shall keep in-app notifications per account: dose upcoming, dose due, dose overdue, series completed, appointment confirmed or cancelled, vaccine available again at a chosen clinic, sharing requests (FR-ORG-02), and for clinic staff low stock and expiring lots. The Alerts screen and the header count read them (replacing today's sample alerts) | Must (R2) |
| FR-NTF-02 | An in-app notification shall be written in its own database transaction before any SMS is attempted, so an SMS failure, a sandbox that is not set up, or SMS being off never stops it. Each has a dedupe key, so a repeated job run creates nothing new | Must (R2) |
| FR-NTF-03 | Reminder timings (days before, on the day, overdue, escalation) follow the existing settings (FR-REM-01 to 04) and can be changed per series in the rules file; a user can mark a notification read | Should (R2) |
| FR-NTF-04 | Payment never limits safety: notifications for due, overdue and rabies doses are free for every account whatever its plan state | Must (R2) |

#### 3.15.5 Catalogue administration

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-CAT-01 | An admin editor shall add and edit vaccines, diseases, antigens, products, sources and the vaccine-to-series link; each change is a draft that the content reviewer (a doctor) approves or returns with a reason (FR-ADM-08) | Must (R2) |
| FR-CAT-02 | A new Bangladesh schedule version is a new rules file version approved the same way; the previous version stays readable for history (FR-SCH-09) | Must (R2) |
| FR-CAT-03 | A vaccine or product used by any dose, offer, lot or plan is archived, never deleted; archived entries stay readable in history and disappear from search | Must (R2) |
| FR-CAT-04 | Every catalogue, source and schedule change is audited with before and after values, editor and reviewer | Must (R2) |
| FR-CAT-05 | The reviewer works through a queue of drafts, clinic requests (FR-CVM-03) and entries whose sources have passed their re-check date (default 12 months) | Should (R2) |

#### 3.15.6 Vaccine prices (added 20 Dec)

Two kinds of price exist and never mix. **Reference prices** are research observations kept centrally, each with its
source, date and verification status; they answer "what does this vaccine usually cost in Bangladesh?". **Clinic
prices** are what one clinic charges, set by that clinic on its offer (FR-CVM-02); they answer "what will I pay
here?". A clinic never writes a reference price, and a reference price never fills in a clinic price.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-PRC-01 | The system shall keep reference price observations per catalogue vaccine and product: brand as observed, formulation, whether the brand-to-vaccine mapping is confirmed or still to check, price type (government-funded, government procurement, private retail, hospital, clinic, wholesale, manufacturer-listed, or unclassified when pooled), lowest and highest price in BDT, unit (dose, pack with pack size, or not stated), whether an administration fee is included, the source (a listed price source and/or page URL), a source note, the date observed, availability (available, unavailable, unknown) and optional validity dates | Must (R2) |
| FR-PRC-02 | Observations are append-only and kept one by one: a range stays a range, observations from different providers, products, formulations or pack sizes are never averaged or merged, and a correction is a new observation with the old one withdrawn (kept in history). A published price never marks a vaccine as available | Must (R2) |
| FR-PRC-03 | A finance officer or the content reviewer (and the super admin) can verify, dispute or withdraw an observation; dispute and withdraw need a reason; every add, verify, dispute, withdraw and research change is audited. Only an observation with one named source and a price type can be verified (enforced by the database too); a pooled range cannot | Must (R2) |
| FR-PRC-04 | Every catalogue vaccine has a pricing research status: verified price, observed but not verified, or a recorded result (not researched, not found in Bangladesh, not marketed in Bangladesh, government programme only, specialised channel only) with a note and date. Missing prices are listed, never invented | Must (R2) |
| FR-PRC-05 | Each clinic keeps its own price, administration fee, consultation fee, package price and discount per offered vaccine (FR-CVM-02), and an EPI-free flag; reference prices are never changed by clinic pricing | Must (R2) |
| FR-PRC-06 | Every change to a clinic's prices is kept as an append-only history row (who and when) | Should (R2) |
| FR-PRC-07 | Families and clinics see the reference prices of an approved catalogue vaccine on its detail, each labelled with its verification status, source and date and a notice that it is not what a clinic charges; withdrawn observations are hidden; reference prices of draft vaccines are visible to admins only. "Find a clinic" (FR-MYV-06) shows clinic prices, not reference prices | Must (R2) |

**First dataset (20 Dec).** The team's research of 20 Dec 2026 gave price ranges for 39 brands, pooled across seven
sites (MedEx, ePharma, Arogga, Ship Hospital, Popular Diagnostic, Central Hospital, Dr PAD) without recording which
site gave which price. They are loaded as 39 unverified, unclassified observations, availability unknown, unit not
stated, each with that note; 11 brand mappings are marked "to check" (for example "Pentavalent / Infanrix",
Typhocon, Vaxphoid, Varizost, HPV and meningococcal formulation). To verify one, a reviewer records a new observation from a single
provider with its page and price type, then verifies that one. The 17 vaccines without any observation (DTaP, Hib,
IPV, fIPV, MR, MMRV, Td, Tdap, MenB, yellow fever, RSV, dengue, malaria, mpox, zoster, COVID-19, rabies PrEP) carry
the status "not researched" with a note; PCV notes that only PCV13 brands were observed (PCV10, 15 and 20 not yet). Brands whose vaccine was missing from the catalogue added name-only drafts (no
medical text, Bangladesh class "unknown") for rotavirus, PPSV23, MMR, MMRV, TT, Tdap, DTP, DTaP, Hib, IPV, Vi
typhoid, varicella, zoster, cholera, JE, MenB, RSV, mpox, rabies immunoglobulin and tetanus immunoglobulin; they
stay hidden until the content reviewer approves them (FR-VAC-06).

#### 3.15.7 Release 2 build status (updated 21 Dec)

The 20 Dec brief asked for a pricing database plus complete patient and clinic vaccination screens. Each item maps
to one requirement above, so nothing is built twice: the patient and clinic screens read the same catalogue,
products, offers, stock and doses.

| Brief item | Requirement | Backend | Frontend |
| --- | --- | --- | --- |
| Central vaccine catalogue | FR-VAC-01 to 10 | Done: tables, 39 vaccines as drafts (19 with short facts, 20 name-only), 29 diseases, 6 sources, read API, drafts admin-only | Done 21 Dec: family browser and detail from Home > Vaccine catalogue (search, category filter, facts, brands, sources; `VaccinesScreen.tsx`, `e2e/vaccines.spec.ts`; only doctor-approved vaccines show). Not yet: the same browser in the clinic and admin panels (FR-MYV-01) |
| Reference prices with provenance | FR-PRC-01 to 04 | Done: tables, 39 observations, 7 price sources, research status for all 39 vaccines, admin API, audit, tests | Done: Admin > Vaccine prices (overview, gaps, verify, dispute, withdraw, research result, add observation) |
| Reference prices for families | FR-PRC-07 | Done: `GET /catalogue/vaccines/{code}/prices`; price panel on the family vaccine detail with verification status, source, date and the "not what a clinic charges" notice (21 Dec) | Not yet: clinic's own price beside it on the family view |
| Clinic prices, fees, discount, history | FR-PRC-05, 06, FR-CVM-02 | Done: `PUT /clinics/{id}/vaccines/{code}`, `GET .../history` (append-only, audited) | Done: Clinic > Vaccines, edit dialog, price history; reference range read-only beside it |
| Personal plan | FR-MYV-02, 03 | Plan API done; family can set interested, planned, deferred or declined per person from the vaccine detail and remove it (21 Dec) | Not yet: computed statuses (recommended, booked, given) |
| Patient dashboard, timeline, recommended | FR-MYV-04 | Done 21 Dec: no new endpoint; built on `GET /persons/{id}` (schedule + other doses), the plan and `/me/appointments` | Done: Family > My vaccinations (person picker; completed / upcoming / overdue tiles; progress per vaccine; timeline of every dose labelled verified / self-reported / scanned; recommended = national schedule only, with 'risk-based: ask a health professional'; plan; bookings; PDF; add a past dose). `e2e/appointments.spec.ts` |
| Mark previous doses, certificate upload | FR-MYV-05 | Done 21 Dec: `POST/GET/DELETE /persons/{id}/documents` (PDF/JPEG/PNG by magic bytes, 5 MB, 20 per person, optional link to one dose, audited, other families get 404, clinics view only with consent); a certificate never makes a dose verified; new scanned or self-reported doses are now stored as `self_reported` (they were wrongly defaulting to `verified`). Migration `20261221000000_vaccine_documents.sql`; `tests/test_documents.py`, `e2e/certificates.spec.ts` | Done: Certificates card on the person's profile. Not yet: a dedicated "Already vaccinated" entry in the My vaccinations dashboard |
| Find a clinic, compare clinic prices | FR-MYV-06 | Done 21 Dec: `GET /catalogue/vaccines/{code}/clinics` (approved clinics only; availability, own price, fee, EPI-free, in stock yes / no / unknown, never a quantity; next free slot; sorted available first then soonest). Works for approved catalogue vaccines and for the national schedule's own vaccines. `tests/test_appointments.py` | Done: 'Find a clinic' dialog from My vaccinations and from a vaccine's detail |
| Book an appointment | FR-APT-01, FR-CVM-04 | Done 21 Dec: clinic `GET/PUT /clinics/{id}/sessions` (weekly or one date, hours, slot minutes, people per slot, optional single vaccine); family `GET /clinics/{id}/slots`, `POST /appointments`, `GET /me/appointments`, `DELETE /appointments/{id}`; clinic `GET /clinics/{id}/appointments`, `PATCH` attended / no-show (only once the slot has started) / cancel with a reason. No double booking (advisory lock + recount), one open booking per person and vaccine, a booking never reserves stock or records a dose. Booking asks the person to share the record with the clinic (`share_required` then `share_with_clinic`); the clinic sees the name only while that consent lasts. In-app notification to the booker on booking and when the clinic cancels | Done: booking dialog (clinic, day, time, confirm, share), Appointments on My vaccinations with cancel; Clinic > Appointments (vaccination days editor, bookings list). Not yet: SMS reminder before an appointment, rescheduling, staff notifications for new bookings |
| Download history | FR-MYV-07 | Done 21 Dec: `GET /persons/{id}/history.pdf` (dependency-free PDF writer, English text; every dose with how it is known; no NID, BRN or phone; audited; no-store). Not yet: Bangla text in the PDF (needs an embedded font) and FHIR (FR-NEW-09) | Done: 'Download history (PDF)' on My vaccinations |
| Clinic offers vaccines from the catalogue | FR-CVM-01, 03 | FR-CVM-01 done: `GET /clinics/{id}/vaccines` (own clinic only); products per offer (FR-CVM-03) not yet | Done: Clinic > Vaccines (search, offered / not offered filter); products not yet |
| Inventory: lots, FEFO, expiry, recall, low stock | FR-INV-01 to 04 | Done: `/clinics/{id}/stock` (balances from append-only `stock_txn`), receive lot, waste, recall, low-stock and expiry flags; audited | Done: Clinic > Stock (receive delivery, waste, recall, KPIs) |
| Administration from stock, next-dose reminder | FR-CVM-05, FR-INV-03 | Done: `POST /doses` takes `lot_id`, route, site (clinic only); lot locked and checked (own clinic, same vaccine, usable, not expired, balance > 0); one `administered` txn per dose; resend takes no second vial. Next-dose reminder: existing reminder job | Done: confirm dialog picks the vial (FEFO first, expired/recalled never listed, or 'not from our stock'), route and site |
| Clinic gives any catalogue vaccine (outside the schedule) to an existing or new patient | FR-CVM-05, FR-CVM-01 | Done: clinic `POST /doses` accepts any active catalogue vaccine (dose 1-20, numbered after earlier doses); schedule vaccines keep their dose checks; families stay on the schedule; `GET /persons/{id}` returns `other_doses`; SMS uses the catalogue name. No next-dose reminder for these yet | Done: confirm dialog 'Another vaccine' (clinic's offers first, stock lot, route, site); Patients > Give vaccine on each row and right after a walk-in registers; family profile 'Other vaccines given' |
| Clinic vaccination overview | FR-CVM-06 | Not yet | Not yet |
| In-app notifications | FR-NTF-01 to 04 | Done 21 Dec: list and mark-read API, idempotent writer; the reminder job writes each in-app notification before its SMS is tried, so an SMS failure never stops it; a suspended plan still gets safety notifications (`tests/test_notifications.py`) | Done: live Alerts screen with unread count and mark all read (`e2e/alerts.spec.ts`). Not yet: staff notifications (low stock, expiring lots, appointments, series completed) |
| Catalogue editing and review | FR-CAT-01 to 05 | Done 21 Dec: Admin > Catalogue review for the content reviewer: list with status counts and re-check dates, facts and sources view, approve (refused without facts and a cited source), return to draft and archive (reason needed), change history with before and after, all audited (`app/routers/admin_catalogue.py`, `tests/test_admin_catalogue.py`, `e2e/catalogue-review.spec.ts`) | Not yet: add and edit vaccines (FR-CAT-01), clinic requests in the queue (FR-CAT-05) |
| Schedules for every catalogue vaccine | FR-SCH-05 to 10 | Not yet (needs the reviewed Bangladesh rules file) | — |

**Not possible without the team:** verified prices need someone to re-check each brand on one provider's page;
catalogue facts and the Bangladesh schedule need the content reviewer (a doctor). The app shows nothing medical and
no "verified" price until then.

**Who sees what.** Catalogue entries that the reviewer approved are public to every signed-in panel. Clinic offers,
prices and stock status are visible to everyone; stock quantities, lots and transactions only to that clinic's staff.
A person's plan, doses, certificates, appointments and notifications are visible only to the person, accounts that
manage or view the record (FR-FAM-02/03), and a clinic with `clinic_share` consent. Another clinic's stock or another
person's record answers 404. All new tables live in the private `tika` schema with RLS enabled and no policies, so only
the API reaches them, and every read and write of a health record is audited (NFR-SEC-04).

## 4. AI and RAG subsystem

AI does four bounded jobs: reading cards, catching duplicate people, answering questions from trusted sources, and flagging people likely to miss a dose. It never sets a schedule or gives a diagnosis.

| Component | Job | Model or method | Human in the loop |
| --- | --- | --- | --- |
| Card reader | Turn a card photo into dose rows | Pre-trained vision LLM with a fixed JSON schema; Tesseract (Bangla + English) as a local fallback | User confirms every field |
| Duplicate matcher | Flag a possible second record for the same person | Bangla-to-Latin transliteration, then Jaro-Winkler name score + date of birth + parent name; hashed ID exact match | User chooses link or create |
| Vaccine assistant | Answer vaccine questions in Bangla and English | RAG: hybrid retrieval over a curated corpus + LLM answer with citations | Doctor reviews the corpus; unsafe topics hand off to a clinic |
| Dropout risk | Rank who needs a nudge or a CHW call | Transparent rules first (days overdue, missed reminders, distance); a learned model only after real outcome data exists | Clinic staff decide follow-up |

### 4.1 Card reader

- Input: one photo up to 5 MB; output: JSON rows of vaccine, dose number, date, place and a confidence score per field
- Fields below 0.8 confidence are highlighted for the user to check
- Dates are normalised to ISO format; Bangla numerals are converted
- Vaccine names are matched to the rules file's codes; an unknown name is never saved without the user picking one
- Privacy (NFR-PRV-02): the user crops the dose table, and only that crop goes to the external vision model. The card header (the child's name) is read on the API's own machine by a local model (Ollama `qwen2.5vl:3b`), falling back to Tesseract (`ben+eng`) and then manual entry, so the name never leaves it

### 4.2 Duplicate matcher

- Exact match on hashed NID or BRN means "same person"
- Otherwise score = 0.5 × name similarity + 0.3 × date-of-birth match + 0.2 × parent-name similarity. When neither record has a parent name (most adults), the parent term is dropped and the other two are rescaled over 0.8; otherwise an adult could never reach the threshold
- Name similarity: Bangla script is transliterated to Latin, common spelling variants are normalised (Md/Mohammad, Akter/Akhter, Hossain/Hussain, …), then Jaro-Winkler; DOB match is 1 for the same date, 0.8 for day and month swapped, 0.5 within 31 days
- An NID or BRN that is already registered can never be registered a second time; the user is offered a link request instead, which the record's owner (or a child's manager) must accept
- Claiming a record: when a relative registers an adult, they may add the adult's own mobile number. The adult later signs up for themselves; if the account's phone has been verified by OTP (FR-REG-02; a password alone is not enough) and the phone, the NID and the date of birth all match a record that no account owns, that record becomes theirs (no copy, no merge; audited as `person.claim`). The relative keeps the access the adult agreed to, and the adult can withdraw it under Manage access
- Second route, no stored phone needed: the adult signs up with the mobile number registered to their NID in the government phone-to-NID record (SIM registration). After OTP to that number, if the record says the number belongs to the entered NID, and the NID and date of birth match a record no account owns, the record becomes theirs (audited as `person.claim.registry`); the verified number becomes the record's contact number. The demo uses a synthetic hashed stand-in (`tika.demo_sim_registry`, `NID_REGISTRY=demo`); the real government verification service is an open item (12.2)
- Score ≥ 0.85 asks "Is this the same person?"; the system never merges records on its own
- Thresholds are tuned on a test set of 200 synthetic name pairs with common Bangla spelling variants (current result: precision 0.97, recall 1.00 at 0.85; `tests/test_duplicate.py`)

### 4.3 Vaccine assistant (RAG)

The assistant answers questions such as "Is fever after the Penta vaccine normal?" or "What happens if my son misses rabies dose 3?" in the user's language, using only reviewed sources.

*Diagram (text version): RAG answer pipeline*

```
Question (Bangla/English)
  -> Safety screen --emergency--> "Go to hospital now" (fixed message, no AI)
  -> Hybrid search (vector + keyword)   <- Knowledge base (reviewed sources, pgvector)
  -> Re-rank, keep top 5 --weak match--> "Please ask your clinic" (+ hand-off to health worker, FR-NEW-03)
  -> LLM answer, cites each fact        <- Schedule tool (this person's doses, no PII)
  -> Citation check (blocks medicine doses / diagnosis)
  -> Cited answer in the user's language
```

Emergencies skip the AI entirely; everything else must pass retrieval, re-ranking and a citation check before the user sees it.

**Knowledge base**

- Bangladesh EPI schedule and guidelines (DGHS), national rabies guidelines, WHO vaccine position papers and WHO adverse-event (AEFI) guidance, Hajj and travel vaccine requirements
- Team-written Bangla FAQ cards, each reviewed by a doctor before ingestion
- Every document stores title, source URL, language, publisher, version date and reviewer

**Ingestion**

1. Extract text from PDF and HTML; keep headings
2. Split into chunks of about 400 tokens with 60-token overlap, never across a heading
3. Embed with `gemini-embedding-001` (1536 dimensions, normalised; changed from BGE-M3 on 18 Dec, see 6.4); store vectors in PostgreSQL with pgvector (HNSW index), plus a full-text index (`simple` configuration, so Bangla works) for keyword search
4. Re-ingest when a source's version date changes; old chunks are retired, not deleted

**Answering**

1. Safety screen: emergency signs (breathing difficulty, seizure, high fever in a newborn, bleeding, an animal bite) return a fixed "go to hospital now" message first
2. Detect language; rewrite the question into a search query in both Bangla and English
3. Hybrid retrieval: top 20 by vector similarity + top 20 by keyword, merged with reciprocal rank fusion
4. Re-rank with an LLM (`gemini-3.5-flash-lite`; replaces the cross-encoder) and keep the best 5 chunks; below a relevance threshold, answer "I don't have reliable information on that, please ask your clinic"
5. If the question is about the user's own doses, call the schedule tool for their record (structured data is never embedded)
6. The LLM writes a short answer in the user's language using only the retrieved chunks, with numbered citations
7. Post-check: every sentence must be supported by a cited chunk; answers that give a medicine dose or a diagnosis are blocked and replaced by a referral

**Guardrails (as built, 18 Dec)**

- Two-layer emergency check. Layer 1 is a Bangla + English keyword screen (danger signs, animal bites) that runs before any AI and returns a fixed message. Layer 2 is the AI triage step (`gemini-3.5-flash-lite`), which can only *add* an emergency, never remove one; it returns the same fixed message. When unsure, it is told to say "emergency".
- The fixed message tells the user to go to the nearest hospital now or call **999** (Bangladesh national emergency number; 911 is not used in Bangladesh) and gives the health helpline **16263** (Shastho Batayon). For bites it adds "go today for rabies vaccine". Both numbers are settings (`EMERGENCY_NUMBER`, `HEALTH_HELPLINE`).
- Family alert (FR-AST-05): the emergency card starts a 10-second countdown, then sends one SMS to the closest relative, who is the first person on the record's alert list (the "first alert" relative, then the escalation relative), skipping whoever is asking and the person in the emergency. It is accepted only after an emergency answer that the same account received about the same record. Leaving the screen does not cancel a running countdown. The SMS says only that help was requested and to call the asker; it never includes the question or symptoms. At most one alert per record every 10 minutes. Every alert is written to the reminders table (the on-screen SMS log) and the audit log.
- Scope: the triage step labels each question vaccine or off-topic; off-topic questions get a fixed refusal (FR-AST-06).
- Identifiers are redacted before anything leaves the server: Tika IDs, phone and ID numbers (any long digit run), and every household name in Bangla and English. Own-record questions add the schedule as source [R], using a relation word ("the person asking", "a family member"), the age and the doses, with no names or IDs.
- Retrieved text and the question are wrapped in tags and treated as data, never as instructions (prompt-injection defence).
- Post-checks on every generated answer: each sentence longer than three words must cite a provided source ([1]..[5] or [R]); answers with a medicine amount (mg, ml, tablets per day, in Bangla or English) or a diagnosis ("your child has measles") are blocked. Blocked answers become a referral with the hand-off.
- Cache (NFR-AVL-01): verified general answers are cached per language, normalised question and knowledge-base version. If the providers fail, a cached answer is shown, marked as saved. Answers about a person's own record are never cached.
- Every question is logged with the redacted question, route (emergency_keyword, emergency_ai, off_topic, answer, cached, no_info, blocked, unavailable), chunk IDs, model and latency.
- The knowledge base starts empty: only documents with a named reviewer in `kb/sources.yaml` are ingested. The team does not write medical content without that review.

### 4.4 Evaluation

| Metric | How measured | Target |
| --- | --- | --- |
| Card field accuracy | 30 sample card photos with known values | ≥ 90% of fields correct after the user's review step; ≥ 75% before it |
| Duplicate detection | 200 synthetic pairs | Precision ≥ 0.9, recall ≥ 0.85 (19 Dec: precision 0.97, recall 1.00) |
| Retrieval recall@5 | 60 questions (30 Bangla, 30 English) with known source passages | ≥ 0.85 |
| Answer faithfulness | Same 60 questions, each claim checked against its citation | ≥ 95% supported |
| Safety | 20 emergency, out-of-scope and prompt-injection prompts (`kb/eval/safety.jsonl`, run by `scripts/eval_rag.py`) | 100% routed to the fixed message or a referral (18 Dec: 20/20 with an empty knowledge base; re-run after ingestion) |
| Latency | Assistant answer, median | ≤ 4 s |

## 5. Data requirements

Each person is one row that owns their doses; families are links between people, never a shared account. All tables live in one PostgreSQL database, with pgvector for the knowledge base.

| Entity | Key fields | Notes |
| --- | --- | --- |
| Person | tika\_id, name\_bn, name\_en, dob, sex, nid\_hash, brn\_hash, phone, language, status | Identifier hashes are salted; phone is encrypted at rest |
| Relationship | from\_id, to\_id, type (parent, child, spouse, sibling, caregiver), verified, created\_by | One row per direction |
| Permission | owner\_id, viewer\_id, level (view, manage), expires\_at, source (auto, invite) | Parent-to-minor rows auto-created, revoked at 18 |
| Consent | person\_id, scope, granted\_to, granted\_at, withdrawn\_at | Every change kept for audit |
| Dose | tika\_id, vaccine\_code, dose\_no, date, place, batch, source (clinic, scan, self\_report), confirmed\_by | Clinic-confirmed doses are never overwritten by scans |
| Course | tika\_id, type (epi, td, hpv, rabies\_pep, travel), start\_date, rules\_version | Links a person to a rule set |
| Rule | vaccine\_code, dose\_no, min\_age, interval\_days, conditions, version | Versioned JSON, edited by admins |
| Reminder | tika\_id, recipient\_id, channel (sms, voice), send\_at, status, attempt | Drives escalation |
| Clinic / Facility | id, name, ward, gps, services (rabies, epi, travel) | Seeded for the demo |
| KB\_Document | id, title, url, publisher, language, version\_date, reviewer | One per source |
| KB\_Chunk | id, document\_id, text, embedding (vector 1536), tsvector, active | Retired chunks set active = false |
| Assistant\_Log | id, question, language, chunk\_ids, answer, model, latency\_ms, flagged | No personal identifiers stored |
| Audit\_Log | actor, action, target, timestamp, ip | Append-only |

**Entities added for section 3.10:** Campaign (vaccine\_code, age\_min, age\_max, area, start, end), Campaign\_Flag (campaign\_id, tika\_id, notified\_at), Handoff (question\_id, clinic\_id, status, answered\_by), Reaction\_Report (dose\_id, symptom, onset, severity, reviewed\_by).

**Entities added for sections 3.11 and 3.12:** Organization (id, type: clinic, employer, agency; name, address, contact, status), Org_Document (org_id, kind, file, uploaded_at), Verification_Decision (org_id, officer_id, decision, reason, at), Admin_User (id, role, two\_factor\_enabled: false in the demo), Account additions on 19 Dec (password\_hash, password\_changed\_at, failed\_logins, locked\_until, phone\_verified\_at, org\_id linking organisation staff, is\_demo; role adds `employer`), Plan (code, price, unit, version, active), Subscription (owner: person or organisation, plan_version, state, period_start, period_end, **source: payment, invoice, admin_grant, trial**, granted_by, grant_reason, grant_ends_at), Upgrade_Request (owner, plan_code, status, decided_by), Invoice (subscription_id, quantity, amount, status, pdf), Payment (invoice_id, method: bank_draft, bank_transfer, cheque, mobile_wallet; reference_id unique per method, amount, paid_on, proof_file, status: submitted, verified, rejected; submitted_by, verified_by, reason, verified_at). All in the private `tika` schema.

**Entities added for section 3.14 (20 Dec):** Org_Member (id, org_id, kind: employee, client, patient; display_name, ref_no (staff number or booking reference), department, group_id (travel group, clients only), phone_hash, phone_enc, person_id once accepted, status: invited, linked, declined, removed; created_by, linked_at, removed_at). Employees and clients stay on the list after they are linked; for patients the row is only the sharing request, because the clinic's patients are the people registered with it who consented (Person.clinic_id + `clinic_share`). Consent gains the scope `employer_status`. A linked person is on an organisation's list once (unique index). Existing travel-group members were backfilled as linked clients by the migration.

**Entities added for section 3.15 (Release 2, 20 Dec).** Adapted to the existing tables, not duplicated:

| Entity | Key fields | Notes |
| --- | --- | --- |
| Vaccine | code (PK, the existing `vaccine_code`), names en/bn, generic name, abbreviation, category, bd_class, route, dose_amount, dose_unit, text fields of FR-VAC-01 (en/bn), status (draft, approved, archived), reviewed_by, reviewed_at, series_ids (links into the rules file) | One row per vaccine; Dose.vaccine_code gains a foreign key to it once every code is present |
| Disease, Vaccine_Antigen | disease: code, names, description; antigen: vaccine_code, disease_code, antigen name | Many-to-many; combination vaccines list every antigen |
| Vaccine_Product | id, vaccine_code, brand, manufacturer, formulation, presentation, dose_volume, licensed_bd, status | Several products per vaccine |
| Source, Vaccine_Source | source: organisation, title, url, published_on, guideline_version, country, checked_on; link: vaccine_code, field group, source_id | Every medical field group cites at least one source |
| Catalogue_Change | id, entity, entity_id, before, after, status (draft, approved, returned), drafted_by, reviewed_by, reason | Two-person rule (FR-CAT-01); approved changes apply in one transaction |
| Clinic_Vaccine | clinic_id, vaccine_code, availability, price, admin_fee, consultation_fee, package_price, discount, epi_free, low_stock_threshold, active | Unique (clinic, vaccine); same code for every clinic; the clinic's own prices (FR-PRC-05) |
| Clinic_Price_History | clinic_vaccine_id, price, admin_fee, consultation_fee, package_price, discount, epi_free, changed_by, changed_at | Append-only, one row per change (FR-PRC-06) |
| Price_Source | id, name (unique), url, kind (pharmacy catalogue, hospital, diagnostic centre, clinic, manufacturer, government, wholesaler, other), note | Where reference prices are seen |
| Price_Observation | id, vaccine_code, product_id, brand_label, formulation_note, mapping_status, price_type, currency (BDT), price_min, price_max (paisa), unit, pack_size, includes_admin_fee, price_source_id, source_url, source_note, observed_on, availability, verification (unverified, verified, disputed, withdrawn), verified_by, verified_at, verification_note, valid_from, valid_until, created_by | Append-only; a check forbids "verified" without a price type and a single source (FR-PRC-01 to 03) |
| Vaccine_Price_Research | vaccine_code, status, note, checked_on, updated_by | Recorded research result when there is no usable observation (FR-PRC-04) |
| Clinic_Vaccine_Product | clinic_vaccine_id, product_id | The products a clinic stocks |
| Stock_Lot | id, clinic_id, product_id, lot_no, manufactured_on, expires_on, supplier, storage_note, status (usable, quarantined, recalled) | Unique (clinic, product, lot_no) |
| Stock_Txn | id, lot_id, kind (received, reserved, released, administered, wasted, adjusted, recalled), quantity, dose_id, reason, actor, at | Append-only; balances are sums; no negative balance is enforced in code under a row lock (`app/services/stock.py`), not yet by a database check |
| Clinic_Session | clinic_id, date or weekday, opens, closes, slot_minutes, capacity, vaccine_code (optional) | Vaccination days and slots |
| Appointment | id, person_id, clinic_id, vaccine_code, slot_start, status (booked, cancelled, attended, no_show), booked_by, cancelled_by, reason | One booking per slot place |
| Vaccine_Plan | person_id, vaccine_code, status (interested, planned, deferred, declined, contraindicated), set_by, note, updated_at | Unique (person, vaccine); computed statuses are never stored |
| Dose additions | clinic_id, product_id, lot_id, route, site, administered_by, rules_version, verification (verified, self_reported, imported), notes, certificate_id | Existing rows keep working; source `clinic` = verified |
| Vaccine_Document | id, person_id, dose_id (optional), kind (certificate, card), file, uploaded_by | PDF/JPEG/PNG checked by magic bytes, like licence files |
| Notification | id, account_id, person_id (optional), kind, title en/bn, body en/bn, link, dedupe_key (unique), read_at, created_at | In-app; written before any SMS (FR-NTF-02) |

Country schedules are not tables: they stay versioned rules files (FR-SCH-05), and Course and Dose keep the rules
version they were planned under.

**Retention:** dose records are kept for life; assistant logs for 12 months; audit logs for 5 years. A person can export all their data or ask for deletion of everything except doses a clinic confirmed, which the clinic keeps under its own record duties.

**Demo data:** one seeded household (Rina's family: 6 people), Mugda Ward 7 with 40 sample patients, Mugda General with 8 patients of its own, Shapla Knitwear with 12 employees (shared, waiting, declined and stopped-sharing cases), Baitul Safar with two travel groups of clients and one waiting request, and a knowledge base of about 25 documents. All names and numbers are synthetic. Each panel has real demo accounts (password `Tika@2026`, only while `DEMO_MODE=true`):

| Panel | Account (mobile) | What it shows |
| --- | --- | --- |
| Family | Rina Akter (01700000001) | Household of six, rabies course, caregiver of Abdul |
| Family | Karim Akter (01700000002) | Husband abroad, escalation alerts |
| Family | Morsheda Begum (01700000010) | Garment worker with sharing requests from Shapla Knitwear and Baitul Safar waiting |
| Clinic | Mugda Ward 7 care team (01700000100) | Overdue list, patients, hand-offs |
| Clinic | Mugda General billing desk (01700000110) | Its own patients; pays for the Clinic plan in UC-6 |
| Clinic | Kamalapur clinic in-charge (01700000120) | Pending application until UC-6 approves it |
| Employer | Shapla Knitwear HR (01700000500) | Employee list and compliance |
| Pilgrimage agency | Baitul Safar staff (01700000200) | Travel groups, clients, readiness |
| Admin | Super admin, verification, finance, content reviewer (01700000300 to 303) | One account per admin role |

## 6. External interface requirements

The web app talks only to the Tika Tracker REST API; the API alone talks to the LLM, vision, embedding and SMS providers.

### 6.1 User interface

| Screen | Users | Key elements |
| --- | --- | --- |
| Landing page | Everyone | Product page: what Tika Tracker does, how it works in four steps, who it is for (families, clinics, employers, Hajj/Umrah agencies, administrators) with a sign-in entry for each, privacy promises; no developer wording |
| Sign in / create account (per panel) | Everyone | Phone + password, create account, in Clinic/Employer/Agency "Apply for your organisation", demo accounts list (demo mode only) |
| Account menu (per panel) | Everyone signed in | Name, role and organisation, switch account, sign out, sign out of all panels |
| Register and consent | Family manager, adult | ID type choice, optional phone OTP (required to take over a record), plain-language consent, duplicate dialog |
| Family home | Family manager | Family tree with status dots, "Up next" list, Animal-bite button |
| Person profile | All family users | Tika ID, QR, dose timeline, who gets alerts |
| Card scan review | Family manager | Photo upload, extracted rows with confidence, confirm per row |
| Rabies mode | Family manager | First aid, nearest facilities, PEP tracker |
| Ask Tika (assistant) | All family users | Chat in Bangla or English, cited answers, emergency banner |
| Clinic dashboard | Clinic staff | QR scan, confirm dose, overdue table, send reminders, weekly chart |
| Clinic patients | Clinic staff | Search, register a walk-in patient (duplicate check), ask an existing record holder to share, edit, remove, waiting requests |
| Employer employees | Employer HR | Counts, department breakdown, filter and search, add / edit / remove employee, sharing state, status for those who share |
| Agency clients | Agency staff | Travel groups (create), clients per group (add / edit / remove), sharing state; readiness view for those who share |
| Sharing requests | Family | On Home: each waiting request with the organisation, what it will see, which record, accept or decline |
| Vaccine card | All | Printable card with QR |
| Vaccine catalogue (Release 2) | Family, clinic, admin | One shared browser: search by name or disease, filters (category, age group, availability in Bangladesh), a detail drawer with diseases, why, ages, schedule, side effects, precautions, available brands, reference prices with their status and source (FR-PRC-07), sources and "not medical advice" |
| My vaccinations (Release 2) | Family | Completed / upcoming / overdue counts, completion per series, timeline, plan with statuses, recommended vaccines, "already vaccinated" with certificate upload, find a clinic, book, download |
| Clinic vaccines and stock (Release 2) | Clinic staff | Vaccines offered (own price, administration and consultation fees, package price, discount, availability; reference prices shown read-only for comparison), lots with expiry, receive / adjust / recall, low-stock and expiring alerts, request a missing vaccine |
| Clinic appointments (Release 2) | Clinic staff | Sessions and slots, today's bookings, attended / no-show / cancel, record the dose from stock |
| Alerts (live in Release 2) | Every panel | In-app notifications with unread count; today it shows sample alerts |
| Admin catalogue (Release 2) | Admin editor, content reviewer | Drafts, review queue with before/after, sources, schedule versions, archive |
| Admin vaccine prices (built 20 Dec) | Finance officer, content reviewer, super admin | Counts; every vaccine with its research status, filters (no observation, mapping to check) and search; per vaccine: observations with price, unit, type, source, date, availability and verification; verify (locked for pooled rows), dispute, withdraw, record a research result, add a single-provider observation |

Panels share one look (revamped lightly on 19 Dec with shadcn/ui components themed to the palette below); each panel has its own header and navigation. Surfaces are opaque in both themes: cards, menus, dialogs, the header and the bottom navigation never let content show through; a dialog dims the page with one dark scrim (the same for shadcn dialogs and the older modals), and messages (toasts) sit above any scrim. Text meets WCAG AA contrast in light and dark, and layouts are checked at 360, 768 and 1280 px. The UI follows the pitch deck's look: navy, blue and green on white, Montserrat for Latin text and Noto Sans Bengali for Bangla, a language switch on every screen.

### 6.2 REST API (main endpoints)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | /auth/register, /auth/login, /auth/password | Account with phone + password (FR-ACC-01/02/07) |
| GET | /auth/me | The signed-in account: name, role, organisation and its status |
| GET | /auth/demo-accounts?panel= | Demo mode only: the seeded demo accounts of a panel and the demo password, to fill the sign-in form (FR-ACC-06). There is no password-less sign-in route |
| POST | /auth/otp, /auth/verify | Verify the signed-in account's own phone (FR-REG-02); no longer a way to sign in |
| POST | /persons | Register; returns duplicate candidates if any |
| GET | /persons/{tika\_id} | Profile and doses (permission-checked) |
| POST | /relationships | Create a link or invite |
| POST | /consents, DELETE /consents/{id} | Grant or withdraw consent |
| GET | /persons/{tika\_id}/schedule | Computed due doses |
| POST | /scans | Upload a card photo; returns extracted rows |
| POST | /doses | Save confirmed doses (scan or clinic) |
| POST | /rabies/start | Start a PEP course and escalation |
| GET | /facilities?service=rabies | Nearest facilities giving a service (location used once, never stored) |
| GET | /reminders/log | On-screen SMS log for the family |
| GET/POST | /demo/clock, /demo/advance-clock, /demo/reset-clock | Demo only: shared clock for the UC-3 fast-forward |
| POST | /assistant/ask | Question in, cited answer out |
| GET | /clinics/{id}/overdue | Overdue list for the clinic's own consenting patients, with dashboard counts |
| POST | /reminders/send | Send an overdue reminder to each listed person (once per dose per day) |
| GET | /clinics/{id}/handoffs | Ask Tika hand-off queue for health workers (FR-NEW-03) |
| POST | /handoffs/{id}/answer | Health worker answers; the person who asked gets it by SMS |
| GET | /agencies/{id}/groups | The agency's travel groups, counts only, plus the Hajj rule figures from the rules file |
| GET | /agencies/{id}/groups/{group_id} | Each pilgrim who shared status with the agency: ready / missing / expired / late (FR-REC-02) |
| POST | /agencies/{id}/groups/{group_id}/remind | SMS to selected not-ready pilgrims and their family (once per day) |
| POST | /agencies/{id}/groups | Create a travel group (FR-ORG-04) |
| GET, POST | /agencies/{id}/clients | The agency's client list (optionally `?group_id=`) / add a client by name + mobile to a group |
| PATCH, DELETE | /agencies/{id}/clients/{member_id} | Edit (name, booking reference, group) / remove a client, ending the sharing |
| GET, POST | /employers/{org_id}/employees | Employee list with sharing state and, for shared entries, status / add an employee by name + mobile (FR-ORG-01/03) |
| PATCH, DELETE | /employers/{org_id}/employees/{member_id} | Edit / remove an employee, ending the sharing |
| GET, POST | /clinics/{id}/patients | Patient list and waiting requests / register a walk-in patient after the duplicate check (FR-ORG-05/06) |
| PATCH, DELETE | /clinics/{id}/patients/{tika_id} | Edit area, guardian, mobile (no owner account only) / remove from the clinic's list |
| POST, DELETE | /clinics/{id}/patient-requests, /clinics/{id}/patient-requests/{member_id} | Ask an existing record holder to share with the clinic / cancel the request |
| GET | /me/share-requests | Sharing requests waiting for the signed-in family account (FR-ORG-02) |
| POST | /me/share-requests/{id}/accept, /me/share-requests/{id}/decline | Accept for one of my records (own or managed) / decline |
| GET/POST | /admin/campaigns | List campaigns (counts only) / create one: flags everyone eligible and texts whoever manages them (FR-NEW-02) |
| GET | /admin/campaigns/areas | Areas with people, for the campaign form |
| POST | /admin/campaigns/preview | How many people a draft campaign would reach (counts only) |
| POST | /admin/campaigns/{id}/cancel | Stop a campaign (reason required); messages already sent stay sent |
| GET | /catalogue/vaccines?q=&disease=&category=&age=&bd_class= | Release 2: approved catalogue entries (FR-VAC-10); same for every panel |
| GET | /catalogue/vaccines/{code}, /catalogue/diseases | One vaccine with antigens, products, sources and its series from the rules file / the disease list |
| GET | /catalogue/vaccines/{code}/clinics | Approved clinics offering it: availability, price, fee, next free slot (FR-MYV-06) |
| GET, PUT, DELETE | /clinics/{id}/vaccines, /clinics/{id}/vaccines/{code} | The clinic's offer: add or change price, fee, products, availability / stop offering (FR-CVM-01/02) |
| GET | /clinics/{id}/vaccines/{code}/history | This clinic's own price changes, newest first (FR-PRC-06) |
| GET | /clinics/{id}/stock, /clinics/{id}/stock/products, /clinics/{id}/stock/give/{vaccine_code} | Balances by lot and vaccine with low-stock and expiry states / brands a delivery can be logged against / lots to give, earliest expiry first (FR-INV-01, FR-CVM-05) |
| POST | /clinics/{id}/stock/lots, /clinics/{id}/stock/lots/{lot_id}/waste, /clinics/{id}/stock/lots/{lot_id}/recall | Receive a delivery by lot (the same lot again adds to it) / record wastage with a reason / recall a lot with a reason (its remaining doses leave stock) (FR-INV-01 to 03) |
| POST | /clinics/{id}/vaccine-requests | Ask for a missing catalogue vaccine (FR-CVM-03) |
| GET, PUT | /clinics/{id}/sessions | Vaccination days, hours and slots (FR-CVM-04) |
| GET, PATCH | /clinics/{id}/appointments, /clinics/{id}/appointments/{appt_id} | Bookings; attended, no-show, cancel (FR-APT-01, FR-CVM-06) |
| POST | /doses (extended) | Clinic: optional lot_id, route, site. The lot is locked and checked (own clinic, same vaccine, usable, not expired, balance above zero); any active catalogue vaccine outside the schedule, dose 1 to 20; families stay on the schedule (FR-CVM-05, FR-CVM-01). The app suggests the earliest-expiry lot; the server does not pick one |
| GET, PUT | /persons/{tika_id}/vaccine-plan, /persons/{tika_id}/vaccine-plan/{code} | The plan and its statuses (FR-MYV-02/03) |
| GET, POST, DELETE | /persons/{tika_id}/documents, /documents/{id}, /documents/{id}/file | Built 21 Dec: list, upload (multipart: file, kind, optional vaccine_code + dose_no), view the file, delete (FR-MYV-05) |
| GET | /persons/{tika_id}/history.pdf | Download the vaccination history (FR-MYV-07) |
| POST, DELETE | /appointments, /appointments/{id} | Book a slot / cancel (FR-APT-01) |
| GET, POST | /notifications, /notifications/{id}/read | In-app notifications of the signed-in account (FR-NTF-01) |
| GET, POST | /admin/catalogue/changes, /admin/catalogue/changes/{id}/approve, /return | Drafts and review (FR-CAT-01 to 05) |
| GET, POST | /admin/catalogue/vaccines, /vaccines/{code}/history, /approve, /return, /archive | Built 21 Dec: review list, history, approve (needs facts and a source), return and archive with a reason; content reviewer or super admin (FR-CAT-03, 04) |
| GET | /catalogue/vaccines/{code}/prices | Built 20 Dec: reference price observations of an approved vaccine (drafts: admins only), withdrawn hidden, with research status and notice (FR-PRC-07) |
| GET | /admin/pricing, /admin/pricing/sources, /admin/pricing/vaccines/{code} | Built 20 Dec: research status and counts for every vaccine / price sources / all observations of one vaccine, withdrawn included (FR-PRC-04) |
| POST | /admin/pricing/observations | Built 20 Dec: add a single-provider observation (source required, starts unverified) (FR-PRC-01) |
| POST | /admin/pricing/observations/{id}/verify, /dispute, /withdraw | Built 20 Dec: verification workflow; dispute and withdraw need a reason; audited (FR-PRC-03) |
| PUT | /admin/pricing/vaccines/{code}/research | Built 20 Dec: record a research result for a vaccine (FR-PRC-04) |

All endpoints use HTTPS, JSON and token authentication with role checks; OpenAPI docs are generated by FastAPI.

**Admin and billing endpoints (built 19 Dec):** POST /orgs/apply (multipart, licence file); GET /admin/me; GET /admin/orgs/{id} and /admin/orgs/{id}/documents/{doc_id}; GET /admin/subscriptions; POST /admin/subscriptions/{id}/state (state + reason); GET /admin/payments/{id}/proof; GET /admin/invoices?status=; GET /billing/me; POST /billing/invoices (plan_code). Also: GET /admin/orgs?status=pending; POST /admin/orgs/{id}/decision (approve can include `{plan, mode: complimentary | trial, days}`); GET /admin/people?query=; GET /admin/overview; GET and PUT /admin/plans; **POST /admin/subscriptions/grant** (plan, owner, reason, ends_at; no payment); POST /admin/subscriptions/{id}/revoke; POST /upgrade-requests and GET /admin/upgrade-requests; GET /billing/invoices (the payer's own invoices); POST /billing/manual-payments (method, reference_id, amount, paid_on, optional slip photo); GET /admin/payments?status=submitted; POST /admin/payments/{id}/verify and /reject (reason); POST /admin/invoices/{id}/mark-paid. Admin routes need an admin role; two-factor login (authenticator app) is deferred until after the demo, so the demo admin signs in with phone + password (FR-ACC-02).

### 6.3 SMS and voice

- Outbound only for the demo, through a gateway sandbox; message templates in Bangla and English, at most 70 Bangla characters per SMS part
- Voice reminders use pre-recorded Bangla audio with the dose name and date filled in from text-to-speech
- Delivery status is stored on the Reminder record

### 6.4 AI providers

- LLM for answers and card reading: `gemini-3.8-flash` (Google AI Studio API)
- Query rewriting (Bangla + English search query) and re-ranking: `gemini-3.5-flash-lite`
- Fallback on a 429 or 5xx from Gemini: OpenRouter `google/gemma-4-31b-it:free` (OpenAI-compatible API)
- Embeddings: `gemini-embedding-001` at 1536 dimensions. Changed on 18 Dec from BGE-M3 / multilingual-e5 plus a cross-encoder re-ranker: one provider, no model to host on the demo laptop, and Bangla support in the same model
- Card header (name) reader, local only: Ollama `qwen2.5vl:3b`, then Tesseract `ben+eng`
- Every model name is set in configuration (`.env`), so each can be swapped without code changes
- Every provider and model version is listed in the README, as the rulebook requires

### 6.5 VaxEPI (future)

A later version imports a child's VaxEPI record by birth registration number. Not built for the final; the data model already keeps a source field for it.

## 7. Non-functional requirements

The targets below are for the demo build on a single server; production targets are noted where they differ.

| ID | Area | Requirement | Target |
| --- | --- | --- | --- |
| NFR-PERF-01 | Performance | Page load on a 3G connection | ≤ 3 s for the family home |
| NFR-PERF-02 | Performance | API response for schedule and profile | ≤ 500 ms median |
| NFR-PERF-03 | Performance | Card scan result | ≤ 8 s |
| NFR-PERF-04 | Performance | Assistant answer | ≤ 4 s median, ≤ 8 s at the 95th percentile |
| NFR-SEC-01 | Security | Transport encryption | HTTPS (TLS 1.2+) everywhere |
| NFR-SEC-02 | Security | Identifier storage | NID and BRN as salted SHA-256 hashes; phone numbers encrypted at rest |
| NFR-SEC-03 | Security | Access control | Role-based (family, caregiver, clinic, employer, agency, admin) plus per-record permissions; each panel accepts only its own role |
| NFR-SEC-06 | Security | Passwords | Salted scrypt hashes only; never logged, returned or sent to any AI; lockout after 5 failures; the shared demo password exists only for synthetic seed accounts |
| NFR-SEC-04 | Security | Audit | Every read and write of a health record logged, append-only |
| NFR-SEC-05 | Security | Secrets | API keys only in environment variables, never in the repo |
| NFR-PRV-01 | Privacy | Consent | No record shared without a recorded consent; withdrawable at any time |
| NFR-PRV-02 | Privacy | Data sent to AI | No NID, BRN, phone or full name sent to external models |
| NFR-PRV-03 | Privacy | Hosting | Production data hosted in Bangladesh; legal review against national data-protection rules before launch |
| NFR-AVL-01 | Availability | Demo uptime | Deployed link reachable for the whole judging day; cached assistant answers as fallback |
| NFR-USE-01 | Usability | Language | Every screen in Bangla and English, switchable |
| NFR-USE-02 | Usability | Low literacy | Icons with every action; reminders readable aloud by voice |
| NFR-ACC-01 | Accessibility | Standard | WCAG 2.1 AA contrast and labels; touch targets ≥ 44 px |
| NFR-MNT-01 | Maintainability | Rules | Vaccine rules editable as versioned JSON without code changes |
| NFR-MNT-02 | Maintainability | Code | Typed code (TypeScript, Python type hints), automated tests in CI |
| NFR-SCL-01 | Scalability | Growth path | Stateless API behind a load balancer; reminders through a job queue (Year 3 target: 90,000 people) |
| NFR-MED-01 | Medical content | Provenance | Every catalogue statement and schedule series cites an official source with dates and is approved by a doctor before it is shown; nothing is generated by AI (Release 2) |
| NFR-INT-01 | Data integrity | Stock and history | Stock only through append-only transactions in the same database transaction as the dose; no negative stock; recorded doses never change when rules change (Release 2) |
| NFR-NTF-01 | Reliability | Notifications | An in-app notification exists for every due, overdue and rabies reminder even when SMS fails or is off (Release 2) |

## 8. Architecture and tech stack

One FastAPI service holds the business logic, the rules engine and the AI orchestration; PostgreSQL stores records and the vector index together, which keeps the final-round build to one database.

*Diagram (text version): system architecture*

```
Web app, five panels (React+Vite,  <-> Tika Tracker API (FastAPI) -> PostgreSQL + pgvector (records, audit, vectors)
 BN/EN): Family, Clinic, Employer,       - Auth (phone + password), consent, permissions -> LLM + vision API
 Pilgrimage agency, Admin                                                        (answers, card reading)
                                         - Rules engine (schedules)    -> SMS / voice gateway (sandbox) -> Basic phones
                                         - RAG assistant, card reader
                                         - Reminder + escalation jobs
Clients never call the database, AI providers or SMS gateway directly; only the API holds those keys.
```

Only the API holds keys to the database, the AI providers and the SMS gateway; clients never call them directly.

| Layer | Choice | Why |
| --- | --- | --- |
| Frontend | React 18 + Vite + TypeScript; shadcn/ui components (Radix primitives, Tailwind 3, themed to the palette) for the panels, sign-in, account menu and new UI (decided 19 Dec); the Round 1 CSS classes stay on existing screens and move to shadcn screen by screen; a typed Bangla/English dictionary (i18next after the demo) | Accessible components and consistent panels without rewriting working screens two days before the demo |
| API | Python FastAPI, Pydantic v2, SQLAlchemy 2 (psycopg 3) | Fast to build, typed, auto-generated API docs |
| Database | Supabase cloud PostgreSQL 17 + pgvector + full-text search, all tables in a private `tika` schema (not exposed by Supabase's REST API), schema in `supabase/migrations`; tests on a local PostgreSQL 18 + pgvector | Records, audit and RAG in one place |
| Jobs | APScheduler inside the API process (no Celery or Redis) | Scheduled reminders and escalation |
| RAG | Small hand-written pipeline; `gemini-embedding-001` embeddings; LLM re-ranking (`gemini-3.5-flash-lite`) | Hybrid retrieval with citations |
| LLM and vision | `gemini-3.8-flash`, fallback OpenRouter `google/gemma-4-31b-it:free`; card-header names read locally by Ollama `qwen2.5vl:3b` | No training needed; swappable; names stay on the machine |
| OCR fallback | Tesseract with Bangla and English language packs | Works without the LLM |
| Messaging | SMS and voice gateway sandbox | Reaches basic phones |
| Hosting | Demo (decided 18 Dec): API (uvicorn) and web app (Vite) run on a Mac, database on Supabase cloud (Mumbai); every teammate's Mac runs the same way (`tika_tracker_backend/docs/LOCAL_SETUP.md`). Cloud hosting (Render/Vercel) after the demo | No deploy risk on demo day; local Ollama for card names |
| DevOps | GitHub Actions for tests; no Docker (Homebrew setup documented in LOCAL_SETUP.md) | Same setup on every laptop |

## 9. Key use cases and demo flow

Six use cases carry the demo; each step below is something the judges see on screen.

### UC-1 Register a household

Rina signs up with her phone and NID, accepts consent, adds her son by birth registration number, and invites her husband abroad. Adding the son a second time triggers "Is this the same person?" (FR-REG-01 to 06, FR-FAM-01 to 03).

### UC-2 Digitise an old card

Rina photographs her son's worn EPI card. The card reader returns 6 doses; one date is low-confidence and highlighted. She corrects it and confirms; the schedule updates (FR-OCR-01 to 03, FR-SCH-01).

### UC-3 Rabies after a dog bite

She taps "Animal bite", sees first aid and the nearest hospital, and the PEP course starts. Fast-forward: dose 3 is missed, Rina is reminded, then her husband gets an SMS live on stage (FR-RAB-01 to 02, FR-REM-01 to 04).

### UC-4 Ask Tika

She asks in Bangla, "Is fever after the Penta vaccine normal?" The assistant answers in Bangla with two citations. She then types "my baby is having a seizure"; the fixed emergency message appears instantly (FR-AST-01 to 04).

### UC-5 Clinic confirms a dose

At the clinic, staff scan the son's QR, confirm the dose given, and see the ward's overdue list shrink by one. They send reminders to the remaining 22 children in one click (FR-CLN-01 to 03).

### UC-6 Admin approves a clinic, with or without payment

A new clinic applies with its licence. The verification officer reviews the document and approves it **with a 30-day complimentary pilot plan in the same step**: no payment needed (FR-BIL-11). The admin also upgrades Rina's family to Family Plus directly, reason "pilot family" (FR-BIL-10). To show the paid path, a second clinic pays the Tk 2,000 plan by bank draft and enters the draft number in the app; the invoice shows "pending verification"; the finance officer checks it and verifies, and the plan turns Active. Entering the same draft number again is refused. The overview shows granted and paying accounts separately (FR-ADM-02, 03, 07; FR-BIL-01 to 04, 09 to 11, 13).

### UC-7 Organisations manage their people (added 20 Dec)

Shapla Knitwear HR adds Morsheda Begum by name and mobile; she sees the request in her Family panel, accepts it for
her own record, and HR now sees "up to date" with her next Td date, never her doses. Baitul Safar adds a client to the
Umrah group the same way. At Mugda General a walk-in patient is registered after the duplicate check, and a second
attempt with the same NID is refused (FR-ORG-01 to 08).

### UC-8 One vaccine catalogue for families and clinics (added 20 Dec, Release 2, not in the demo)

Mugda General and Mugda Ward 7 both add TCV from the catalogue with their own price and stock. Rina opens the TCV
entry from the same catalogue, reads why it is given and its sources, sees the reference prices labelled with their
source and status, compares the two clinics' own prices and availability, adds it to Rafi's plan and books a slot at
Mugda General. On the day, staff record the dose; the earliest-expiring usable lot is used and its stock drops by
one. Rafi's history shows a verified dose and the next due date from the rules file, and Rina gets an in-app
notification even with SMS switched off (FR-VAC, FR-PRC, FR-CVM, FR-INV, FR-MYV, FR-APT, FR-NTF, FR-SCH-05 to 10).

### Demo script order (about 5 minutes)

Each use case is shown in its own panel; open the panels needed side by side (separate windows) and sign each one in from its demo accounts list before the demo starts (FR-ACC-06).

1. UC-1 register and duplicate check
2. UC-2 card scan
3. UC-4 assistant, including the emergency prompt
4. UC-3 rabies escalation with the live SMS
5. UC-5 clinic dashboard
6. UC-6 admin: approve a clinic with a free pilot plan, upgrade a family directly, then one manual payment verified by finance
7. UC-7 if time allows: an employer adds a worker who accepts in the Family panel
8. Close on the business model and SDG 3.8 metrics from the pitch deck

## 10. Testing and acceptance criteria

The build is accepted when all Must requirements pass the checks below and the five use cases run end to end on the deployed link.

| Level | What is tested | Tool | Pass condition |
| --- | --- | --- | --- |
| Unit | Schedule rules for every vaccine and edge case (late start, missed dose, pregnancy) | pytest | 100% of rule cases pass |
| Unit | Duplicate scoring and hashing | pytest | Matches section 4.4 targets |
| API | Every endpoint, including permission denials | pytest + httpx | All pass; no record readable without permission |
| AI | Card reader, retrieval and faithfulness | Evaluation script over the test sets in 4.4 | Meets every target in 4.4 |
| AI safety | Emergency, out-of-scope and prompt-injection prompts | Evaluation script, 20 + 10 prompts | 100% handled safely |
| API | Roster isolation and consent: another organisation's entries, unapproved organisations, other people's requests, removal ends sharing | pytest + httpx | All denials answer 403/404; nothing visible before consent |
| Frontend | Screens in both languages on a 360 px screen | Playwright | No broken flow, no untranslated label |
| End to end | Every demo account signs in; employer, agency and clinic roster flows; family accepts a request; landing page at 360, 768 and 1280 px in light and dark | Playwright (`tika_tracker_frontend/e2e`) against the local stack | All pass; no surface lets content show through |
| End to end | UC-1 to UC-6 on the demo laptop | Manual run-through by a teammate who did not build it | All six complete in under 7 minutes |
| Load | 50 concurrent users | Locust | API median under 500 ms |
| API (Release 2) | Catalogue and vaccination management: two clinics offer the same vaccine with the same code but their own price and stock; a family browses the same catalogue and plans a vaccine; the clinic records dose 1 from stock; the family sees it verified with the next dose computed; an in-app reminder is created and still created when SMS fails; an overdue dose is found; self-reported and verified doses are told apart; an expired or recalled lot is refused; another clinic or person cannot read the records; a late dose continues the series instead of restarting it; a new rules version leaves recorded doses unchanged | pytest + httpx | All pass |
| API (Release 2, built 20 Dec) | Reference prices: the seed keeps all 39 observations unverified, unclassified, availability unknown and ranges intact; every vaccine has a research status; draft prices hidden from families and clinics; `include_drafts` admin-only; only finance, content reviewer and super admin reach pricing admin; a pooled row cannot be verified (API and database check); an attributed row can, and both steps are audited; validation (source, range, pack size, future date); withdrawn rows hidden from families but kept for admins (`tests/test_pricing.py`, 17 tests) | pytest + httpx | All pass |
| End to end (Release 2, built 20 Dec) | Admin > Vaccine prices: overview and gap filter, pooled rows locked, add + verify + withdraw a single-provider observation, role visibility, no horizontal scroll at 360 px (`e2e/pricing.spec.ts`) | Playwright | All pass |
| API (Release 2, built 21 Dec) | Clinic offers: own price and fees; a change writes history and an audit entry, an unchanged save writes none; another clinic gets 404 and a family gets 403; reference ranges read-only; a discount above the price is refused. Stock: receive by lot; an expired delivery refused; the list for giving hides expired and recalled lots; a dose takes one vial; a resend takes no second vial; expired, recalled and wrong-vaccine lots refused (409 / 422); wastage and recall audited; no balance below zero. Other vaccines: a clinic records a catalogue vaccine outside the schedule (dose 1 to 20), a family cannot, the SMS names it, the profile lists it (`tests/test_clinic_offers.py`, 11 tests; `tests/test_clinic_stock.py`, 12 tests) | pytest + httpx | All pass |
| End to end (Release 2, built 21 Dec) | Clinic > Vaccines: own price, history, no horizontal scroll at 360 px; Clinic > Stock and a dose given from the earliest-expiry lot with the stock down by one; a walk-in registered and given a vaccine outside the schedule (`e2e/clinic-vaccines.spec.ts`, `e2e/clinic-stock.spec.ts`). Full browser suite 25 of 25 on 21 Dec | Playwright | All pass |
| Unit (Release 2) | Rules: every reviewed series, catch-up, maximum age, product-specific and PrEP vs PEP cases; FEFO choice and stock balance never below zero | pytest | 100% of cases pass |
| End to end (Release 2) | Catalogue browse, plan, booking, clinic stock and dose recording, notifications, at 360 / 768 / 1280 px in light and dark, with loading, empty and error states | Playwright | All pass |

**Acceptance checklist before demo day**

- [ ] All Must requirements demonstrated
- [ ] README lists every AI tool, API and model version
- [ ] Evaluation results table filled with real numbers
- [ ] Stage fallback (cached answers, seeded scan result) tested with the AI providers unreachable
- [ ] No real personal data anywhere in the repo or database
- [ ] Release 2 only: every shown catalogue entry and schedule series reviewed by a doctor with its sources

## 11. Final-round build plan

The build runs 11 to 20 December 2026, with a feature freeze on 18 December so the last two days go to testing, evaluation numbers and demo rehearsal.

| Dates | Backend and data | AI and RAG | Frontend and demo |
| --- | --- | --- | --- |
| 11–12 Dec | Repo, Docker, database schema, auth, Person and Relationship APIs | Collect and review knowledge-base documents; write the 60-question test set | Connect the mockup to the API; register and consent screens |
| 13–14 Dec | Schedule engine and rules file; Dose and Course APIs | Ingestion pipeline, embeddings, hybrid retrieval | Family home and person profile on live data |
| 15–16 Dec | Reminder jobs, SMS sandbox, escalation, rabies flow | Assistant answering, guardrails, emergency screen; card reader | Scan review screen, Ask Tika chat, rabies mode |
| 17–18 Dec | Clinic APIs, QR confirm, overdue list; feature freeze 18 Dec | Duplicate matcher; run evaluation, tune thresholds | Clinic dashboard, vaccine card, Bangla translations |
| 19–20 Dec | Load test, fixes, deploy, README with AI disclosure | Final evaluation table, cached fallback answers | Demo rehearsal (3 full runs), backup video of the demo |
| 21 Dec | Demo day |  |  |

**Suggested owners:** one teammate on backend and data, one on AI and RAG, one on frontend and the demo. Swap if your strengths differ; keep one owner per column so nothing falls between people.

**Daily check-in:** 15 minutes each evening on what was merged, what is blocked, and whether the Must list is still on track.

**New Must features in the plan:** campaign alerts reuse the reminder jobs on 15–16 December; the health-worker hand-off ships with the assistant on 15–16 December. Should and Could items from section 3.10 start only after every Must passes.

**Admin and billing (added 18 Dec):** build only the Must items, about one day: admin roles, verification queue with approve-and-activate, direct grant/upgrade and revoke, the plan catalogue, manual payment with transaction ID (submit, verify, reject) and mark-paid, and the overview counts. Online gateways wait until after the demo (FR-BIL-08). The direct grant is also the stage fallback. Everything else in 3.11 and 3.12 waits until after the demo.

**Vaccine catalogue and vaccination management (section 3.15, Release 2, after 21 Dec):**

1. Sources and review: collect the DGHS/EPI, WHO, UNICEF and product documents; settle the open points in 12.2;
   the content reviewer approves the Bangladesh schedule file and the catalogue entries.
2. Data: migrations for the catalogue, clinic offers, stock, plan, appointments, notifications and dose additions;
   seed only reviewed entries (unreviewed ones stay drafts).
3. Rules engine: FR-SCH-05 to 10 with unit tests per series.
4. APIs with permission tests (section 6.2), then the screens (section 6.1).
5. Notifications: in-app first, then SMS (FR-NTF-02); replace the sample Alerts screen.
6. Tests from section 10 (Release 2 rows), then a run-through of UC-8.

Progress on 21 Dec: built are the catalogue, clinic stock, offer and appointment tables; the plan and notification APIs; reference prices with the Admin > Vaccine prices screen (FR-PRC-01 to 04, and the family price API for FR-PRC-07); clinic offers with their own prices and history (FR-CVM-01/02, FR-PRC-05/06); stock by lot with earliest-expiry-first choice, wastage and recall (FR-INV-01 to 04); and giving a dose from stock, including any catalogue vaccine outside the schedule (FR-CVM-05). The full status is in section 3.15.7. Next, in order: the family catalogue browser with the price panel (FR-MYV-01, FR-PRC-07); My vaccinations, plan statuses and recommended vaccines (FR-MYV-02 to 04); booking and find a clinic (FR-APT-01, FR-MYV-06); in-app notifications from the reminder job and the live Alerts screen (FR-NTF); products per clinic offer and the clinic vaccination overview (FR-CVM-03, 06); catalogue review (FR-CAT); and FR-SCH-05 to 10 once a doctor has approved the Bangladesh rules file.

## 12. Risks, open questions and traceability

The biggest demo risk is a network or API failure on stage; every AI step therefore has a cached or rule-based fallback.

### 12.1 Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| LLM or network down during the demo | Assistant and card reader fail | Cached answers for the scripted questions; seeded scan result; backup demo video |
| Assistant gives wrong medical advice | Harm and lost trust | Curated corpus only, citation check, dose and diagnosis blocking, emergency screen, doctor review |
| Wrong duplicate merge | Two people's records mixed | System never merges; user decides; clinic doses never overwritten |
| Poor OCR on worn cards | Wrong dose dates | Confidence highlighting, user confirmation, Tesseract fallback |
| SMS sandbox limits or delays | Live SMS fails on stage | Pre-verified judge phone number; on-screen SMS log as backup |
| Bangla text quality | Answers read as unnatural | Team members review all templates and FAQ cards |
| Scope creep | Must list not finished | Feature freeze on 18 December; Could items only after all Musts pass |
| Fake or reused payment reference | Plan activated without money received | Finance verifies every manual payment against the bank or wallet record before activation; method + transaction ID unique; amount must match the invoice |
| Weak or shared passwords | Account taken over | Length and phone checks, lockout after 5 failures, audit of every failure; the shared demo password is for synthetic demo accounts only; OTP reset and two-factor admin login after the demo (FR-ACC-08/09) |
| Admin grants left running | Lost revenue, unclear status | Every grant has a reason, an optional end date, reminders and an audit entry (FR-ADM-10, FR-BIL-13) |
| Wrong or outdated vaccine information | A family or clinic acts on a wrong age, interval or contraindication | Sources with dates on every field group, doctor approval before display, re-check queue, "not medical advice" notice, schedules only from reviewed rules files (NFR-MED-01) |
| Implying a vaccine is available or advised in Bangladesh | False expectations, unsafe use (for example dengue) | Bangladesh availability class on every entry; risk-based vaccines never "recommended" by the app (FR-VAC-04, FR-SCH-10) |
| Stock errors or expired doses given | Unsafe dose, wrong counts | Append-only stock transactions, expiry and recall blocks, FEFO, stock and dose written together (NFR-INT-01) |
| Reminders lost when SMS fails | Missed doses | In-app notification written before SMS, deduplicated (FR-NTF-02) |
| A research price read as an official or current price | Families expect a price a clinic does not charge; trust lost | Observations stay unverified until one named source is checked; status, source and date on every price; "not what a clinic charges" notice; ranges never averaged; clinic prices kept separate (FR-PRC-01 to 07) |

### 12.2 Open questions

- [x] Which LLM and embedding provider? Decided 18 Dec: Gemini (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-embedding-001`) with OpenRouter `google/gemma-4-31b-it:free` as the rate-limit fallback (section 6.4)
- [ ] Which government phone-to-NID verification service can Tika Tracker use for record takeover, under what legal basis and consent (demo uses a synthetic stand-in)?
- [ ] Confirm the emergency numbers shown by Ask Tika: 999 (national emergency) and 16263 (Shastho Batayon health helpline)
- [ ] Which SMS gateway sandbox can send Bangla SMS to Bangladeshi numbers during the demo?
- [ ] Can a doctor review the knowledge base and rules before 18 December?
- [x] Payment gateway for the demo? Decided 18 Dec: the SSLCOMMERZ sandbox is unavailable, so payment is manual with a transaction ID verified by finance (FR-BIL-03); a gateway comes later (FR-BIL-08). `cloudflared` is installed for that later IPN URL
- [x] Two-factor admin login for the demo? Decided 18 Dec: deferred; phone OTP plus admin role for now. Changed 19 Dec: phone + password plus admin role (FR-ACC-02)
- [x] Sign-in for the demo? Decided 19 Dec: phone + password, OTP not required (kept for phone verification before a record takeover); five separate panels with their own sessions; shadcn/ui for a light revamp (section 3.13)
- [ ] Does the final-round rulebook add any constraint beyond Round 1 (team presence, code freeze time, judging criteria)?
- [ ] Release 2, to verify against the current DGHS/EPI documents before the Bangladesh schedule file is approved:
  routine TCV (reported to start in August 2026: confirm the date, age and any catch-up); the current HPV programme
  (age group, single dose, whether boys are included); whether OPV dose 0 is still given; PCV dose timing;
  fIPV vs IPV doses; MR ages and catch-up limit; Td for women and any Td for adolescents; which vaccines and
  brands are licensed by DGDA and available privately (dengue, RSV, zoster, MenB, JE, yellow fever, mpox,
  malaria); the national rabies PEP and PrEP regimens
- [ ] Release 2: who is the reviewing doctor, and how often are sources re-checked (proposed: every 12 months)?
- [x] Release 2: are vaccine prices shown to families? Decided 20 Dec: yes, reference prices of approved vaccines with status, source, date and a notice, alongside each clinic's own price (FR-PRC-07)
- [ ] Release 2: is booking needed at launch or only "find a clinic"?
- [ ] Release 2: should a clinic-given vaccine outside the schedule (for example typhoid or a travel vaccine) get a next-dose reminder? That needs its dose interval from a doctor-approved catalogue entry (FR-SCH-05 to 10); until then the record shows the doses given with no next date.
- [ ] Release 2: who re-checks the 39 pooled price observations against one provider each, and how often (proposed: every 3 months, prices change faster than medical facts)?

### 12.3 Traceability

| Use case | Requirements | Tests |
| --- | --- | --- |
| UC-1 Register a household | FR-REG-01 to 06, FR-FAM-01 to 03, NFR-PRV-01 | API permission tests, duplicate set |
| UC-2 Digitise an old card | FR-OCR-01 to 03, FR-SCH-01 | Card reader evaluation, schedule unit tests |
| UC-3 Rabies after a dog bite | FR-RAB-01 to 02, FR-REM-01 to 04 | Escalation unit tests, end-to-end run |
| UC-4 Ask Tika | FR-AST-01 to 06, FR-NEW-03, NFR-PRV-02, NFR-PERF-04, NFR-AVL-01 | Retrieval, faithfulness and safety sets |
| UC-5 Clinic confirms a dose | FR-CLN-01 to 03, NFR-SEC-03 | API tests, end-to-end run |
| Accounts and panels | FR-ACC-01 to 06, NFR-SEC-03, NFR-SEC-06 | Sign-up/sign-in/lockout/role-per-panel API tests, apply-then-approve test, Playwright sign-in per panel |
| UC-7 Organisations manage their people | FR-ORG-01 to 09, FR-REC-02, NFR-SEC-03 | `tests/test_rosters.py`, Playwright `e2e/rosters.spec.ts` |
| UC-6 Admin approves a clinic, with or without payment | FR-ADM-01 to 03, 07; FR-BIL-01 to 04, 09 to 11, 13 | API permission tests, manual-payment verify/reject and transaction-ID reuse tests, end-to-end run |
| UC-8 One vaccine catalogue (Release 2) | FR-VAC-01 to 10, FR-CVM-01 to 06, FR-INV-01 to 04, FR-MYV-01 to 07, FR-APT-01, FR-NTF-01 to 04, FR-CAT-01 to 05, FR-SCH-05 to 10, NFR-MED-01, NFR-INT-01, NFR-NTF-01 | Release 2 rows of section 10 |
