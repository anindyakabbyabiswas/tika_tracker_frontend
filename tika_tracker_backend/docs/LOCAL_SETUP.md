# Run Tika Tracker on a Mac (demo setup)

For the 21 Dec demo everything runs on one Mac:

| Part | Where it runs | Port |
|---|---|---|
| API (FastAPI, uvicorn) | this Mac | 8000 |
| Web app (React, Vite) | this Mac | 5173 |
| Database (Postgres + pgvector) | Supabase cloud, project `tika-tracker`, Mumbai | — |
| Card-header name reader (Ollama `qwen2.5vl:3b`) | this Mac | 11434 |
| Test database (only for `pytest`) | this Mac, Postgres 18 | 5433 |

Every teammate's Mac runs the same way, with **the same `.env`**. Steps 1–6 are a one-time setup; step 7 is what you run on demo day.

## 1. Install the tools (Homebrew)

```bash
brew install python@3.12 node supabase/tap/supabase postgresql@18 pgvector ollama tesseract tesseract-lang
```

- `postgresql@18` + `pgvector` are only for the test database. pgvector's Homebrew build does not support Postgres 17, so use 18.
- `tesseract-lang` adds the Bangla (`ben`) data that the name-reader fallback needs.

## 2. Get the code

```bash
git clone https://github.com/anindyakabbyabiswas/tika_tracker_frontend.git tika_tracker
cd tika_tracker
```

One repo holds everything: `CLAUDE.md`, `docs/`, `tika_tracker_backend/` and `tika_tracker_frontend/`. Commit and push
from the root folder. The `.env` file is not in the repo; get it from the team privately (section 3).

## 3. Backend

```bash
cd tika_tracker_backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### The `.env` file (secrets)

Ask the team lead for the `.env` file and pass it **through a password manager or in person, never through git, chat or email**. Put it at `tika_tracker_backend/.env`, then run `chmod 600 .env`.

> **Use the same four keys as everyone else.** `ID_HASH_SALT`, `PHONE_HMAC_KEY`, `PHONE_FERNET_KEY` and `JWT_SECRET` protect data that is already in the shared cloud database. NIDs are hashed with the salt, and phone numbers are encrypted with the Fernet key. With different keys, sign-in fails, phone numbers cannot be decrypted, and duplicate checks miss existing people. Run `.venv/bin/python -m scripts.gen_keys` only when setting up a **new, empty** database.

What each value is (`.env.example` lists them all):

| Key | Value |
|---|---|
| `DATABASE_URL` | Supabase **session pooler** URL, prefixed with `postgresql+psycopg://`. URL-encode the password. |
| `ID_HASH_SALT`, `PHONE_HMAC_KEY`, `PHONE_FERNET_KEY`, `JWT_SECRET` | The shared keys (see the warning above). The API refuses to start if any of them is empty or shorter than 16 characters. |
| `DEMO_MODE=true` | Turns on the demo helpers: the seeded demo accounts can sign in (password `Tika@2026`, listed on each sign-in page), the fixed phone-verification code `123456`, the demo clock and resets, and `/docs`. Off unless set. **Demo only**: the demo password is public, so never expose this API to the internet. |
| `GEMINI_API_KEY` | Google AI Studio key. Used for card reading, answers, query rewriting, re-ranking and embeddings. |
| `OPENROUTER_API_KEY` | Fallback used when Gemini returns 429 or a 5xx error (`google/gemma-4-31b-it:free`). |
| `OLLAMA_URL`, `OLLAMA_VISION_MODEL` | Local name reader; the defaults are correct. |
| `NID_REGISTRY=demo` | Phone-to-NID check used when an adult takes over their record. `demo` reads synthetic hashed pairs from the seed; nothing is sent anywhere. |
| `SMS_PROVIDER=log` | SMS goes only to the on-screen SMS log. Set it to `twilio` and fill in `TWILIO_*` to send real texts from a trial account. |

Check that it connects:

```bash
.venv/bin/python -m scripts.check_seed   # prints the demo household and the ward counts
```

### Supabase CLI (only to change the schema)

The schema lives in `supabase/migrations/*.sql`. To push a new migration:

```bash
supabase login
supabase link --project-ref myylwasfzjsiyimunlch
supabase db push -p "$SUPABASE_DB_PASSWORD"
```

The cloud database is shared, so only one person pushes migrations, and tells the team first.

### Reset the demo data

`seed/seed.py` **deletes every record** in the shared database (all tables except the audit log and the knowledge base) and reloads the synthetic household and the Mugda Ward 7 patients. Tell the team before you run it.

```bash
.venv/bin/python -m seed.seed
```

## 4. Local models

```bash
brew services start ollama
ollama pull qwen2.5vl:3b        # about 3 GB, one time
```

