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
| Clinic staff | Registers walk-in patients, scans QR, confirms doses, sees overdue lists, manages the clinic's patient list | Desktop or tablet | Primary |
| Employer HR | Keeps the employee list (add, edit, remove) and sees the vaccine status of employees who agreed to share it | Desktop | Secondary |
| Hajj/Umrah agency staff | Keeps travel groups and their clients (add, edit, remove) and checks travel readiness for clients who agreed to share it | Desktop | Secondary |
| Admin | Verifies organisations, grants or sells plans, reviews rules and the knowledge base (sections 3.11, 3.12) | Desktop | Internal |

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

### 2.4 Assumptions and dependencies

- A doctor reviews the schedule rules and knowledge base before any real use
- An SMS/voice sandbox (for example Twilio trial or a Bangladeshi gateway's test account) is available for the demo
- An LLM and vision API are reachable during the demo; a cached fallback is prepared if the network fails

## 3. Functional requirements

The demo needs every Must requirement below; 68 requirements across 12 features, 43 of them Must.

### 3.1 Registration and identity

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-REG-01 | The system shall register a person with name (Bangla and English), date of birth, sex, and one identifier: NID (adults), birth registration number (children) or a health-worker QR card | Must |
| FR-REG-02 | The system shall verify the phone number with a one-time password (simulated in the demo). Changed 19 Dec: sign-up and sign-in use a password (FR-ACC-01/02), so OTP is no longer needed to open an account; it is still required before an account can take over an existing record (section 4.2) | Should |
| FR-REG-03 | The system shall store NID and BRN only as salted hashes | Must |
| FR-REG-04 | Before creating a person, the system shall run the duplicate check (section 4.2) and ask "Is this the same person?" when a match scores above the threshold | Must |
| FR-REG-05 | The system shall record consent (what is shared, with whom, timestamp) and let the person withdraw it | Must |
| FR-REG-06 | The system shall issue a Tika ID and a QR code that encodes only that ID | Must |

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
| FR-SCH-02 | Rules shall cover the EPI child schedule, Td for women 15 to 49, HPV for girls, rabies PEP and travel vaccines | Must |
| FR-SCH-03 | An admin shall edit rules without code changes; each change is versioned and logged | Should |
| FR-SCH-04 | Each dose shall carry a status: given, due, due soon, overdue or missed | Must |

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
| KB\_Chunk | id, document\_id, text, embedding (vector 1024), tsvector, active | Retired chunks set active = false |
| Assistant\_Log | id, question, language, chunk\_ids, answer, model, latency\_ms, flagged | No personal identifiers stored |
| Audit\_Log | actor, action, target, timestamp, ip | Append-only |

**Entities added for section 3.10:** Campaign (vaccine\_code, age\_min, age\_max, area, start, end), Campaign\_Flag (campaign\_id, tika\_id, notified\_at), Handoff (question\_id, clinic\_id, status, answered\_by), Reaction\_Report (dose\_id, symptom, onset, severity, reviewed\_by).

**Entities added for sections 3.11 and 3.12:** Organization (id, type: clinic, employer, agency; name, address, contact, status), Org_Document (org_id, kind, file, uploaded_at), Verification_Decision (org_id, officer_id, decision, reason, at), Admin_User (id, role, two\_factor\_enabled: false in the demo), Account additions on 19 Dec (password\_hash, password\_changed\_at, failed\_logins, locked\_until, phone\_verified\_at, org\_id linking organisation staff, is\_demo; role adds `employer`), Plan (code, price, unit, version, active), Subscription (owner: person or organisation, plan_version, state, period_start, period_end, **source: payment, invoice, admin_grant, trial**, granted_by, grant_reason, grant_ends_at), Upgrade_Request (owner, plan_code, status, decided_by), Invoice (subscription_id, quantity, amount, status, pdf), Payment (invoice_id, method: bank_draft, bank_transfer, cheque, mobile_wallet; reference_id unique per method, amount, paid_on, proof_file, status: submitted, verified, rejected; submitted_by, verified_by, reason, verified_at). All in the private `tika` schema.

**Entities added for section 3.14 (20 Dec):** Org_Member (id, org_id, kind: employee, client, patient; display_name, ref_no (staff number or booking reference), department, group_id (travel group, clients only), phone_hash, phone_enc, person_id once accepted, status: invited, linked, declined, removed; created_by, linked_at, removed_at). Employees and clients stay on the list after they are linked; for patients the row is only the sharing request, because the clinic's patients are the people registered with it who consented (Person.clinic_id + `clinic_share`). Consent gains the scope `employer_status`. A linked person is on an organisation's list once (unique index). Existing travel-group members were backfilled as linked clients by the migration.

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

All endpoints use HTTPS, JSON and token authentication with role checks; OpenAPI docs are generated by FastAPI.

**Admin and billing endpoints (built 19 Dec):** POST /orgs/apply (multipart, licence file); GET /admin/me; GET /admin/orgs/{id} and /admin/orgs/{id}/documents/{doc_id}; GET /admin/subscriptions; POST /admin/subscriptions/{id}/state (state + reason); GET /admin/payments/{id}/proof; GET /admin/invoices?status=; GET /billing/me; POST /billing/invoices (plan_code). Also: GET /admin/orgs?status=pending; POST /admin/orgs/{id}/decision (approve can include `{plan, mode: complimentary | trial, days}`); GET /admin/people?query=; GET /admin/overview; GET and PUT /admin/plans; **POST /admin/subscriptions/grant** (plan, owner, reason, ends_at; no payment); POST /admin/subscriptions/{id}/revoke; POST /upgrade-requests and GET /admin/upgrade-requests; GET /billing/invoices (the payer's own invoices); POST /billing/manual-payments (method, reference_id, amount, paid_on, optional slip photo); GET /admin/payments?status=submitted; POST /admin/payments/{id}/verify and /reject (reason); POST /admin/invoices/{id}/mark-paid. Admin routes need an admin role; two-factor login (authenticator app) is deferred until after the demo, so the demo admin signs in with phone OTP.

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

**Acceptance checklist before demo day**

- [ ] All Must requirements demonstrated
- [ ] README lists every AI tool, API and model version
- [ ] Evaluation results table filled with real numbers
- [ ] Stage fallback (cached answers, seeded scan result) tested with the AI providers unreachable
- [ ] No real personal data anywhere in the repo or database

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
