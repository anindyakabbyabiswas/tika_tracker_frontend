# Tika Tracker — project context for Claude Code

Team HackerBot's entry in **Aethermind 2026** (BRAC University, Medical & Healthcare category).
We passed Round 1 and are building for the **final round. Live demo: 21 December 2026.**

## Read first
1. `docs/SRS.md`: full Software Requirements Specification. Requirement IDs (FR-*, NFR-*) are the source of truth.
2. `docs/competitor-comparison.md`: why each feature exists and what sets us apart.

## The product in one paragraph
Tika Tracker gives every person in Bangladesh one lifelong vaccine record (Tika ID). It links family
members with consent, so a parent or caregiver can manage records and receive alerts. It reminds people
in Bangla by SMS and voice, so basic phones work too. Clinics confirm each dose by scanning a QR code.
A Bangla/English assistant answers vaccine questions using RAG over reviewed sources and cites them.
It complements the government's VaxEPI, which covers children. Our edge is adults (Td, rabies PEP, travel),
consent-based family links with escalation, Bangla, and basic phones.

## Hard rules (do not break)
- Vaccine schedules come from a **versioned rules file** (JSON/YAML), never from an LLM.
- The assistant answers **only from retrieved, reviewed sources**, with citations. Emergency signs return a
  fixed "go to hospital now" message before any AI runs. Never output medicine doses or diagnoses.
- Never send NID, BRN, phone numbers or full names to external AI APIs.
- NID/BRN are stored only as salted hashes; phone encrypted at rest; every record read/write audited.
- Passwords only as salted scrypt hashes; never logged, returned or sent anywhere. One-tap demo sign-in exists only
  with `DEMO_MODE=true` and only for seed accounts marked demo. Taking over a record needs an OTP-verified phone,
  never a password alone.
- **Never auto-merge people.** The duplicate check only asks "Is this the same person?"
- Clinic-confirmed doses are never overwritten by scanned or self-reported doses.
- Use **synthetic demo data only**. No real patient data anywhere in the repo.
- Competition: use pre-trained models and APIs only, never train from scratch. **List every AI tool, API and model
  version in README.md.** Public GitHub repo, deployed demo link, MIT licence.
- Secrets live only in `.env` (gitignored). Never commit keys.
- **Payment never limits safety:** reminders, rabies tracking and the emergency message stay free for every account,
  whatever its plan state (active, trial, granted, past due, suspended).
- Organisations (clinics, employers, agencies) see nothing until an admin approves them AND the person consents.
  Adding someone to a roster (employee, client, patient request) only sends a sharing request to that mobile number;
  nothing is shared until the family account accepts it. Employers see status + next due vaccine only, never doses.
- **One vaccine catalogue** (SRS 3.15, Release 2): a vaccine is one row keyed by its code (the existing `vaccine_code`),
  read by every panel. Clinics link to it (offer, price, stock); they never create catalogue vaccines. Catalogue facts
  only from cited official sources (DGHS/EPI first, then WHO, UNICEF, CDC, product information) with dates, shown only
  after the content reviewer (a doctor) approves them; never written by an LLM or from memory. Schedules stay in the
  versioned rules files (one per country), never in catalogue tables. The app never prescribes: "recommended" comes only
  from the national schedule; risk-based vaccines (dengue etc.) say "ask a health professional".
- Stock changes only through append-only transactions; expired or recalled lots are never administered; FEFO.
- **Two kinds of vaccine price, never mixed** (SRS 3.15.6): reference prices are research observations
  (`tika.price_observation`, append-only, each with source, date and verification status; ranges never averaged; a pooled
  or unclassified observation can never be verified, also enforced by a DB check; a published price never means
  "available"); clinic prices live on `clinic_vaccine` and are set only by that clinic. Clinics never write reference
  prices. Never invent a price: a vaccine without one gets a research status instead.
- An in-app notification is written before any SMS is tried; an SMS failure never stops it.
- Plans can start two ways in the demo: a **manual payment verified by finance** (bank draft, bank transfer/deposit,
  cheque or mobile-wallet send-money, identified by its transaction ID), or a **direct admin grant/upgrade with no
  payment**. An online gateway (SSLCOMMERZ, bKash) comes later.
  A grant always stores plan, reason, granted_by and an optional end date, writes an audit entry, and can be revoked.