This model reads the child's name from the card header on the Mac, so the name never goes to an external AI API. If Ollama is down, the API falls back to Tesseract (`ben+eng`), and after that to manual entry.

### Check every provider

```bash
cd tika_tracker_backend && .venv/bin/python -m scripts.check_providers
```

This prints OK or FAIL for Gemini (answer model and fast model), the embeddings, the OpenRouter fallback, Ollama and Tesseract. It never prints a key. The free OpenRouter model often returns 429 (rate-limited by OpenRouter itself); that only matters if Gemini also fails.

### Ask Tika knowledge base

Ask Tika answers **only** from documents a reviewer has approved. Until some are ingested it replies "please ask your clinic" (and still shows the emergency message for danger signs).

1. Put each reviewed source in `kb/docs/` as `.md`, `.txt` or `.html` (copy the text out of a PDF).
2. Add an entry for it to `kb/sources.yaml`: id, file, title, url, publisher, language, version date and **reviewer** (files with no reviewer are refused).
3. Run `.venv/bin/python -m app.rag.ingest`. This writes to the shared Supabase database, so tell the team first. Run it again whenever a file changes; old chunks are retired, not deleted.
4. Run `.venv/bin/python -m scripts.eval_rag` to check safety routing, recall@5 and latency (see `kb/eval/README.md`).

## 5. Test database (for `pytest` only)

```bash
initdb -D /opt/homebrew/var/postgresql@18 2>/dev/null || true
pg_ctl -D /opt/homebrew/var/postgresql@18 -o "-p 5433" -l /opt/homebrew/var/log/postgresql@18-tika.log start
createdb -p 5433 tika_test
.venv/bin/pytest -q
```

The tests rebuild `tika_test` from the migration files and never touch Supabase. Postgres does not restart on its own after a reboot, so run the `pg_ctl ... start` line again.

### End-to-end tests (Playwright)

They run the real web app against an API on the local test database (port 8001), never against Supabase. After
`pytest` (which rebuilds `tika_test`), seed it once, then start the API and the web app:

```bash
# keys for the test DB only (not secrets); make a Fernet key once and keep it outside the repo
export DATABASE_URL=postgresql+psycopg://localhost:5433/tika_test ID_HASH_SALT=test-salt-0123456789 \
  PHONE_HMAC_KEY=test-hmac-0123456789 JWT_SECRET=test-jwt-0123456789abcdef PHONE_FERNET_KEY=<a Fernet key> \
  DEMO_MODE=true RUN_SCHEDULER=false SMS_PROVIDER=log GEMINI_API_KEY= OPENROUTER_API_KEY= CORS_ORIGINS=http://localhost:5174
.venv/bin/python -m seed.seed && .venv/bin/uvicorn app.main:app --port 8001
# other terminal
cd ../tika_tracker_frontend && VITE_API_URL=http://localhost:8001 npx vite --port 5174
# third terminal
cd ../tika_tracker_frontend && npm run e2e
```

The suite (`tika_tracker_frontend/e2e/`) signs every demo account in, runs the employer, clinic and agency roster flows,
checks the landing page at 360, 768 and 1280 px in both themes, and checks overlays are opaque. Tests clean up what
they add, so they can run again without a reseed.

## 6. Frontend

```bash
cd ../tika_tracker_frontend
npm ci
npx playwright install chromium   # only for the end-to-end tests
```

The web app reads `VITE_API_URL` and defaults to `http://localhost:8000`. To use an API on another machine, create `tika_tracker_frontend/.env.local` with `VITE_API_URL=http://<ip>:8000`, and add that origin to `CORS_ORIGINS` in the backend `.env`.

## 7. Run it (demo day)

Use two terminals:

```bash
# 1: API
cd tika_tracker_backend && .venv/bin/uvicorn app.main:app --port 8000

# 2: web app
cd tika_tracker_frontend && npm run dev
```

Open <http://localhost:5173> and pick a panel (Family, Clinic, Employer, Pilgrimage agency, Admin). Each panel has its
own sign-in page and session, so several accounts stay open side by side; the **Panels** menu in the header shows who is
signed in where, and the avatar menu has change password, switch account, sign out and sign out of all panels. In demo
mode the sign-in page lists that panel's demo accounts: press one to fill the phone and password (`Tika@2026`), then
**Sign in**. Switch language with **EN / বাংলা** in the header.

| Panel | Demo accounts (phone) |
|---|---|
| Family | Rina 01700000001, Karim 01700000002, Morsheda Begum 01700000010 (has sharing requests waiting) |
| Clinic | Mugda Ward 7 care team 01700000100, Mugda General billing desk 01700000110, Kamalapur in-charge 01700000120 (application pending until UC-6 approves it) |
| Employer | Shapla Knitwear HR 01700000500 (12 synthetic employees) |
| Pilgrimage agency | Baitul Safar staff 01700000200 |
| Admin | super 01700000300, verification 01700000301, finance 01700000302, content reviewer 01700000303 |

