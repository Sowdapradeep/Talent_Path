"""Load test finding: a burst of requests larger than the connection pool hung every request until the pool timeout.

Each request's sign-in check took a connection in one worker thread, then waited for another thread to run the
endpoint, while the other threads were all waiting for a connection. The gate lets only as many requests use the
database at once as the pool can serve; the rest wait without holding a thread."""
import asyncio
import time

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ai.llm import FakeLLM
from app.core import knowledge_graph
from app.core.code_runner import LocalRunner
from app.db.session import create_schema
from app.main import create_app, db_gate_size
from app.seed import DEMO_PASSWORD


def _small_pool_app(tmp_path):
    knowledge_graph.reset_cache()
    engine = create_engine(f"sqlite:///{tmp_path / 'gate.db'}", connect_args={"check_same_thread": False},
                           pool_size=2, max_overflow=1, pool_timeout=5)
    create_schema(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return create_app(factory, llm=FakeLLM(), runner_factory=LocalRunner, seed_demo=True), engine


def test_gate_size_follows_the_pool(tmp_path, monkeypatch):
    app, engine = _small_pool_app(tmp_path)
    assert db_gate_size(app.state.session_factory) == 1  # 2 + 1 - 2 kept for background work
    monkeypatch.setenv("TALENTPATH_DB_CONCURRENCY", "4")
    assert db_gate_size(app.state.session_factory) == 4
    engine.dispose()


def test_a_burst_bigger_than_the_pool_is_served_not_hung(tmp_path):
    app, engine = _small_pool_app(tmp_path)

    async def burst():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=60) as c:
            r = await c.post("/api/auth/login", json={"email": "student@demo.talentpath.dev", "password": DEMO_PASSWORD})
            headers = {"Authorization": f"Bearer {r.json()['token']}"}
            started = time.perf_counter()
            results = await asyncio.gather(*(c.get("/api/me", headers=headers) for _ in range(60)))
            return [x.status_code for x in results], time.perf_counter() - started

    codes, seconds = asyncio.run(burst())
    engine.dispose()
    assert codes == [200] * 60
    assert seconds < 5  # the pool timeout: a hung burst would take at least this long and then fail
