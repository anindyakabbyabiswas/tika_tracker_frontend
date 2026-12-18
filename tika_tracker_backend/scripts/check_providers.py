"""Checks that every AI provider in .env answers: Gemini (answer + fast model), embeddings, OpenRouter fallback,
local Ollama (card-header names) and Tesseract. Run: .venv/bin/python -m scripts.check_providers
Prints model names and OK/FAIL only, never keys."""
import shutil
import subprocess

import httpx

from app.config import get_settings
from app.rag.embed import embed
from app.services import llm


def check(label, fn):
    try:
        print(f"OK    {label}: {fn()}")
    except Exception as e:  # noqa: BLE001
        print(f"FAIL  {label}: {type(e).__name__} {str(e)[:120]}")


def main() -> None:
    s = get_settings()
    check(f"Gemini {s.gemini_answer_model}", lambda: llm.generate("Reply OK.").text.strip()[:20])
    check(f"Gemini {s.gemini_fast_model}", lambda: llm.generate("Reply OK.", fast=True).text.strip()[:20])
    check("Embeddings gemini-embedding-001", lambda: f"{len(embed(['test'], 'RETRIEVAL_QUERY')[0])} dims")
    check(f"OpenRouter {s.openrouter_model}", lambda: llm._openrouter("Reply OK.", [], False, 0.0)[:20])
    check(f"Ollama {s.ollama_vision_model}", lambda: "pulled" if s.ollama_vision_model in httpx.get(f"{s.ollama_url}/api/tags", timeout=5).text else "model not pulled")
    check("Tesseract ben+eng", lambda: (shutil.which("tesseract") and
          " ".join(l for l in subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split() if l in ("ben", "eng"))) or "not installed")


if __name__ == "__main__":
    main()