- Manual payment: the payer submits method + transaction/reference ID + amount + date; the plan activates only when a
  finance officer verifies it against the bank statement or wallet record. The same method + transaction ID is
  accepted once only (unique); the amount must equal the invoice; every submit/verify/reject is audited. Store only
  the reference ID, never account numbers, card details or wallet PINs.

## Stack (SRS section 8, with the team's 18 Dec decisions)
- Frontend: React 18 + Vite + TypeScript. **Not Next.js.** Since 19 Dec: **shadcn/ui** (Radix + Tailwind 3, themed to
  the palette below, components in `src/components/ui/`) for the five panels, sign-in, account menu and any new UI;
  existing screens keep the custom CSS classes in `src/styles.css` (`card`, `btn primary`, `status-tag`, ...) and move
  to shadcn screen by screen. A light revamp, not a redesign: keep each screen's content and flow.
  Translations: keep the existing dictionary in `src/i18n.ts` for the demo (i18next migration after the demo).
- Backend: Python FastAPI + Pydantic + SQLAlchemy 2. Tests with pytest + httpx.
- DB: **Supabase cloud** (PostgreSQL + pgvector + full-text search: records, audit and RAG in one DB).
  Schema lives in `supabase/migrations/*.sql` (source of truth), pushed with `supabase db push`.
  All tables in the private `tika` schema, never `public`, so Supabase's auto REST API cannot reach them.
  Connect through the session pooler URL. Tests run on a local Postgres + pgvector database. No Docker.
- Jobs: APScheduler inside the API process for reminders and escalation (no Celery/Redis).
- LLM + vision (configurable via env): `gemini-3.8-flash` for answers and card reading, `gemini-3.5-flash-lite`
  for query rewriting and re-ranking; on 429/5xx fall back to OpenRouter `google/gemma-4-31b-it:free`.
- RAG: `gemini-embedding-001` embeddings (1536 dims), hybrid retrieval (vector + keyword, RRF), LLM re-rank, top 5.
  This replaces BGE-M3 and the cross-encoder in the SRS; note the change in the SRS and README.
