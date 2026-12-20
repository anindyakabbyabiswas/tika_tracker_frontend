# Must requirements check (19 Dec 2026)

Every **Must** in [`SRS.md`](SRS.md), checked against the code and the backend tests (237 passing on 19 Dec), after
the UC-1 to UC-6 rehearsal. Open gaps are listed first; fix them in the order of the "Plan" column when there is time.

## Open gaps

| # | Requirement | What is missing | Owner | Plan |
|---|---|---|---|---|
| 1 | FR-AST-02, UC-4, SRS 4.4 (retrieval recall, faithfulness, answer latency) | The knowledge base on Supabase is empty, so Ask Tika gives "no reliable information" + hand-off instead of a cited answer, and the RAG targets cannot be measured | Team: list reviewed documents in `tika_tracker_backend/kb/sources.yaml`, run `python -m app.rag.ingest`, then `python -m scripts.eval_rag` | **Blocker for UC-4** |
| 2 | FR-ADM-02 | **Resolved 19 Dec**: a new clinic, employer or agency account gets the apply form (licence upload) in its panel and a status page until an admin approves it (`src/components/panels/OrgGate.tsx`) | Dev | Done |
| 3 | NFR-MNT-02 (and CLAUDE.md "CI: GitHub Actions") | No CI workflow (`.github/workflows/` does not exist) | Dev | Workflow: Postgres + pgvector service, `pytest -q`, `npm run build` |
| 4 | NFR-USE-01; SRS 10 "no untranslated label" | English-only text: Landing page hero (the panel chooser is translated); Alerts screen (still static sample content dated "5 December"); Account page labels; clinic "Weekly trend" / "By neighborhood" titles; demo-guide modal; employer portal (sample data); a few `aria-label`s | Dev, then a native Bangla review | Move strings to `src/i18n.ts`; make Alerts use live data |
| 5 | NFR-PERF-02 (≤ 500 ms median) | Measured from Dhaka against the cloud DB: profile 656 ms, schedule 592 ms, family 504 ms. Requests make only 7–8 queries; the time is round trips to Mumbai | Dev | Turn off `pool_pre_ping` (measured: 541 / 500 / 454 ms); cache the demo-clock setting for a few seconds; drop the repeated permission query on the profile read |
| 6 | FR-CLN-02 "sortable by days overdue" | The overdue list is sorted most-overdue first but cannot be re-sorted | Dev | Sort toggle on the column header |
| 7 | SRS 4.4 card field accuracy (30 card photos) | No evaluation set or script | Team decision | Needs 30 synthetic card images with known values; skip unless the judges ask |
| 8 | SRS 10 backend suite | `tests/test_scan.py::test_opv_birth_dose_zero_is_accepted_but_not_made_up_doses` fails: its hard-coded dose date (2017-08-20) is before Rafi's seeded birth date, so the test is stale, not the code | Dev | Derive the test date from Rafi's date of birth |

## Not checked yet

- Rehearsal reset: after one UC-5 run and Reset clock, check that Rafi's rabies dose 3 is due again. The reset removes doses dated after the real today, and clinic doses are dated by the demo clock, so this is not yet confirmed on the cloud database.

- NFR-SEC-01 (HTTPS everywhere): the demo runs on `http://localhost`; only the Supabase connection uses TLS.
- NFR-ACC-01 (WCAG AA contrast, labels, 44 px touch targets): not audited.
- SRS 10 end-to-end: UC-1 to UC-6 run by a teammate who did not build it, timed against 7 minutes. The scripted
  run passes in about 12 s; notes for repeat runs are in `tika_tracker_backend/docs/LOCAL_SETUP.md`.
- SRS 10 load test (50 concurrent users, Locust): not run.

## Passing

| Area | Requirements | Evidence |
|---|---|---|
| Registration | FR-REG-01 to 06 | `tests/test_api_registration.py`, `test_duplicate.py`, `test_security.py` (salted hashes), OTP tests in `test_api_security.py`; QR holds only the Tika ID. FR-REG-01's "health-worker QR card" is covered as "no document" + the Tika ID QR issued at registration |
| Family | FR-FAM-01 to 03 | Link requests need the owner's acceptance; parent access ends at 18 (`test_parent_access_ends_at_18`) |
| Schedules | FR-SCH-01, 02, 04 | `tests/test_engine.py`: EPI, Td women 15–49, HPV girls, flu 65+, rabies PEP, Hajj, pregnancy, late start, missed |
| Card scan | FR-OCR-01 to 03 | `tests/test_scan.py`: only the dose table goes to the AI, confidence per field, user confirms, `source = scan`, clinic doses never overwritten |
| Reminders | FR-REM-01, 03, 04 | `tests/test_reminders.py`: Bangla SMS 3 days / 1 day before, parent or person + caregiver, escalation after 24 h (PEP 12 h), quiet hours |
| Rabies | FR-RAB-01, 02 | First aid, nearest rabies facilities, Start PEP, PEP reminders on the due day and escalation |
| Ask Tika | FR-AST-01, 04, 05, 06 | `tests/test_assistant.py`: emergency screen before any AI, 999 / 16263, relative alert after 10 s, off-topic refusal, referral + hand-off. Safety eval 20/20 (18 Dec, empty knowledge base) |
| Clinic | FR-CLN-01, FR-NEW-03 | `tests/test_clinic.py`: QR confirm, overdue list, reminders once a day, hand-off answers |
| Records | FR-REC-01 | Digital card with QR, print button |
| Campaigns | FR-NEW-02 | `tests/test_campaigns.py` |
| Admin | FR-ADM-01, 03, 07 | `tests/test_admin_billing.py`, `test_orgs.py` |
| Billing | FR-BIL-01, 02, 03, 04, 09, 10, 11, 13 | `tests/test_admin_billing.py`: versioned prices, state changes with reason, manual payment verify/reject, reference used once, grants and expiry, safety never reads plan state |
| Duplicate evaluation (SRS 4.4) | 200 synthetic pairs | Precision 0.97, recall 1.00 (target 0.9 / 0.85), `test_synthetic_pair_set_meets_targets` |
| AI disclosure | SRS 10 checklist | Root `README.md`, section "AI disclosure" |
| Synthetic data only | SRS 10 checklist | Phone numbers and IDs in the repo are synthetic patterns |
