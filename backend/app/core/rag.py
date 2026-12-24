"""C25 Content retrieval for the tutor (RAG).

Hybrid retrieval over curated concept notes and item explanations:
- keyword ranking (BM25-style), and
- embedding ranking (cosine similarity), with embeddings from an `Embedder`:
  production uses a Text Embeddings Inference server running BAAI/bge-m3 (EMBEDDINGS_URL);
  development and tests use a deterministic hashing embedder (no model download).
The two rankings are merged by reciprocal rank fusion. Embeddings are stored in the
`content_chunk` table and recomputed only for content whose text or embedder changed.
If the embedding service fails, retrieval continues with the keyword ranking alone."""
from __future__ import annotations

import hashlib
import logging
import math
import re
from collections import Counter
from typing import Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core import catalog
from app.db.models import Concept, ContentChunk, utcnow

log = logging.getLogger(__name__)

_TOKEN = re.compile(r"[a-z0-9_]+")
_STOP = {"the", "a", "an", "is", "of", "to", "and", "in", "it", "how", "what", "why", "do", "i", "my", "with", "for", "on"}
RRF_K = 60  # reciprocal rank fusion constant (Cormack et al., 2009)
CONCEPT_BOOST = 0.02  # keeps the learner's current concept first when it is relevant at all


def _tokens(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


# ---------- embedders ----------

class Embedder(Protocol):
    """What a text embedder must do: turn texts into vectors, with the minimum similarity that counts as a match."""
    name: str
    min_similarity: float  # below this cosine similarity a chunk is noise, not context

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per text."""
        ...


class HashingEmbedder:
    """Deterministic feature-hashing embedder (words and character trigrams). Not semantic like
    BGE-M3, but it exercises the whole vector pipeline in development and tests."""

    min_similarity = 0.3  # measured on the curated corpus: unrelated chunks score about 0.1-0.25

    def __init__(self, dim: int = 512) -> None:
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _vector(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        words = _tokens(text)
        grams = [w[i:i + 3] for w in words for i in range(max(1, len(w) - 2))]
        for feature, weight in [(w, 1.0) for w in words] + [(g, 0.5) for g in grams]:
            h = int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=8).digest(), "big")
            v[h % self.dim] += weight if (h >> 63) == 0 else -weight
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return a feature-hashing vector per text (words and character trigrams)."""
        return [self._vector(t) for t in texts]


class HttpEmbedder:
    """Text Embeddings Inference (TEI) `/embed` API, serving BAAI/bge-m3 in production."""

    min_similarity = 0.4  # starting value for bge-m3; tune on real tutor queries

    def __init__(self, base_url: str, client: httpx.Client | None = None, batch: int = 32) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=30)
        self.batch = batch
        self.name = f"tei:{self.base_url}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return vectors from the Text Embeddings Inference service, sending the texts in batches."""
        out: list[list[float]] = []
        for i in range(0, len(texts), self.batch):
            part = texts[i:i + self.batch]
            r = self.client.post(f"{self.base_url}/embed", json={"inputs": part, "normalize": True})
            r.raise_for_status()
            vectors = r.json()
            if len(vectors) != len(part):
                raise ValueError("embedding service returned the wrong number of vectors")
            out += vectors
        return out


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    """Return the text embedder used for tutor search: an HTTP service if configured, otherwise a local hashing
    embedder.
    """
    global _embedder
    if _embedder is None:
        _embedder = HttpEmbedder(settings.embeddings_url) if settings.embeddings_url else HashingEmbedder()
    return _embedder


def set_embedder(embedder: Embedder | None) -> None:
    """Replace the embedder (used by tests)."""
    global _embedder
    _embedder = embedder


# ---------- corpus and index ----------

