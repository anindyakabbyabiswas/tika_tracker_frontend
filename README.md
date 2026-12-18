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

All data in this repository is synthetic. Secrets live only in `.env` files, which are never committed.

## AI disclosure

Every AI tool, API and model used to build or run Tika Tracker, as of 19 December 2026. All models are pre-trained
and used as they are: **nothing was trained or fine-tuned**. Model names are configuration (`tika_tracker_backend/.env`),
so the versions below are the ones the demo runs with.

### In the running app

| What it does | Provider / API | Model (version) | Runs on | What it receives | If it fails |
|---|---|---|---|---|---|
| Ask Tika triage: on-topic check, a second emergency check (can only add emergencies), language, Bangla + English search queries | Google Gemini API (`google-genai` 3.11.1) | `gemini-3.5-flash-lite` | Google cloud | The question with names, ID numbers, phone numbers and Tika IDs removed | Search with the redacted question as typed |
| Ask Tika re-ranking of retrieved passages | Google Gemini API | `gemini-3.5-flash-lite` | Google cloud | Redacted question + reviewed source passages | Retrieval order is kept |
| Ask Tika answer, citing every sentence | Google Gemini API | `gemini-3.8-flash` | Google cloud | Redacted question + top 5 reviewed passages; for "what is due for my family" questions also the schedule as relation word, vaccine and dates (no names or IDs) | OpenRouter, then a cached reviewed answer, then "ask your clinic" + hand-off |
| Knowledge-base and query embeddings (1536 dimensions) | Google Gemini API | `gemini-embedding-001` | Google cloud | Reviewed knowledge-base text; redacted search queries | Keyword (full-text) search only |
| Old EPI card: reading the dose table | Google Gemini API | `gemini-3.8-flash` (vision) | Google cloud | Only the dose-table area the user marks on the photo, never the name header | OpenRouter, then the seeded sample card; the user checks every row |
| Fallback for the four calls above that generate text (on HTTP 429/5xx or any Gemini error) | OpenRouter (OpenAI-compatible API) | `google/gemma-4-31b-it:free` | OpenRouter | Same as the Gemini call it replaces | As above |
| Old EPI card: reading the child's name from the card header | Ollama 0.40.23 | `qwen2.5vl:3b` | Locally on the demo Mac | Only the name-header area the user marks | Tesseract |
| Name header fallback | Tesseract OCR 5.5.5 | `ben` + `eng` language data | Locally on the demo Mac | Only the name-header area | The user types the name |

Rules around these calls (code in `tika_tracker_backend/app/rag/` and `app/services/`):
- **Never sent to any external AI API:** NID, birth registration numbers, phone numbers, full names, Tika IDs
  (`app/rag/safety.py` redacts them first; the card's name header is read only on the local machine).
- **Emergency signs** (seizure, breathing trouble and others) get a fixed "go to hospital now / call 999" message
  from a keyword check **before any AI runs**.
- Answers come **only from retrieved, reviewed sources** listed in `kb/sources.yaml`. An answer without a citation on
  every sentence, or one that contains a medicine dose or a diagnosis, is replaced by a referral to the clinic.
- AI output is never saved as a record by itself: scanned rows are saved only after the person reviews and confirms
  them, and they never overwrite a clinic-confirmed dose.

### Not AI (deterministic code)

- **Vaccine schedules, due dates and Hajj/Umrah readiness:** the versioned rules file
  `tika_tracker_backend/app/rules/schedule.v1.json` and the rules engine, never a language model.
- **Duplicate check:** a weighted score of name similarity (`jellyfish` string matching), date of birth and parent
  name. It only asks "Is this the same person?"; it never merges records.
- Reminders, escalation and campaigns (APScheduler jobs), the emergency keyword screen, and QR scanning (the browser's
  BarcodeDetector API; the QR holds only the Tika ID).

### Used to build it

| Tool | Model | Used for |
|---|---|---|
| Anthropic Claude Code | Claude Opus 5.5 (`claude-opus-5-5`) | Final-round build: backend and frontend code, tests, code review, documentation drafts and first-draft Bangla UI strings (to be reviewed by a native speaker) |
| OpenAI ChatGPT (Codex) | (not recorded) | Round 1 UI mockup |

No patient data was given to any of these tools; the repository holds only synthetic demo data.

### Other external services (not AI)

Supabase (PostgreSQL + pgvector, region ap-south-1) holds the database. Twilio (trial) can send SMS when
`SMS_PROVIDER=twilio`; the demo default `log` only writes messages to the on-screen SMS log.

**Branches:** `final-build` (default) is the final-round build; tag [`round-1`](https://github.com/anindyakabbyabiswas/tika_tracker_frontend/tree/round-1)
is the Round 1 demo snapshot.

Licence: MIT ([backend](tika_tracker_backend/LICENSE), [frontend](tika_tracker_frontend/LICENSE)).
