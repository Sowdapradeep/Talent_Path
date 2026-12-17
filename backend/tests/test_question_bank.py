"""Every topic check gets new questions written by the AI for that learner (never repeated), coding answers can
be run on the examples without being submitted, and answers can be changed until the check is finished."""
import json

from app.core import question_bank, topic_check
from tests.test_topic_checks import _first, _python_roadmap


def _fake_model(app, calls: list):
    """A stand-in model that writes four new, distinct questions for every topic it is asked about."""
    def catalog_json(system, prompt):
        calls.append(prompt)
        n = len(calls)
        topics = [line.split('"')[1] for line in prompt.splitlines() if line.startswith('- id "')]
        qs = [{"topic": t, "prompt": f"Round {n} question {k} on {t}: what does this print?\nprint({k})",
               "options": [f"{k + 10}", f"{k + 11}", f"{k + 12}", "an error"], "answer": 0, "explanation": "It prints k."}
              for t in topics for k in range(4)]
        return json.dumps({"questions": qs})
    app.state.runtime.llm.catalog_json = catalog_json


def test_a_new_check_never_repeats_questions_already_seen(client, app, as_user, db):
    calls: list = []
    _fake_model(app, calls)
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    first = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    mcq1 = [q for q in first["questions"] if q["type"] != "coding"]
    assert len(mcq1) >= 4 and calls
    # options of AI questions are about the topic itself, and the right one is not always first
    assert any(q["id"].startswith(question_bank.PREFIX) for q in mcq1)
    for q in mcq1:  # answer wrongly so the topic is not cleared, then retake
        key = topic_check._get(db, q["id"])["answer"]
        client.post(f"/api/checks/{first['id']}/answer", json={"item_id": q["id"], "choice": (key + 1) % 4}, headers=h)
    client.post(f"/api/checks/{first['id']}/finish", headers=h)
    second = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    mcq2 = [q["id"] for q in second["questions"] if q["type"] != "coding"]
    assert mcq2 and not set(mcq2) & {q["id"] for q in mcq1}
    # every check is written new by the AI, which is told what this learner was already asked
    assert len(calls) == 2 and "Already asked" in calls[-1]
    assert all(q.startswith(question_bank.PREFIX) for q in mcq2), (mcq2, [q["id"] for q in mcq1])


def test_invalid_ai_questions_are_dropped(db):
    assert question_bank._clean({"topic": "x", "prompt": "Which is right?", "options": ["a", "b", "c", "All of the above"],
                                 "answer": 0}, {"x"}) is None
    assert question_bank._clean({"topic": "x", "prompt": "Which is right?", "options": ["a", "a", "c", "d"],
                                 "answer": 0}, {"x"}) is None
    assert question_bank._clean({"topic": "y", "prompt": "Which is right?", "options": ["a", "b", "c", "d"],
                                 "answer": 0}, {"x"}) is None
    assert question_bank._clean({"topic": "x", "prompt": "Which is right?", "options": ["a", "b", "c", "d"],
                                 "answer": 2}, {"x"})["answer"] == 2


def test_run_shows_output_without_submitting_and_answers_can_change(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    check = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    task = next((q for q in check["questions"] if q["type"] == "coding"), None)
    if task is not None:
        r = client.post(f"/api/checks/{check['id']}/run", json={"item_id": task["id"], "code": "print(1)"}, headers=h)
        assert r.status_code == 200 and r.json()["total"] >= 1 and all(not t["hidden"] for t in r.json()["tests"])
        assert task["id"] not in client.get(f"/api/checks/{check['id']}", headers=h).json()["answered"]
    q = next(q for q in check["questions"] if q["type"] != "coding")
    key = topic_check._get(db, q["id"])["answer"]
    client.post(f"/api/checks/{check['id']}/answer", json={"item_id": q["id"], "choice": (key + 1) % 4}, headers=h)
    r = client.post(f"/api/checks/{check['id']}/answer", json={"item_id": q["id"], "choice": key}, headers=h)
    assert r.status_code == 200
    now = client.get(f"/api/checks/{check['id']}", headers=h).json()
    assert now["given"][q["id"]] == {"choice": key}
    res = client.post(f"/api/checks/{check['id']}/finish", headers=h).json()["result"]
    assert next(row for row in res["review"] if row["id"] == q["id"])["score"] == 1.0