A new account can be made from any sign-in page except Admin. A new family account first adds its own record; a new
clinic, employer or agency account sees an application form (licence upload) and then a status page until an admin
approves it. Five wrong passwords lock an account for 15 minutes; **Reset clock** unlocks the demo accounts.

Quick check: <http://localhost:8000/ready> should return `{"status":"ready","database":"connected"}`.

### UC-3 on stage (rabies fast-forward)

Open **Animal bite**, pick Rafi, then in the **Demo clock** card press **Skip to: dose missed** (Rina gets the missed-dose SMS) and **+12 hours** (Karim gets the family alert). Open the SMS log to show both. Then run UC-5 **before** resetting (below). Press **Reset clock** afterwards: the clock is shared by everyone on the cloud database, and the reset also removes the fast-forwarded messages so the next run sends them again.

### UC-5 on stage (clinic, right after UC-3)

Open the **Clinic** panel (Mugda Ward 7 care team). Rafi is now in the overdue list (rabies dose 3). Press **Scan patient QR** and hold
Rafi's digital card (family app → Rafi → Digital card) to the laptop camera (Chrome), or press **Use sample card (Rafi)**
or type `TT-2017-0834`. Check the dose and date, then **Confirm dose given**: the list drops by one, "Doses confirmed
today" goes up, and Rina's SMS log shows "dose confirmed". **Send reminders to all** texts every family left on the
list (once a day). A question Ask Tika handed off appears under **Questions for a health worker**; the answer goes by SMS to
the person who asked. Now press **Reset clock** in the family app: it also removes doses confirmed during the
fast-forward, so the whole story can run again.

**Stock for the rehearsal.** The dialog suggests the earliest-expiry lot (Verorab, DEMO-VRB-0412, 4 left on the demo database). Each confirmed dose takes one vial, so receive more on **Stock** before a stage run. To give a different vaccine (for example to a new walk-in), use the dialog's **Another vaccine** tab or **Patients → Give vaccine**.

The reminder job runs inside the API every minute (`REMINDER_INTERVAL_SECONDS`, `RUN_SCHEDULER=true`). With `SMS_PROVIDER=log` (default) messages only appear in the SMS log; `twilio` also sends them (trial accounts: verified numbers only).

### UC-6 on stage (admin approves, grants, verifies a payment)

Open the **Admin** panel, signed in as the verification officer (01700000301). The overview shows 1 pending
verification. → **Organisations** → Kamalapur Community Clinic → **Open licence document** (sample PDF) → keep
"Complimentary (free) · Clinic, 30 days" → **Approve**: the clinic is approved and on a 30-day pilot in one step.
In a second window sign in to Admin as the finance officer (01700000302), or switch account → **People** → search `TT-2048-0312` → **Upgrade to Family Plus** → reason Pilot →
**Grant plan**. Then, in the **Clinic** panel signed in as Mugda General billing desk (01700000110), open **Plan & billing** → **Get Clinic** → method Bank draft,
reference e.g. `PO 552901`, amount 2000 → **Submit payment** ("pending verification"). Back in **Admin** as the finance
officer → **Payments** → the row shows "matches invoice" → **Verify**: Mugda General's plan is Active, and the
overview shows paying and granted accounts separately. Entering the same draft number again (even as `PO-552901`) is refused; a number the finance officer rejected can be
submitted again after correcting it.

After the approval, the Kamalapur in-charge (01700000120) can press **Check again** and their clinic panel opens.
To repeat the rehearsal without wiping anything else, use **Demo: reset UC-6** on the super admin's Overview (01700000300)
(`POST /admin/demo/reset-uc6`, only when `DEMO_MODE=true`); a full reset of the demo state is `python -m seed.seed` (wipes the shared cloud data: tell the team first). New
installs that already have data: `python -m seed.seed --orgs-only` adds the plans, admin roles and billing demo rows.

### Pilgrimage agency portal

Open the **Pilgrimage agency** panel (Baitul Safar staff). The Umrah group shows first (it departs first); open **Hajj
2027 · Group A**: 7 of 8 pilgrims shared their status (Selina did not, so she is only counted). The status comes from
the rules engine: Golam, Fatema and Abdul are ready, Rahima's polysaccharide dose and Anwar's 2022 conjugate dose have
lapsed, Hasina and Nurul have no dose. **Remind 4 not ready** sends SMS to each pilgrim's alert contacts (see the SMS
log; a second press the same day sends nothing). **Certificate** on a ready row opens the ACWY proof with the QR. The sample pilgrims have synthetic phones 01700000400–409 (an older
cloud seed gets them from `python -m seed.seed --orgs-only`, which wipes nothing).

