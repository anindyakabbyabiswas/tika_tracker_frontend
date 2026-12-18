# Tika Tracker

One lifelong vaccine record for every person in Bangladesh, with consent-based family links, Bangla SMS reminders that
reach basic phones, clinic confirmation by QR, and a Bangla/English assistant that answers only from reviewed sources.
Team HackerBot's entry in Aethermind 2026 (BRAC University, Medical & Healthcare). Final-round demo: 21 December 2026.

| Folder | What it is |
|---|---|
| [`tika_tracker_backend/`](tika_tracker_backend/) | FastAPI API: database, rules engine, reminders, Ask Tika (RAG), card reading. Setup: [`docs/LOCAL_SETUP.md`](tika_tracker_backend/docs/LOCAL_SETUP.md) |
| [`tika_tracker_frontend/`](tika_tracker_frontend/) | React + Vite web app (family app, clinic and partner portals), English and Bangla |
| [`docs/SRS.md`](docs/SRS.md) | Software Requirements Specification: requirement IDs are the source of truth |
| [`docs/competitor-comparison.md`](docs/competitor-comparison.md) | Why each feature exists |
| [`CLAUDE.md`](CLAUDE.md) | Project rules, decisions and build status (kept up to date as each step lands) |

**AI tools, APIs and models:** listed with what each one receives in
[`tika_tracker_backend/README.md`](tika_tracker_backend/README.md#ai-tools-apis-and-models). All data in this
repository is synthetic. Secrets live only in `.env` files, which are never committed.

**Branches:** `final-build` (default) is the final-round build; tag [`round-1`](https://github.com/anindyakabbyabiswas/tika_tracker_frontend/tree/round-1)
is the Round 1 demo snapshot.

Licence: MIT ([backend](tika_tracker_backend/LICENSE), [frontend](tika_tracker_frontend/LICENSE)).
