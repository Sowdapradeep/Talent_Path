from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.ai.llm import FakeLLM
from app.core import knowledge_graph
from app.core.code_runner import LocalRunner
from app.db.session import create_schema, make_engine
from app.main import create_app
from app.seed import DEMO_PASSWORD


@pytest.fixture
def session_factory():
    knowledge_graph.reset_cache()
    engine = make_engine("sqlite://")
    create_schema(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def app(session_factory):
    return create_app(session_factory, llm=FakeLLM(), runner_factory=LocalRunner, seed_demo=True)


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def db(app):
    with app.state.session_factory() as s:
        yield s


def login(client: TestClient, email: str) -> dict:
    r = client.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def as_user(client):
    return lambda email: login(client, email)
