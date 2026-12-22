from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.ai.llm import FakeLLM
from app.core import knowledge_graph
from app.core.code_runner import LocalRunner
from app.db.session import create_schema, make_engine
from app.main import create_app
from app.seed import DEMO_PASSWORD


# Tests run on in-memory SQLite; CI also runs them on PostgreSQL (the production database) by setting
# TALENTPATH_TEST_DATABASE_URL. Each test then starts from an empty schema.
TEST_DB = os.getenv("TALENTPATH_TEST_DATABASE_URL", "")


EXERCISM_FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "exercism")


@pytest.fixture(autouse=True)
def exercism_offline():
    """Assessment problems come from saved Exercism files (MIT licensed), never the internet, in every test."""
    from app.core import exercism
    exercism.use_source(exercism.FolderSource(EXERCISM_FIXTURES))
    exercism.seed(0)
    yield
    exercism.use_source(None)
    exercism.seed(None)


@pytest.fixture
def session_factory():
    knowledge_graph.reset_cache()
    engine = make_engine(TEST_DB or "sqlite://")
    if TEST_DB:
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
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


def reach_assessment(client: TestClient, headers: dict, tech: str = "python") -> None:
    """An assessment opens only after the roadmap's topics and checkpoints for it are done. Tests about the assessment
    itself start from that point."""
    from sqlalchemy import select

    from app.db.models import User
    from app.seed import ready_for_assessment
    email = client.get("/api/me", headers=headers).json()["email"]
    with client.app.state.session_factory() as db:
        ready_for_assessment(db, db.scalar(select(User).where(User.email == email)), tech)
        db.commit()
