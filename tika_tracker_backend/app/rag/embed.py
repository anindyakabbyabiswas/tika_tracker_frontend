"""gemini-embedding-001 at 1536 dimensions (SRS 6.4). Vectors below the model's full size are not unit length,
so they are normalised here; pgvector's cosine distance then ranks them correctly."""
from __future__ import annotations

import math

from app.config import get_settings
from app.services.llm import ProviderUnavailable

BATCH = 50


def embed(texts: list[str], task: str) -> list[list[float]]:
    """task: RETRIEVAL_DOCUMENT for chunks, RETRIEVAL_QUERY for questions. Raises ProviderUnavailable."""
    s = get_settings()
    if not s.gemini_api_key:
        raise ProviderUnavailable("no embedding provider configured")
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=s.gemini_api_key)
    out: list[list[float]] = []
    try:
        for i in range(0, len(texts), BATCH):
            resp = client.models.embed_content(
                model=s.gemini_embed_model, contents=texts[i:i + BATCH],
                config=types.EmbedContentConfig(task_type=task, output_dimensionality=s.embed_dim))
            out += [_unit(e.values) for e in resp.embeddings]
    except Exception as e:  # noqa: BLE001 - SDK raises many types; the caller falls back to keyword search
        raise ProviderUnavailable(type(e).__name__) from e
    return out


def _unit(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]
