"""C07: an executable technology's diagnostic includes one coding problem, graded on all tests (hidden too)."""
from sqlalchemy import select

from app.db.models import Evidence, User
from tests.test_learning_journey import DIAGNOSTIC_SOLUTIONS


def _start_python(client, h):
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    sid = client.get("/api/goals/active", headers=h).json()["diagnostic"]["session_id"]
    return sid, client.get(f"/api/diagnostic/{sid}", headers=h).json()["item"]


def _until_coding(client, h, sid, item):
    """Answer option items (option 0) until the coding item comes up."""
    while item["type"] != "coding":
        out = client.post(f"/api/diagnostic/{sid}/answer", json={"item_id": item["id"], "choice": 0}, headers=h).json()
        assert not out["done"], "the diagnostic ended without a coding item"
        item = out["next"]
    return item


def test_coding_item_is_served_without_hidden_tests(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    sid, item = _start_python(client, h)
    item = _until_coding(client, h, sid, item)
    assert item["id"].startswith("code.py.diag.")
    assert item["language"] == "python" and item["starter"] and item["options"] == []
    assert "problem" not in item and "tests" not in item
    assert all(set(e) == {"input", "output"} for e in item["examples"])
    # The diagnostic problem is not reachable outside the diagnostic.
    assert client.get(f"/api/problems/{item['id'][5:]}", headers=h).status_code == 404


def test_correct_code_counts_as_evidence_for_every_concept_of_the_problem(client, as_user, db):
    h = as_user("student@demo.talentpath.dev")
    sid, item = _start_python(client, h)
    item = _until_coding(client, h, sid, item)
    out = client.post(f"/api/diagnostic/{sid}/answer",
                      json={"item_id": item["id"], "code": DIAGNOSTIC_SOLUTIONS[item["id"]]}, headers=h).json()
    fb = out["feedback"]
    assert fb["correct"] and fb["run"]["passed"] == fb["run"]["total"] > 1
    uid = db.scalar(select(User.id).where(User.email == "student@demo.talentpath.dev"))
    evs = db.scalars(select(Evidence).where(Evidence.user_id == uid, Evidence.source == "diagnostic",
                                            Evidence.verb == "submitted")).all()
    assert evs and all(e.score == 1.0 and e.detail["type"] == "coding" for e in evs)


def test_wrong_code_is_partial_credit_and_hides_hidden_test_details(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    sid, item = _start_python(client, h)
    item = _until_coding(client, h, sid, item)
    # Wrong kinds of answer are refused without consuming the item.
    assert client.post(f"/api/diagnostic/{sid}/answer", json={"item_id": item["id"], "choice": 0},
                       headers=h).status_code == 422
    out = client.post(f"/api/diagnostic/{sid}/answer", json={"item_id": item["id"], "code": item["starter"]},
                      headers=h).json()
    fb = out["feedback"]
    assert not fb["correct"]
    hidden = [t for t in fb["run"]["tests"] if t["hidden"]]
    assert hidden and all(t["input"] is None and t["expected"] is None and t["actual"] is None for t in hidden)


def test_option_item_requires_a_choice(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    sid, item = _start_python(client, h)
    assert item["type"] != "coding"
    r = client.post(f"/api/diagnostic/{sid}/answer", json={"item_id": item["id"], "code": "print(1)"}, headers=h)
    assert r.status_code == 422
