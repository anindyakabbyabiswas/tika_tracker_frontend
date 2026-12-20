"""External AI providers (SRS 6.4). Gemini first; on a rate limit (429), a 5xx or a timeout, the same request goes to
OpenRouter (`google/gemma-4-31b-it:free`, OpenAI-compatible API). Model names come from settings, never from code.

Callers must never pass NID, BRN, phone numbers or full names here (NFR-PRV-02); the card reader sends only the
cropped dose table, and the assistant sends questions and reviewed source text.
"""
from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass

import httpx

from app.config import get_settings

log = logging.getLogger("tika.llm")
CHAT_PATH = "/chat/completions"
TIMEOUT = 20.0   # seconds per provider call: Gemini sometimes stalls for minutes, so a scan must fall through quickly


class ProviderUnavailable(Exception):
    """No provider is configured, or every provider failed. Callers switch to their offline fallback."""


@dataclass(frozen=True)
class Image:
    data: bytes
    mime: str


@dataclass(frozen=True)
class LlmResult:
    text: str
    provider: str  # "gemini" | "openrouter"
    model: str


def _gemini(prompt: str, model: str, images: list[Image], json_out: bool, temperature: float) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=get_settings().gemini_api_key, http_options=types.HttpOptions(timeout=int(TIMEOUT * 1000), retry_options=types.HttpRetryOptions(attempts=1)))
    parts = [types.Part.from_bytes(data=i.data, mime_type=i.mime) for i in images] + [prompt]
    cfg = types.GenerateContentConfig(temperature=temperature,
                                      response_mime_type="application/json" if json_out else None)
    resp = client.models.generate_content(model=model, contents=parts, config=cfg)
    return resp.text or ""


def _openrouter(prompt: str, images: list[Image], json_out: bool, temperature: float) -> str:
    s = get_settings()
    content: list[dict] = [{"type": "text", "text": prompt}]
    content += [{"type": "image_url", "image_url": {"url": f"data:{i.mime};base64,{base64.b64encode(i.data).decode()}"}}
                for i in images]
    body: dict = {"model": s.openrouter_model, "messages": [{"role": "user", "content": content}], "temperature": temperature}
    if json_out:
        body["response_format"] = {"type": "json_object"}
    r = httpx.post(s.openrouter_base_url.rstrip("/") + CHAT_PATH, json=body, timeout=TIMEOUT,
                   headers={"Authorization": f"Bearer {s.openrouter_api_key}", "X-Title": "Tika Tracker demo"})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"] or ""


def _retryable(e: Exception) -> bool:
    code = getattr(e, "code", None) or getattr(getattr(e, "response", None), "status_code", None)
    return code is None or code == 429 or (isinstance(code, int) and code >= 500)


def generate(prompt: str, *, fast: bool = False, images: list[Image] | None = None, json_out: bool = False,
             temperature: float = 0.0) -> LlmResult:
    """One completion. `fast` picks the flash-lite model (query rewriting, re-ranking)."""
    s = get_settings()
    images = images or []
    model = s.gemini_fast_model if fast else s.gemini_answer_model
    if s.gemini_api_key:
        try:
            return LlmResult(_gemini(prompt, model, images, json_out, temperature), "gemini", model)
        except Exception as e:  # noqa: BLE001 - provider SDKs raise many types; decide by status code
            log.warning("gemini failed (%s); %s", type(e).__name__, "trying OpenRouter" if _retryable(e) else "not retrying")
            if _retryable(e) and model != s.gemini_fast_model:
                # The lighter Gemini model is usually up when the main one is overloaded. Photo rows are still checked by
                # the user, and answers still pass the citation and dose/diagnosis checks in app/rag.
                try:
                    return LlmResult(_gemini(prompt, s.gemini_fast_model, images, json_out, temperature), "gemini", s.gemini_fast_model)
                except Exception as e2:  # noqa: BLE001
                    log.warning("gemini %s failed too (%s)", s.gemini_fast_model, type(e2).__name__)
                    e = e2
            if not _retryable(e) and not s.openrouter_api_key:
                raise ProviderUnavailable(type(e).__name__) from e
    if s.openrouter_api_key:
        try:
            return LlmResult(_openrouter(prompt, images, json_out, temperature), "openrouter", s.openrouter_model)
        except Exception as e:  # noqa: BLE001
            log.warning("openrouter failed (%s)", type(e).__name__)
            raise ProviderUnavailable(type(e).__name__) from e
    raise ProviderUnavailable("no provider configured")


def parse_json(text: str) -> dict:
    """Models sometimes wrap JSON in a code fence; take the outermost object."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in model output")
    return json.loads(text[start:end + 1])