def _documents(db: Session) -> list[dict]:
    docs = [{"source": f"concept:{c.id}", "concept_id": c.id, "text": f"{c.name}. {c.notes}"}
            for c in db.scalars(select(Concept))]
    docs += [{"source": f"question:{q['id']}", "concept_id": q["concept"], "text": q["explanation"]}
             for q in catalog.questions()]
    return docs


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def sync_index(db: Session, embedder: Embedder, docs: list[dict] | None = None) -> int:
    """Embed new or changed content and drop content that no longer exists. Returns how many
    chunks were (re-)embedded. Flushes; the caller commits."""
    docs = docs if docs is not None else _documents(db)
    stored = {c.source: c for c in db.scalars(select(ContentChunk))}
    stale = [d for d in docs if (c := stored.get(d["source"])) is None
             or c.text_hash != _hash(d["text"]) or c.embedder != embedder.name]
    if stale:
        vectors = embedder.embed([d["text"] for d in stale])
        for d, vec in zip(stale, vectors):
            c = stored.get(d["source"]) or ContentChunk(source=d["source"])
            c.concept_id, c.text, c.text_hash = d["concept_id"], d["text"], _hash(d["text"])
            c.embedder, c.embedding, c.updated_at = embedder.name, list(vec), utcnow()
            db.add(c)
    live = {d["source"] for d in docs}
    for source, c in stored.items():
        if source not in live:
            db.delete(c)
    db.flush()
    return len(stale)


# ---------- retrieval ----------

def _keyword_scores(docs: list[dict], query: str) -> dict[str, float]:
    q = _tokens(query)
    n = len(docs)
    df = Counter(t for d in docs for t in set(_tokens(d["text"])))
    scores = {}
    for d in docs:
        tf = Counter(_tokens(d["text"]))
        s = sum(tf[t] * math.log(1 + n / (1 + df[t])) for t in q)
        if s > 0:
            scores[d["source"]] = s
    return scores


def _vector_scores(db: Session, embedder: Embedder, docs: list[dict], query: str) -> dict[str, float]:
    with db.begin_nested():  # a failed index update must not break the caller's transaction
        sync_index(db, embedder, docs)
    qv = embedder.embed([query])[0]
    out = {}
    for c in db.scalars(select(ContentChunk).where(ContentChunk.embedder == embedder.name)):
        sim = sum(a * b for a, b in zip(qv, c.embedding))
        if sim >= getattr(embedder, "min_similarity", 0.0):
            out[c.source] = sim
    return out


def _ranks(scores: dict[str, float]) -> dict[str, int]:
    return {src: i + 1 for i, (src, _) in enumerate(sorted(scores.items(), key=lambda kv: (-kv[1], kv[0])))}


def retrieve(db: Session, query: str, concept_id: str | None = None, k: int = 3,
             embedder: Embedder | None = None, within: set[str] | None = None) -> list[dict]:
    """Hybrid keyword + embedding search. `within` limits the search to these concepts, so a topic is
    grounded in its own technology and prerequisites (a shared word like "types" must not pull in an
    unrelated stack)."""
    docs = [d for d in _documents(db) if within is None or d["concept_id"] in within]
    if not docs:
        return []
    by_source = {d["source"]: d for d in docs}
    keyword = _keyword_scores(docs, query)
    try:
        vector = _vector_scores(db, embedder or get_embedder(), docs, query)
    except Exception as exc:  # the tutor must keep working without the embedding service
        log.warning("Embedding retrieval unavailable, using keyword ranking only: %s", exc)
        vector = {}
    fused: dict[str, float] = {}
    for ranking in (_ranks(keyword), _ranks(vector)):
        for src, rank in ranking.items():
            fused[src] = fused.get(src, 0.0) + 1.0 / (RRF_K + rank)
    if concept_id:
        for src in fused:
            if by_source[src]["concept_id"] == concept_id:
                fused[src] += CONCEPT_BOOST
    best = sorted(fused.items(), key=lambda kv: (-kv[1], kv[0]))[:k]
    return [{**by_source[src], "score": round(s, 4),
             "matched_by": [m for m, sc in (("keyword", keyword), ("embedding", vector)) if src in sc]}
            for src, s in best]