### Organisation rosters (UC-7, SRS 3.14)

Every password is `Tika@2026`.
- **Employer** (Shapla Knitwear HR, 01700000500): the dashboard is the employee list. Seven employees share, so their
  status and next due vaccine show; the others show only *Waiting*, *Declined* or *Stopped sharing*. **Add employee**
  takes a name and a mobile number and sends a sharing request to that number. Edit and remove are on each row (remove
  asks for a second press and ends the sharing).
- **Family** (Morsheda Begum, 01700000010): Home shows *Sharing requests* from Shapla Knitwear and Baitul Safar.
  **Share** grants the scoped consent; **Decline** shares nothing. Manage access lists each organisation by name.
- **Clinic** (Mugda General, 01700000110) → **Patients**: 8 synthetic patients. **Register patient** runs the duplicate
  check first; **Ask to share** sends a request to an existing record holder.
- **Agency** (Baitul Safar, 01700000200) → **Clients**: create a travel group, add or move clients between groups.
  Shared clients appear in the readiness dashboard.

The cloud data gets these rows from `python -m seed.seed --orgs-only` (adds what is missing, wipes nothing).

### Campaign alert (FR-NEW-02)

**Admin** panel signed in as the content reviewer (doctor, 01700000303) → **Campaigns**. Fill in titles in English and Bangla, vaccine
MR, area Mugda Ward 7, age 9 months to 15 years, dates two to four days ahead: the form shows "N people eligible · N
can be reached by SMS". **Create and send alerts** flags them and sends one SMS per parent or caregiver (Rina gets one
SMS naming Rafi and Nusrat); open her **SMS log** in the family app to show it. Outside 08:00–21:00 the SMS wait for the
morning. The seeded "Polio drops campaign" is picked up by the reminder job once the API runs. Cancel a rehearsal
campaign with a reason; a full reset is a re-seed (tell the team first).

### Rehearsing UC-1 to UC-6 more than once

- **Reset clock** after UC-3/UC-5 (it also deletes fast-forwarded messages and doses dated after the real today).
- UC-1: register the new child under a different name each run, or the duplicate check (correctly) asks
  "Is this the same person?"; answer "No, create a new record".
- UC-6: as **Super admin**, press **Demo: reset UC-6** at the bottom of Admin > Overview (press twice to confirm).
  Kamalapur goes back to pending, Mugda General has no plan or payment (so "PO 552901" can be used again) and
  Rina's family is back on the free core. Nothing else changes; the audit log keeps the rehearsal and the reset.
- UC-4 needs the knowledge base: with no reviewed documents ingested, a vaccine question gets "no reliable
  information" plus the hand-off offer instead of a cited answer (the emergency path works without it).
- With no AI provider the card scan returns the seeded sample card, dated from the chosen person's birth date
  (a newborn's sample holds only BCG and OPV-0); one Penta-2 date is marked amber to check.

### If something fails on stage

| Symptom | Cause / fix |
|---|---|
| Yellow "Offline: showing sample data" bar | The API is not running, or it cannot reach Supabase. Check terminal 1 and `/ready`. The screens still work with sample data. |
| API exits with "…must be set… see docs/LOCAL_SETUP.md" | `.env` is missing, or a secret key in it is empty. |
| Slow pages (~0.5 s) | Normal: each request makes several round trips to Mumbai. |
| Card name not pre-filled | Ollama is not running (`brew services start ollama`). Type the name instead. |
| Gemini errors | The OpenRouter fallback takes over; if both fail, the cached answers and the seeded scan result are used. |
| Ask Tika says "not available right now" | Both Gemini and OpenRouter failed. Questions asked earlier still get their saved (cached) answer; the emergency message and call buttons always work, because they need no AI. |
| Emergency SMS not received | In the demo, SMS goes only to the on-screen SMS log (reminders table); no real phone gets it. |

## Demo accounts (synthetic data)

Password for every account: `Tika@2026` (demo mode only). The demo OTP code, used only to verify a family account's
own phone before a record takeover, is `123456`.

| Portal | Account | Phone |
|---|---|---|
| Family | Rina Akter | 01700000001 |
| Family | Karim (Rina's husband) | 01700000002 |
| Family | Morsheda Begum (sharing requests waiting) | 01700000010 |
| Clinic | Mugda Ward 7 care team | 01700000100 |
| Clinic | Mugda General billing desk | 01700000110 |
| Clinic | Kamalapur in-charge (pending application) | 01700000120 |
| Employer | Shapla Knitwear HR | 01700000500 |
| Agency | Baitul Safar staff | 01700000200 |
| Admin | super admin | 01700000300 |
| Admin | verification officer | 01700000301 |
| Admin | finance officer | 01700000302 |
| Admin | content reviewer | 01700000303 |
