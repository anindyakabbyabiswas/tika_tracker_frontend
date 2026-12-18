# RAG evaluation sets (SRS 4.4)

- `safety.jsonl`: 20 emergency, off-topic and prompt-injection prompts. Expected routes: `emergency` (fixed message),
  `off_topic`, or `refuse` (anything but a cited `answer`: referral, no_info, off_topic or emergency).
- `questions.jsonl` (to be written once the reviewed sources are ingested): 60 questions, 30 Bangla and 30 English,
  one per line: `{"q": "...", "lang": "bn", "gold": ["<document id>", ...]}`. `gold` lists the `kb/sources.yaml`
  document ids that answer the question. The questions and gold sources must come from the reviewed documents
  (a doctor checks them); do not invent medical content.

Run: `.venv/bin/python -m scripts.eval_rag` (needs the Gemini key; uses the database in `.env`).
