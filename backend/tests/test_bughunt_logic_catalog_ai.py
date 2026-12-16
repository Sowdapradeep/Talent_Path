"""Bug hunt (business logic): AI-created stacks must be usable right away, and topic ids must be unique."""
import json

import pytest

from app.ai.llm import FakeLLM, get_llm, set_llm
from app.core import catalog, catalog_ai
from app.core import knowledge_graph as kg
from app.core.profiling import goal_requirements
from app.db.models import LearningGoal, User

STUDENT = "student@demo.talentpath.dev"


def _topics(names):
    return [{"name": n, "notes": f"Key idea of {n}.", "why": f"Why {n}.", "difficulty": 1, "hours": 2, "quiz": []}
            for n in names]


class Model(FakeLLM):
    def __init__(self, names):
        self.names = names

    def catalog_json(self, system, prompt):
        return json.dumps({"name": "Svelte", "category": "Framework", "description": "UI.",
                           "topics": _topics(self.names)})


@pytest.fixture
def use_model():
    old = get_llm()
    yield lambda names: set_llm(Model(names))
    set_llm(old)


def test_new_stack_is_in_the_knowledge_graph_at_once(client, db, as_user, use_model):
    use_model([f"Svelte topic {i}" for i in range(6)])
    headers = as_user(STUDENT)
    kg.graph(db)  # the graph is already built and cached (any earlier request does this)
    out = client.post("/api/catalog/requests", json={"kind": "technology", "wish": "Svelte"}, headers=headers).json()
    tid = out["id"]
    user = db.query(User).filter(User.email == STUDENT).one()
    goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=[tid])
    db.add(goal)
    db.flush()
    _, concepts = goal_requirements(db, goal)
    assert len(concepts) == 6  # was empty: the cached graph did not know the new technology


def test_topic_names_with_the_same_slug_get_distinct_ids(db, use_model):
    use_model(["Arrays & Lists", "Arrays / Lists", "Loops", "Functions", "Classes"])
    user = db.query(User).filter(User.email == STUDENT).one()
    out = catalog_ai.create(db, user, "technology", "Svelte")  # was an IntegrityError (duplicate concept id)
    assert out["created"] and out["topics"] == 5
    ids = [c.id for c in catalog.concepts_of(db, out["id"])]
    assert len(set(ids)) == 5
