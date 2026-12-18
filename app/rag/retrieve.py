"""Hybrid retrieval (SRS 4.3 step 3): top 20 by vector similarity + top 20 by keyword (`simple` full-text config,
so Bangla words match as typed), merged with reciprocal rank fusion. If embeddings are unavailable it falls back to
keyword search alone."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.rag.embed import embed
from app.services.llm import ProviderUnavailable

K = 20
RRF_K = 60


@dataclass
class Hit:
    chunk_id: str
    document_id: str
    title: str
    publisher: str | None
    url: str | None
    version_date: str | None
    heading: str | None
    text: str
    score: float


_COLS = """c.id::text, c.document_id, d.title, d.publisher, d.url, d.version_date::text, c.heading, c.text"""


def _vector(db: Session, query: str) -> list[tuple]:
    vec = embed([query], "RETRIEVAL_QUERY")[0]
    return db.execute(text(f"""select {_COLS} from tika.kb_chunk c join tika.kb_document d on d.id = c.document_id
        where c.active and c.embedding is not null order by c.embedding <=> cast(:v as extensions.vector) limit :k"""),
        {"v": str(vec), "k": K}).all()


def _keyword(db: Session, queries: list[str]) -> list[tuple]:
    """Any word of either query may match (OR), ranked by ts_rank; words are quoted so punctuation is safe."""
    return db.execute(text(f"""with q as (
          select to_tsquery('simple', string_agg(quote_literal(lexeme), ' | ')) as tq
          from unnest(to_tsvector('simple', :q)))
        select {_COLS} from tika.kb_chunk c join tika.kb_document d on d.id = c.document_id, q
        where q.tq is not null and c.active and c.tsv @@ q.tq
        order by ts_rank(c.tsv, q.tq) desc limit :k"""), {"q": " ".join(queries), "k": K}).all()


def hybrid(db: Session, queries: list[str]) -> tuple[list[Hit], bool]:
    """Returns (fused hits, whether vector search was used). `queries`: the Bangla and English search queries."""
    lists: list[list[tuple]] = []
    used_vector = False
    try:
        lists.append(_vector(db, " / ".join(q for q in queries if q)))
        used_vector = True
    except ProviderUnavailable:
        pass
    lists.append(_keyword(db, [q for q in queries if q]))
    fused: dict[str, tuple[float, tuple]] = {}
    for rows in lists:
        for rank, row in enumerate(rows):
            score = fused.get(row[0], (0.0, row))[0] + 1.0 / (RRF_K + rank + 1)
            fused[row[0]] = (score, row)
    ordered = sorted(fused.values(), key=lambda x: -x[0])[:K]
    return [Hit(*row, score=score) for score, row in ordered], used_vector
