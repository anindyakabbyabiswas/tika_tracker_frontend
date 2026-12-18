# Tika Tracker API

FastAPI backend for Tika Tracker (Team HackerBot, Aethermind 2026). One lifelong vaccine record per person,
consent-based family links, reminders, clinic confirmation by QR, and the Ask Tika assistant.

- Setup and running on a Mac: [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md)
- Requirements: `../docs/SRS.md` (requirement IDs FR-*, NFR-*)
- Tests: `.venv/bin/pytest -q` (local Postgres + pgvector; never the cloud database)

## AI tools, APIs and models

All are pre-trained; nothing is trained or fine-tuned. Model names are set in `.env`.

| Use | Tool / model | Where it runs | What it receives |
|---|---|---|---|
| Ask Tika answers, card dose-table reading | Google Gemini API, `gemini-3.8-flash` | Google cloud | Redacted question + reviewed source passages; the cropped dose table only |
| Query triage/rewriting, re-ranking | Google Gemini API, `gemini-3.5-flash-lite` | Google cloud | Redacted question, source passages |
| Embeddings (1536 dims) | Google Gemini API, `gemini-embedding-001` | Google cloud | Knowledge-base text, redacted search queries |
| Fallback on Gemini 429/5xx | OpenRouter API, `google/gemma-4-31b-it:free` | OpenRouter | Same as the Gemini call it replaces |
| Card header (child's name) | Ollama, `qwen2.5vl:3b` | Locally on the Mac | The cropped name header |
| Card header fallback | Tesseract OCR 5 (`ben` + `eng`) | Locally on the Mac | The cropped name header |
| Writing code | Anthropic Claude Code (Claude Opus 5.5); OpenAI ChatGPT (Codex) for the Round 1 UI | Developer tools | Source code only, no patient data |

Never sent to an external AI API: NID, BRN, phone numbers, full names, Tika IDs (see `app/rag/safety.py`).
Vaccine schedules come from the versioned rules file `app/rules/schedule.v1.json`, never from an AI model.

## Licence

MIT, see [LICENSE](LICENSE).