- Card reading privacy: the user crops the dose table and only that crop goes to Gemini/OpenRouter. The card header
  (child's name) is read locally by Ollama `qwen2.5vl:3b`, falling back to Tesseract (ben + eng), then manual entry.
- SMS/voice: gateway sandbox (e.g. Twilio trial); every message also goes to the on-screen SMS log.
- Payments (decided 18 Dec): **manual payment with transaction ID** for the demo, because the SSLCOMMERZ sandbox is
  unavailable. No gateway, no IPN, no public tunnel needed. `cloudflared` is installed on the demo Mac for when an
  online gateway (SSLCOMMERZ, then bKash) is added after the demo.
- Sign-in (decided 19 Dec, SRS 3.13): **phone + password** for every account, OTP not required (it remains only to
  verify a phone before a record takeover). Five panels with their own sign-in page and session: Family, Clinic,
  Employer, Pilgrimage agency, Admin; a panel accepts only its own role. Demo accounts list with one-tap sign-in in
  demo mode. Admin two-factor login, password reset by OTP and staff invites come after the demo.
- Hosting (decided 18 Dec): **local on a Mac** for the demo. API (uvicorn) and frontend (Vite) run on the laptop;
  the database is Supabase cloud (project `tika-tracker`, region ap-south-1 Mumbai); Ollama runs locally for the
  card-header name reader. Any teammate Mac must run the same way with the same `.env` keys:
  follow `tika_tracker_backend/docs/LOCAL_SETUP.md`. Cloud hosting (Render/Vercel) is optional, after the demo.
  CI: GitHub Actions (tests only).
- Local test database: Homebrew `postgresql@18` + `pgvector` on port 5433 (pgvector's Homebrew build does not
  support Postgres 17). Tests never touch Supabase cloud.
- Latency note: each API request makes ~10 sequential queries at ~43 ms to Mumbai, so profile reads take ~0.5–0.6 s
  from Dhaka. Keep queries per request low (batch loads, no N+1).

## Skills to use
Load the matching skills before writing code for each area:
- Backend: `fastapi`, `fullstack-dev-skills:fastapi-expert`, `sqlalchemy`, `pydantic`, `postgresql`, `pytest`, `fastapi-testing`.
- Security: `fullstack-dev-skills:secure-code-guardian`, `audit-logging`, `secrets-management`, `api-security`.
- Frontend: `react`, `vercel-composition-patterns`, `vercel-react-best-practices`, `web-design-guidelines`, `tailwindcss` (helpers only).
- Card scan: `ocr`, `image-processing`.
- Admin and billing: reuse the security skills above for role checks, audit and secrets; test the manual-payment
  verify/reject flow and transaction-ID reuse with pytest.
- RAG: `rag-architecture`, `fullstack-dev-skills:rag-architect`, `hybrid-search`, `pgvector-advanced`, `chunking-strategies`,
  `multilingual-embeddings`, `reranking`, `rag-guardrails`, `rag-evaluation`, `rag-caching`.
- Reminders: `job-queues`, `cron-scheduling`. Deploy: `deploy-to-vercel`, `github-actions`.
- Process: `superpowers:test-driven-development`; before each commit `superpowers:verification-before-completion`
  and `superpowers:requesting-code-review`.
- Frontend UI: `shadcn-ui` (Tailwind 3 / React 18 variant). Do not use `nextjs-app-router` or `react-19`: they
  conflict with the stack.

## Design
- Colours: navy #0A2A4F, blue #1B6FD1, green #1FA971 (up to date), light blue #A9D3F5, background #F3F8FC, white cards.
  Status: green = up to date, blue = due soon, amber #E0A13A = due today, red #D64545 = missed.
- Fonts: Montserrat (Latin), Noto Sans Bengali (Bangla). Mobile-first (360 px) family app; desktop clinic dashboard.

## Priority right now (time is short)
Demo is on 21 Dec. Build **only the Must requirements** and get the six demo use cases working end to end:
1. UC-1 Register a household + duplicate check + consent + family links
2. UC-2 Scan an old EPI card → review → confirm
3. UC-4 Ask Tika (RAG, Bangla) + emergency prompt + hand-off to health worker
4. UC-3 Rabies after a dog bite → PEP schedule → missed dose → relative gets SMS
5. UC-5 Clinic scans QR → confirms dose → overdue list updates
6. UC-6 Admin: approve a clinic **with a free pilot plan in the same step** (no payment), upgrade Rina's family to
   Family Plus directly ("pilot family"), then show the manual payment path: a second clinic submits a bank draft number for the Tk 2,000 plan and the
   finance officer verifies it
Every AI step needs a fallback for stage failures (cached answers, a seeded scan result, an on-screen SMS log).
Should/Could items (SRS 3.10 to 3.12) only after every Must passes.
Section 3.15 (vaccine catalogue, clinic stock, personal plan, appointments, in-app notifications) and FR-SCH-05 to 10
are **Release 2, after the demo**: "Must (R2)" is not a demo Must. Its build order is in SRS section 11.

## Seed data
Rina Akter's household (Dhaka): Rina 32 (Td up to date), husband Karim 38 (abroad, gets alerts),
father-in-law Abdul 67 (Rina is caregiver, flu due), son Rafi 9 (rabies PEP: dose 3 due tomorrow),
daughter Nusrat 14 (HPV done), newborn 6 days (BCG + OPV-0 due). One clinic, "Mugda Ward 7", with 40 synthetic patients.
Rosters (`seed_rosters` in `seed/seed.py`, also run by `--orgs-only`): Shapla Knitwear (employer) with 12 employees in
every sharing state; Baitul Safar clients with booking refs; Mugda General with 8 patients; Morsheda Begum
(01700000010, family) with waiting requests from Shapla Knitwear and Baitul Safar. Every demo password is `Tika@2026`;
the full account list is in `tika_tracker_backend/docs/LOCAL_SETUP.md` ("Demo accounts").

## How to work in this repo
- Plan before coding: propose a short plan mapped to requirement IDs, then implement in small, tested steps.
- Tag commits and PRs with the requirement IDs they satisfy (e.g. `FR-SCH-01`).
- Write tests alongside code: rules engine unit tests, API permission tests, RAG eval script (SRS 4.4).
- When unsure about a requirement, check `docs/SRS.md` and ask; do not invent medical content.

## Build status (update as steps land)
Run and set-up instructions: `tika_tracker_backend/docs/LOCAL_SETUP.md`. Backend tests: `cd tika_tracker_backend && .venv/bin/pytest -q`.
- Done: Supabase schema + seed; rules engine; `/auth`, `/me`, `/me/family`, `/persons/{id}`, `/persons/{id}/schedule`;
  registration `POST /persons` with duplicate check, `/relationships` link requests, `/consents`.
- Record takeover (claim): an adult added by a relative takes the record over on self sign-up when NID + DOB match a
  record no account owns AND the OTP-verified phone is either the mobile the relative stored, or registered to that
  NID in the government phone-to-NID record. Demo uses `tika.demo_sim_registry` (synthetic hashes, `NID_REGISTRY=demo`);
  the real service plugs into `app/services/nid_registry.py`. Never auto-merge: a claim links the account, it never
  combines two records.
- Card scan (UC-2) done: `POST /scans` (two crops: dose table -> Gemini/OpenRouter, name header -> local
  Ollama/Tesseract only; seeded sample result when no provider), `POST /doses` (family: scan/self_report; clinic:
  clinic; clinic doses never overwritten; course vaccines join the current course), `GET /vaccines`.
  Scan screen: pick person -> mark dose table -> mark name (optional) -> review every row (amber < 0.8) -> save.
- Ask Tika (UC-4) done: `POST /assistant/ask`, `POST /assistant/emergency-alert`, `POST /handoffs`; code in `app/rag/`
  (safety, embed, retrieve, ingest, answer). Guardrails: keyword emergency screen before any AI, then AI triage that can
  only add emergencies; fixed message with **999** (Bangladesh, not 911) and helpline 16263; off-topic refusal;
  names/IDs/numbers redacted before any AI call; every sentence must cite a source; dose/diagnosis output blocked;
  cache for provider failure (never for own-record answers). Emergency card in the app: call buttons, then a 10 s
  countdown that SMSes the record's closest alert relative (never the asker or the patient; only after an emergency answer); SMS says only "help requested, call
  {asker}", max one per record per 10 min, logged to the reminders table + audit. Knowledge base is empty until
  reviewed docs are listed in `kb/sources.yaml` and `python -m app.rag.ingest` runs (writes to the shared cloud DB).
  Checks: `python -m scripts.check_providers`, `python -m scripts.eval_rag` (safety 20/20 on 18 Dec).
- Accounts + panels (SRS 3.13) done 19 Dec: phone + password sign-in (scrypt, lockout, `pv` claim ends old sessions on a
  password change); five panels with their own sign-in page and token (`tika-token-<panel>`), `AuthProvider` in
  `src/app/AuthContext.tsx`, panel gate in `src/App.tsx`, shadcn components in `src/components/panels/` (SignInPanel,
  OrgGate apply/status, AccountMenu + PanelSwitcher, PanelChooser on the landing page). Demo sign-in fills the form from
  `/auth/demo-accounts` (password `Tika@2026`); no password-less route. Seed accounts: `seed/seed.py` `DEMO_ACCOUNTS`.
- Frontend on live API, EN + বাংলা: Home, Family, Profile, Digital card, Register (UC-1), Manage access (consent), Scan (UC-2), Ask Tika (UC-4), Rabies + SMS log (UC-3), Clinic dashboard (UC-5).
  Strings live in `src/i18n.ts` (`bn` is typed against `en`; a missing Bangla string fails the build). Bangla needs a
  native-speaker review before the demo.
- Organisations (step 0 of UC-6) done: `tika.organization` (+ `org_document`, `verification_decision`); clinic/agency
  staff act only for an **approved** organisation (`permissions.org_approved`, checked every request; new clinic and
  agency routes use `require_org_approved(...)` in `app/deps.py`). Seed: Mugda Ward 7, Mugda General (no plan yet) and
  Baitul Safar approved; Kamalapur Community Clinic pending. `python -m seed.seed --orgs-only` adds missing orgs
  without wiping anything.
- UC-3 rabies + reminders done: reminder job (`app/services/reminders.py`, APScheduler every `REMINDER_INTERVAL_SECONDS`
  in the API process, idempotent via `dedupe_key`): SMS 3 days and 1 day before (PEP also on the due day) to "first"
  recipients, only 08:00–21:00 Dhaka (`REMINDER_HOURS`); when a dose becomes overdue a "missed" SMS to them, then after `escalate_after_hours` (24 h, PEP 12 h) an
  escalation SMS to "escalation" relatives. Nothing reads plan state. `POST /rabies/start`, `GET /facilities`,
  `GET /reminders/log` (on-screen SMS log), demo clock `GET /demo/clock`, `POST /demo/advance-clock`,
  `POST /demo/reset-clock` (demo mode only; reset also deletes fast-forwarded messages so a rehearsal can repeat).
  The demo clock is shared by everyone using the cloud DB: reset it after each rehearsal.
  SMS provider `log` (default) or `twilio` (`app/services/sms.py`). One cycle at a time across processes (Postgres
  advisory lock); each message row is committed before it is sent, so a failure never resends; the cycle is audited.
- UC-5 clinic done (`app/routers/clinic.py`, all routes `require_org_approved("clinic")`): `GET /clinics/{id}/overdue`
  (own clinic only, else 404; everyone who consented (`clinic_share`) to that clinic, since a person may pick and share with several clinics (registration `clinic_ids`, `GET /clinics`, Manage access; no default clinic); most days overdue first; KPIs;
  each row shown audited), `POST /reminders/send` (one overdue nudge per person per day; ids no longer on the
  list are skipped), `GET /clinics/{id}/handoffs`, `POST /handoffs/{id}/answer` (SMS only to the person who asked; 409 when already answered or no phone).
  A clinic `POST /doses` texts the family "dose confirmed". QR holds only the Tika ID: the screen scans it with the
  browser's BarcodeDetector (Chrome) or takes a typed ID, plus a "sample card (Rafi)" button for stage.
  Stage order: UC-3 fast-forward -> UC-5 (Rafi is in the list, confirm -> list drops by one) -> then **Reset clock**,
  which also deletes doses dated after the real today so the rehearsal repeats.
- UC-6 admin + billing done (SRS 3.11, 3.12). Tables `admin_user`, `plan` (versioned), `subscription` (one live per
  owner; `source` payment | invoice | admin_grant | trial), `invoice`, `payment` (`(method, reference_id)` unique among
  non-rejected payments, compared as letters+digits uppercased, so `PO-552901` = `po 552901`; a rejected reference can be
  resubmitted; only the reference is stored); licence files and slips live in the DB (PDF/JPEG/PNG, checked by magic bytes, 2 MB).
  Rules in `app/services/billing.py`; routers `admin.py` (overview, people search without dose data, org queue +
  decision with optional complimentary/trial plan in the same transaction, licence view audited), `admin_billing.py`
  (plans, grant/revoke/state, payments verify/reject, invoices mark-paid), `billing.py` (`/billing/me`, `/billing/invoices`,
  `/billing/manual-payments`, `/orgs/apply`). Roles via `require_admin(...)` in `app/deps.py` (super admin passes all):
  verification officer = orgs + people; finance = plans, grants, payments, people (+ reads the org list); content
  reviewer = overview only. The scheduler job also ends grants/trials (`billing.expire`). Nothing in reminders, rabies
  or the emergency path reads plan state (test: a suspended family still gets reminders).
  Demo accounts (seed): admins 01700000300 super, …301 verification, …302 finance, …303 content reviewer; Mugda General
  billing desk 01700000110 (clinic). Ward 7 is on a paid Clinic plan, Baitul Safar on a complimentary pilot, Kamalapur
  is pending with a sample licence PDF. The frontend keeps one demo session per account side by side (`Session` in
  `src/api/client.ts`). Since 19 Dec each admin role and each payer signs in with its own account (no role switcher).
- Agency portal (FR-REC-02) done (`app/routers/agency.py`, all routes `require_org_approved("agency")`):
  `GET /agencies/{id}/groups` (counts only), `GET /agencies/{id}/groups/{group_id}` (pilgrims in the group who have an
  active `agency_status` consent for this agency; status from `rules.engine.check_hajj` and the rules file, plus ACWY
  date/product/valid-until and "flu within the yearly interval"; those who did not share are only counted; each row
  audited), `POST .../remind` (SMS to the not-ready pilgrim's alert contacts, once per pilgrim per group per day;
  ready, unshared and other-group ids skipped). Screen `src/screens/AgencyScreen.tsx`.
- Campaigns (FR-NEW-02) done: admin **Campaigns** tab (content reviewer = the doctor role, and super admin;
  `app/routers/admin_campaigns.py`): vaccine from the rules file, area (from people's areas), age band, optional sex,
  dates (start not in the past, at most 90 days); live preview shows counts only (eligible / reachable by SMS), never
  names. Create flags everyone active in the area whose age is in the band on any campaign day, and sends one Bangla +
  English SMS per recipient listing everyone they look after ("first" alert recipients, else the record's phone);
  only in `REMINDER_HOURS`, otherwise at the next morning cycle. The reminder job (`campaigns.run_all`) repeats this
  each minute for live campaigns, so people registered later are flagged too; people nobody can text stay un-notified.
  Cancel needs a reason; sent messages stay sent. Create/cancel audited. Code in `app/services/campaigns.py`.
- Offline mode (FR-NEW-01, installable app + local cache + sync) was removed from the SRS on 19 Dec: out of scope for
  the final round. Do not build it. The stage fallbacks (cached AI answers, seeded scan result, on-screen SMS log) stay.
- Done 19 Dec: UC-1 to UC-6 rehearsal (scripted, ~12 s), README AI disclosure, and the Must check. Open gaps are in
  `docs/must-check.md` (kept documented, not being fixed yet): empty knowledge base (UC-4 blocker, team action), no org
  apply screen (FR-ADM-02), no CI, English-only screens, API median 500–660 ms vs 500 ms target, clinic list not
  re-sortable, no card-accuracy eval. Next: whatever the team picks from that list, then Should items only.
- UC-6 rehearsal reset (demo only): `POST /admin/demo/reset-uc6` (super admin, `DEMO_MODE=true`; button on Admin >
  Overview; `app/services/demo_reset.py`) puts Kamalapur back to pending, removes Mugda General's and Rina's
  plans/invoices/payments; touches nothing else and is audited. Rehearsal fixes of 19 Dec: OPV dose 0 accepted, dose
  numbers checked against the rules file, the sample scan card dated from the person's birth.
- Organisation rosters (SRS 3.14, FR-ORG-01..09, UC-7) done 20 Dec: table `tika.org_member` (migration
  `20261220000000_org_members.sql`; kind employee | client | patient; status invited | linked | declined | removed; one
  live row per org + phone (per group for clients)). Code: `app/services/rosters.py`, routers `employer.py`
  (`/employers/{org_id}/employees`), `agency.py` (`POST /agencies/{id}/groups`, `/agencies/{id}/clients`),
  `clinic_patients.py` (`/clinics/{id}/patients`, `/patient-requests`), `share_requests.py` (`/me/share-requests`,
  accept/decline). Accept grants a scoped consent (`employer_status` -> `employer:<org uuid>`, `agency_status`,
  `clinic_share`); removal ends it. Clinic walk-ins go through `find_candidates` first. FR-ORG-09: a parent takes over a
  clinic-registered child on self sign-up (BRN + DOB match, record phone = verified account phone, no manager yet).
  Frontend: `EmployerScreen`, `ClinicPatientsScreen` (Clinic > Patients), `AgencyClientsScreen` (Agency > Clients),
  `components/roster/ShareRequests` on Home; Manage access names organisations from `grantee_name`. Tests:
  `tests/test_rosters.py` (14) and the Playwright suite `tika_tracker_frontend/e2e/` (`npm run e2e`, local stack on
  8001/5174, see LOCAL_SETUP "End-to-end tests").
- Landing page revamp + overlay fixes (20 Dec): product copy in EN + BN (`landS` in `src/i18n.ts`), no developer
  wording ("panel" is never shown to users: they are "portals"), demo guide link only in demo mode
  (`app/useDemoMode.ts`). One opaque scrim for all overlays (`.tika-scrim` / `.modal-backdrop` in
  `theme-dark-overrides.css`), toasts at z-index 100 above dialogs.
- Done 21 Dec (Family side of Release 2): My vaccinations dashboard and timeline (FR-MYV-04), Find a clinic with own prices and next
  free slot (FR-MYV-06), clinic vaccination days and booking with no double booking (FR-CVM-04, FR-APT-01: `app/routers/appointments.py`,
  `app/services/appointments.py`, Clinic > Appointments, demo sessions in `seed/stock.py` `seed_sessions`), and the vaccination history PDF
  (FR-MYV-07: `app/routers/history.py`, `app/services/pdf.py`). Booking asks the person to share the record with that clinic; it never
  reserves stock. Tests: `tests/test_appointments.py`, `tests/test_history_pdf.py`, `e2e/appointments.spec.ts`.
- Still to build (21 Dec): in-app notifications for staff (low stock, new bookings), SMS appointment reminders, catalogue review extras
  (FR-CAT-01/05), FR-SCH-05 to 10 (needs the reviewed rules file), products per clinic offer (FR-CVM-03),
  clinic vaccination overview (FR-CVM-06). Full status: SRS 3.15.7. Data model in SRS section 5; open medical points to verify (TCV
  start, HPV programme, OPV-0, PCV timing, licensed brands, rabies regimens) in SRS 12.2. Today's Alerts screen is
  still sample data until FR-NTF-01 lands.
- Must-check fixes (21 Dec, verified end to end: `pytest` 318 passed, Playwright E2E 25/25 passed): fixed stale
  DOB-dependent dates in `tests/test_scan.py`; added overdue column sort toggle in `ClinicScreen.tsx` (`FR-CLN-02`);
  added `.github/workflows/ci.yml` (`NFR-MNT-02`: Postgres + pgvector `pytest -q` and frontend `npm run build`);
  reduced API latency (`NFR-PERF-02`: `pool_pre_ping=False` with `pool_recycle=300`, 3 s remote demo-clock cache cleared
  on `advance`/`reset`/`reset_engine`, reused owner `Permission` query in `GET /persons/{tika_id}`; measured on port
  `8000` to Mumbai: `/me/family` 542 ms, profile 601 ms, schedule 588 ms); moved Account, Clinic chart/map, and Demo
  guide strings into `src/i18n.ts` (`NFR-USE-01`). Backend runs on port **8000** by default (8001 is only for the local
  Playwright E2E stack).
- Release 2, 20–21 Dec (pushed to Supabase cloud, `--orgs-only` seeded): catalogue + clinic stock/appointment tables
  (migrations `20261220010000`, `...020000`), plan API (`/persons/{id}/vaccine-plan`), notifications API
  (`/notifications`, writer `app/services/notifications.py`, not yet called by the reminder job), and reference prices
  (`20261220030000_vaccine_pricing.sql`, `seed/pricing.py`: 39 pooled unverified observations,
  `app/routers/admin_pricing.py`, public `GET /catalogue/vaccines/{code}/prices`, Admin > Vaccine prices tab;
  `tests/test_pricing.py`, `e2e/pricing.spec.ts`). Clinic > Vaccines (FR-CVM-01/02, FR-PRC-05/06:
  `app/routers/clinic_offers.py`, append-only price history, read-only reference range; `tests/test_clinic_offers.py`,
  `e2e/clinic-vaccines.spec.ts`). Clinic > Stock + give from stock (FR-INV-01..04, FR-CVM-05:
  `app/routers/clinic_stock.py`, `app/services/stock.py`, balance = sum of append-only `stock_txn`, FEFO, expired/recalled
  lots refused with 409; demo lots for Ward 7 in `seed/stock.py`, synthetic lot numbers — each stage rehearsal of UC-5
  with a lot uses one Verorab vial, so reseed or receive more). Clinics also give any active catalogue vaccine outside
  the schedule (dialog 'Another vaccine'; Patients > Give vaccine, also opened right after a walk-in registers); shown
  to families as 'Other vaccines given'. Families stay on the schedule. Catalogue drafts (`include_drafts`) are
  admin-only. Done / not done per requirement: SRS 3.15.7.
- Re-seeding (`python -m seed.seed`) wipes the shared cloud data: tell the team first.

## Folder layout
- tika_tracker_frontend/: Round 1 mockup (React + Vite). Build on it; keep the existing screens, components and styling.
  Replace mock data in src/data/mock.ts with real API calls one screen at a time. Light revamp with shadcn only (19 Dec decision); keep each screen's content and flow.
- tika_tracker_backend/: FastAPI backend (new). Owns the database, rules engine, RAG, reminders.
- **One monorepo** (since 18 Dec): the root `tika_tracker/` folder is the git repo, holding CLAUDE.md, docs/, backend
  and frontend. Remote: https://github.com/anindyakabbyabiswas/tika_tracker_frontend (to be renamed on GitHub later);
  default and working branch `final-build`; `main` holds only the initial commit; tag `round-1` marks the Round 1
  demo snapshot. Both earlier repos' histories are merged in;
  their old `.git` folders are backed up in `../tika_tracker_git_backup_2026-12-18/`. Commit from the root.
- The frontend talks to the backend only through the REST API in docs/SRS.md section 6.2.