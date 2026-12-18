# Tika Tracker API

FastAPI backend for Tika Tracker (Team HackerBot, Aethermind 2026). One lifelong vaccine record per person,
consent-based family links, reminders, clinic confirmation by QR, and the Ask Tika assistant.

- Setup and running on a Mac: [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md)
- Requirements: `../docs/SRS.md` (requirement IDs FR-*, NFR-*)
- Tests: `.venv/bin/pytest -q` (local Postgres + pgvector; never the cloud database)

## AI tools, APIs and models

The full list, with model versions, what each one receives and what happens when it fails, is in the
[AI disclosure](../README.md#ai-disclosure) of the root README. Model names are set in `.env`
(`GEMINI_ANSWER_MODEL`, `GEMINI_FAST_MODEL`, `GEMINI_EMBED_MODEL`, `OPENROUTER_MODEL`, `OLLAMA_VISION_MODEL`);
change the table there when you change one here.

## Licence

MIT, see [LICENSE](LICENSE).
