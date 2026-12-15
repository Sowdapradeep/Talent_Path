"""AI-created technology stacks and career roles: the creator gets it at once, others after admin review."""
import json

import pytest

from app.ai.llm import FakeLLM, get_llm, set_llm
from app.core import accounts, catalog

STUDENT, OTHER = "student@demo.talentpath.dev", "associate@demo.talentpath.dev"


def _topic(i: int) -> dict:
    return {"name": f"Svelte topic {i}", "notes": f"Key idea number {i} explained in plain words.",
            "why": f"Topic {i} solves problem {i}.", "difficulty": 1 + i // 3, "hours": 2,
            "quiz": [{"prompt": f"Question {i}.{k}?", "options": ["alpha", "beta", "gamma", "delta"], "answer": k % 4,
                      "explanation": "Because."} for k in range(3)]
            + [{"prompt": "Broken", "options": ["same", "same", "x", "y"], "answer": 0}]}  # dropped: repeated option


class Model(FakeLLM):
    """Predictable stand-in for the AI model (test seam 2)."""
    def __init__(self):
        self.calls: list[str] = []

    def catalog_json(self, system: str, prompt: str) -> str | None:
        self.calls.append(prompt)
        if "wants to become" in prompt:
            return json.dumps({"name": "Frontend Engineer (Svelte)", "description": "Builds Svelte web apps.",
                               "technologies": [{"name": "JavaScript", "level": 3}, {"name": "HTML & CSS", "level": 2},
                                                {"name": "Git", "level": 2}, {"name": "Svelte", "level": 3}]})
        if "Cobol cooking" in prompt:
            return json.dumps({"reject": "not a software technology"})
        return "Here it is:\n" + json.dumps({"name": "Svelte", "category": "Framework",
                                             "description": "A compiler-based UI framework.",
                                             "topics": [_topic(i) for i in range(7)]})


@pytest.fixture
def model():
    old = get_llm()
    m = Model()
    set_llm(m)
    yield m
    set_llm(old)


def _admin(client, db):
    raw = accounts.bootstrap_admin(db, "catalog@virtusa.example")
    db.commit()
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Catalog Admin", "password": "admin-pass-1",
                                                               "consent": True})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _tech_ids(client, headers):
    return {t["id"]: t for t in client.get("/api/catalog", headers=headers).json()["technologies"]}


def test_listed_item_is_used_without_the_model(client, as_user, model):
    r = client.post("/api/catalog/requests", json={"kind": "technology", "wish": "python"},
                    headers=as_user(STUDENT))
    assert r.status_code == 200 and r.json() == {**r.json(), "id": "python", "created": False, "status": "listed"}
    assert model.calls == []


def test_creator_uses_new_stack_at_once_others_after_approval(client, db, as_user, model):
    me, other = as_user(STUDENT), as_user(OTHER)
    r = client.post("/api/catalog/requests", json={"kind": "technology", "wish": "Svelte"}, headers=me)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["created"] and out["status"] == "pending" and out["topics"] == 7 and out["id"].startswith("ai-")
    tid = out["id"]

    # topics in learning order, with why-texts and checked quiz questions
    topics = catalog.concepts_of(db, tid)
    assert len(topics) == 7 and all(c.notes for c in topics)
    first = topics[0].id
    assert catalog.why(first) == "Topic 0 solves problem 0."
    quiz = catalog.questions_for(first)
    assert len(quiz) == 3 and all(len(set(q["options"])) == 4 for q in quiz)
    assert catalog.question(quiz[0]["id"])["prompt"] == "Question 0.0?"

    # visible and usable for the creator, marked as AI-created; hidden from everyone else
    assert _tech_ids(client, me)[tid]["ai"] == "pending"
    assert tid not in _tech_ids(client, other) and tid not in _tech_ids(client, None)
    assert client.post("/api/goals", json={"entry_option": "technology", "technology_ids": [tid]},
                       headers=other).status_code == 404
    assert client.post("/api/goals", json={"entry_option": "technology", "technology_ids": [tid]},
                       headers=me).status_code in (200, 201)

    # asking for the same thing again reuses it (no second model call), and shares it with the new asker
    calls = len(model.calls)
    again = client.post("/api/catalog/requests", json={"kind": "technology", "wish": "svelte"}, headers=other).json()
    assert again["id"] == tid and not again["created"] and len(model.calls) == calls
    assert tid in _tech_ids(client, other)

    # only administrators review; approval makes it visible to everyone
    assert client.get("/api/catalog/requests", headers=me).status_code == 403
    admin = _admin(client, db)
    pending = client.get("/api/catalog/requests?status=pending", headers=admin).json()
    item = next(p for p in pending if p["ref_id"] == tid)
    assert len(item["topics"]) == 7 and {u["name"] for u in item["requested_by"]} >= {"Asha (synthetic student)"}
    assert client.post(f"/api/catalog/requests/{tid}/review", json={"approve": True}, headers=admin).json()["status"] \
        == "approved"
    third = as_user("associate2@demo.talentpath.dev")
    assert _tech_ids(client, third)[tid]["ai"] == "approved"


def test_role_reuses_listed_technologies_and_creates_missing_ones(client, db, as_user, model):
    me = as_user(STUDENT)
    out = client.post("/api/catalog/requests", json={"kind": "role", "wish": "svelte developer"}, headers=me).json()
    assert out["created"] and out["status"] == "pending"
    reqs = out["technologies"]
    assert reqs["javascript"] == 3 and reqs["git"] == 2  # listed technologies matched by name
    new = out["new_technologies"]
    assert len(new) == 1 and reqs[new[0]] == 3            # Svelte was created for the role

    roles = {r["id"]: r for r in client.get("/api/catalog", headers=me).json()["roles"]}
    assert roles[out["id"]]["ai"] == "pending"
    assert out["id"] not in {r["id"] for r in client.get("/api/catalog", headers=as_user(OTHER)).json()["roles"]}

    # approving the role approves the technology made for it
    admin = _admin(client, db)
    client.post(f"/api/catalog/requests/{out['id']}/review", json={"approve": True}, headers=admin)
    seen = _tech_ids(client, as_user(OTHER))
    assert seen[new[0]]["ai"] == "approved"


def test_refused_and_offline_requests_create_nothing(client, db, as_user, model):
    me = as_user(STUDENT)
    before = len(_tech_ids(client, me))
    r = client.post("/api/catalog/requests", json={"kind": "technology", "wish": "Cobol cooking"}, headers=me)
    assert r.status_code == 422 and "not a software technology" in r.json()["message"]
    set_llm(FakeLLM())  # no AI model: nothing is invented
    r = client.post("/api/catalog/requests", json={"kind": "technology", "wish": "Qwik"}, headers=me)
    assert r.status_code == 422 and "not available" in r.json()["message"]
    assert len(_tech_ids(client, me)) == before


def test_administrators_cannot_request_and_learners_cannot_review(client, db, as_user, model):
    admin = _admin(client, db)
    assert client.post("/api/catalog/requests", json={"kind": "technology", "wish": "Svelte"},
                       headers=admin).status_code == 403
    assert client.post("/api/catalog/requests/python/review", json={"approve": True},
                       headers=as_user(STUDENT)).status_code == 403
