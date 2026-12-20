"""Load reviewed sources into the knowledge base (SRS 4.3 "Ingestion").

    .venv/bin/python -m app.rag.ingest            # kb/sources.yaml -> tika.kb_document / tika.kb_chunk

- Each document in kb/sources.yaml needs a `reviewer`; unreviewed documents are skipped (SRS: reviewed by a doctor).
- Formats: .md / .txt / .html. Convert PDFs to text first (keep the headings).
- Chunks of about 400 tokens (~300 words) with ~60 tokens overlap, never across a heading.
- A changed document retires its old chunks (active=false), never deletes them. Chunks whose embedding failed are
  kept for keyword search and embedded on the next run.
"""
from __future__ import annotations

import hashlib
from datetime import date
import html
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import KbChunk, KbDocument
from app.rag.embed import embed
from app.services.llm import ProviderUnavailable

log = logging.getLogger("tika.ingest")
KB = Path(__file__).resolve().parents[2] / "kb"
WORDS, OVERLAP = 300, 45


@dataclass
class Section:
    heading: str | None
    text: str


def read_text(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".html", ".htm"):
        raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
        raw = re.sub(r"<h[1-6][^>]*>", "\n# ", raw, flags=re.I)
        raw = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return raw


def sections(text: str) -> list[Section]:
    out: list[Section] = []
    heading, buf = None, []
    for line in text.splitlines():
        m = re.match(r"^\s*#{1,6}\s+(.*)", line)
        if m:
            if " ".join(buf).strip():
                out.append(Section(heading, " ".join(buf)))
            heading, buf = m.group(1).strip(), []
        else:
            buf.append(line.strip())
    if " ".join(buf).strip():
        out.append(Section(heading, " ".join(buf)))
    return out


def chunks(text: str) -> list[Section]:
    out = []
    for sec in sections(text):
        words = sec.text.split()
        step = WORDS - OVERLAP
        for i in range(0, max(len(words), 1), step):
            piece = " ".join(words[i:i + WORDS])
            if piece:
                out.append(Section(sec.heading, piece))
            if i + WORDS >= len(words):
                break
    return out


def review_of(d: dict) -> tuple[str, bool]:
    """(text stored as the reviewer, demo_only). `reviewer` is a plain string (a doctor who checked the file) or a block
    with name and registration. A block marked demo_only or `approval: false` is fictional test data: it is stored with
    a "DEMO ONLY" label and is served only when DEMO_MODE=true, never as if a doctor had approved it."""
    r = d.get("reviewer")
    if isinstance(r, dict):
        who = ", ".join(str(x) for x in (r.get("name"), r.get("registration_number")) if x)
        demo = r.get("review_status") == "demo_only" or r.get("approval") is False
        return (f"DEMO ONLY, not a real review: {who}" if demo and who else who), demo
    return (str(r or "").strip()), False


def served(d: dict) -> bool:
    text, demo = review_of(d)
    return bool(text) and (not demo or get_settings().demo_mode)


def ingest(db: Session, kb: Path = KB) -> dict:
    meta = yaml.safe_load((kb / "sources.yaml").read_text(encoding="utf-8")) or {}
    stats = {"retired": 0, "documents": 0, "skipped_unreviewed": 0, "unchanged": 0, "chunks": 0, "embedded": 0}
    for d in meta.get("documents") or []:
        if not served(d):
            log.warning("skip %s: no reviewer, or a demo-only review outside DEMO_MODE", d.get("id"))
            stats["skipped_unreviewed"] += 1
            continue
        path = kb / d["file"]
        if not path.exists() and (kb.parent / d["file"]).exists():   # entries may be written relative to the backend folder
            path = kb.parent / d["file"]
        body = read_text(path)
        checksum = hashlib.sha256((body + repr(sorted(d.items()))).encode()).hexdigest()
        doc = db.get(KbDocument, d["id"])
        if doc is not None and doc.checksum == checksum:
            stats["unchanged"] += 1
            continue
        if doc is None:
            doc = KbDocument(id=d["id"], checksum=checksum, title=d["title"], language=d.get("language", "en"))
            db.add(doc)
        doc.title, doc.url, doc.publisher = d["title"], d.get("url"), d.get("publisher")
        vd = d.get("version_date")
        doc.language, doc.version_date, doc.reviewer, doc.checksum = d.get("language", "en"), date.fromisoformat(vd) if isinstance(vd, str) else vd, review_of(d)[0], checksum
        db.flush()
        db.execute(update(KbChunk).where(KbChunk.document_id == doc.id).values(active=False))
        for c in chunks(body):
            db.add(KbChunk(document_id=doc.id, heading=c.heading, text=c.text, active=True))
            stats["chunks"] += 1
        stats["documents"] += 1
    # Documents no longer listed, or listed without a reviewer, stop being served.
    reviewed = [d["id"] for d in meta.get("documents") or [] if served(d)]
    stats["retired"] = db.execute(update(KbChunk).where(KbChunk.active, KbChunk.document_id.not_in(reviewed))
                                  .values(active=False)).rowcount
    db.flush()
    missing = db.scalars(select(KbChunk).where(KbChunk.active, KbChunk.embedding.is_(None))).all()
    if missing:
        try:
            vecs = embed([f"{c.heading or ''}\n{c.text}" for c in missing], "RETRIEVAL_DOCUMENT")
            for c, v in zip(missing, vecs):
                c.embedding = v
            stats["embedded"] = len(missing)
        except ProviderUnavailable as e:
            log.warning("embeddings unavailable (%s): chunks kept for keyword search; run again later", e)
    db.commit()
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as s:
        print(ingest(s, Path(sys.argv[1]) if len(sys.argv) > 1 else KB))
