"""C25 hybrid retrieval: keyword + embeddings (reciprocal rank fusion), incremental index, fallbacks."""
import httpx
from sqlalchemy import func, select

from app.core import rag
from app.db.models import ContentChunk


class CountingEmbedder(rag.HashingEmbedder):
    def __init__(self):
        super().__init__()
        self.name = "counting-512"  # a different embedder than the one used at startup
        self.embedded = 0

    def embed(self, texts):
        self.embedded += len(texts)
        return super().embed(texts)


class BrokenEmbedder:
    name = "broken"

    def embed(self, texts):
        raise httpx.ConnectError("embedding service down")


def test_index_is_built_at_startup_and_only_changes_are_re_embedded(db):
    total = db.scalar(select(func.count(ContentChunk.id)))
    assert total > 20  # create_app indexed the curated content
    e = CountingEmbedder()
    assert rag.sync_index(db, e) == total  # new embedder: everything is embedded once
    assert rag.sync_index(db, e) == 0  # nothing changed: nothing is re-embedded
    chunk = db.scalar(select(ContentChunk).where(ContentChunk.source == "concept:python.dicts"))
    chunk.text_hash = "stale"
    assert rag.sync_index(db, e) == 1


def test_hashing_vectors_are_normalized_and_similar_text_is_closer():
    e = rag.HashingEmbedder()
    a, b, c = e.embed(["dictionary keys and values", "a dictionary maps keys to values", "recursion base case"])
    dot = lambda x, y: sum(p * q for p, q in zip(x, y))  # noqa: E731
    assert abs(dot(a, a) - 1.0) < 1e-9
    assert dot(a, b) > dot(a, c)


def test_hybrid_retrieval_finds_the_concept_and_reports_both_signals(db):
    hits = rag.retrieve(db, "dict key missing KeyError", k=3)
    assert [h["concept_id"] for h in hits[:2]] == ["python.dicts", "python.dicts"]
    assert all(set(h["matched_by"]) == {"keyword", "embedding"} for h in hits[:2])
    # weak, unrelated matches are dropped: no context is better than noise in the tutor prompt
    assert rag.retrieve(db, "dictionary", k=3) == []


def test_current_concept_is_preferred_when_relevant(db):
    hits = rag.retrieve(db, "slice index of a list", concept_id="python.lists", k=3)
    assert hits[0]["concept_id"] == "python.lists"


def test_embedding_outage_falls_back_to_keywords_and_keeps_the_session_usable(db):
    hits = rag.retrieve(db, "dictionary keys", k=3, embedder=BrokenEmbedder())
    assert hits and all(h["matched_by"] == ["keyword"] for h in hits)
    assert db.scalar(select(func.count(ContentChunk.id))) > 0  # session still works


def test_tei_embedder_batches_requests():
    calls = []

    def handler(request):
        inputs = __import__("json").loads(request.content)["inputs"]
        calls.append(len(inputs))
        assert request.url.path == "/embed"
        return httpx.Response(200, json=[[1.0, 0.0]] * len(inputs))

    e = rag.HttpEmbedder("http://tei:80/", client=httpx.Client(transport=httpx.MockTransport(handler)), batch=2)
    assert len(e.embed(["a", "b", "c"])) == 3 and calls == [2, 1]
