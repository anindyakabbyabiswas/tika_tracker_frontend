"""Provider fallback order for photo reads (card scan, UC-2): main Gemini model -> lighter Gemini model -> OpenRouter -> sample.
A stalled provider must never hold a scan for minutes (each call is bounded by llm.TIMEOUT, SDK retries are off)."""
import pytest

from app.services import llm
from app.services.llm import Image, ProviderUnavailable

IMG = [Image(b"x", "image/png")]


class _Settings:
    gemini_api_key = "k"
    openrouter_api_key = "o"
    gemini_answer_model = "main"
    gemini_fast_model = "lite"
    openrouter_model = "or"


@pytest.fixture
def calls(monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "get_settings", lambda: _Settings())
    return seen


def _gemini(seen, failing):
    def f(prompt, model, images, json_out, temperature):
        seen.append(model)
        if model in failing:
            raise TimeoutError("stalled")
        return "ok"
    return f


def test_photo_falls_back_to_the_lighter_gemini_model(monkeypatch, calls):
    monkeypatch.setattr(llm, "_gemini", _gemini(calls, {"main"}))
    r = llm.generate("p", images=IMG)
    assert (r.provider, r.model) == ("gemini", "lite") and calls == ["main", "lite"]


def test_text_answers_also_fall_back_to_the_lighter_model(monkeypatch, calls):
    monkeypatch.setattr(llm, "_gemini", _gemini(calls, {"main"}))
    r = llm.generate("p")
    assert (r.provider, r.model) == ("gemini", "lite") and calls == ["main", "lite"]


def test_the_fast_model_itself_goes_straight_to_openrouter(monkeypatch, calls):
    monkeypatch.setattr(llm, "_gemini", _gemini(calls, {"lite"}))
    monkeypatch.setattr(llm, "_openrouter", lambda *a: "from-openrouter")
    r = llm.generate("p", fast=True)
    assert r.provider == "openrouter" and calls == ["lite"]


def test_both_gemini_models_down_goes_to_openrouter_then_gives_up(monkeypatch, calls):
    monkeypatch.setattr(llm, "_gemini", _gemini(calls, {"main", "lite"}))
    monkeypatch.setattr(llm, "_openrouter", lambda *a: "from-openrouter")
    assert llm.generate("p", images=IMG).provider == "openrouter"

    def boom(*a):
        raise RuntimeError("429")
    monkeypatch.setattr(llm, "_openrouter", boom)
    with pytest.raises(ProviderUnavailable):
        llm.generate("p", images=IMG)


def test_timeouts_are_bounded():
    assert llm.TIMEOUT <= 30
