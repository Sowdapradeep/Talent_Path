"""Independent assessment → code-specific viva → verification (C13, C14)."""
import json
from collections import Counter

from sqlalchemy import select

from app.core import catalog, viva, viva_plan
from app.db.models import Escalation, VivaSession
from tests.conftest import reach_assessment

INVENTORY = '''import sys


def main():
    stock = {}
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if not parts or parts[0] == "end":
            break
        action, item, qty = parts[0], parts[1], int(parts[2])
        if action == "add":
            stock[item] = stock.get(item, 0) + qty
        else:
            stock[item] = max(0, stock.get(item, 0) - qty)
    names = sorted(name for name, q in stock.items() if q > 0)
    if not names:
        print("empty")
    for name in names:
        print(name, stock[name])


main()
'''

NESTED = '''import ast


def total(value):
    if isinstance(value, int):
        return value
    return sum(total(v) for v in value)


print(total(ast.literal_eval(input())))
'''

GOOD = {
    "walkthrough": "I read each input line, split it, loop over every line and update the stock, then print the output",
    "dict": "I needed lookup by key, the item name, and a dictionary gives O(1) constant time access by hashing",
    "deeper": "With a list of pairs I would search linearly, so it becomes O(n^2) quadratic",
    "complexity": "Overall it is O(n log n) because of sorting, the loop itself is linear O(n)",
    "edge": "For empty input nothing is added so I print empty; I check if the names list is empty",
}


def reference_code(problem: dict) -> str:
    """Exercism's own reference solution for an assessment problem (read from the saved test files)."""
    from app.core import exercism
    code = exercism.reference(problem["tech"], problem["slug"])
    assert code, problem["id"]
    return code


def _pass_assessment(client, h):
    reach_assessment(client, h, "python")
    s = client.post("/api/assessments", json={"technology_id": "python"}, headers=h).json()
    assert len(s["problems"]) == 3, s
    for p in s["problems"]:
        r = client.post(f"/api/assessments/{s['id']}/submit", json={"problem_id": p["id"], "code": reference_code(p)},
                        headers=h).json()
        assert r["run"]["passed"] == r["run"]["total"], r
    fin = client.post(f"/api/assessments/{s['id']}/finish", headers=h).json()
    assert fin["viva_id"], "Assessment Agent must prepare the viva on assessment.finished"
    return fin


def _answer_viva(client, h, viva_id, answer_for):
    v = client.get(f"/api/viva/{viva_id}", headers=h).json()
    out = None
    while v["current_question"]:
        out = client.post(f"/api/viva/{viva_id}/answer", json={"text": answer_for(v["current_question"])},
                          headers=h).json()
        v = client.get(f"/api/viva/{viva_id}", headers=h).json()
    return v, out


def _good(q: str) -> str:
    ql = q.lower()
    if "without a dictionary" in ql:
        return GOOD["deeper"]
    if "dictionary" in ql:
        return GOOD["dict"]
    if "complexity" in ql:
        return GOOD["complexity"]
    if "empty" in ql or "unusual" in ql:
        return GOOD["edge"]
    return GOOD["walkthrough"]


def _expert(db, viva_id):
    """A candidate who knows their code: the trace answer is the real output, other answers cover every key idea."""
    def answer(_q: str) -> str:
        db.expire_all()
        v = db.get(VivaSession, viva_id)
        cur = viva.current_question(v)
        planned = v.plan[cur["plan_index"]]
        if cur["kind"] == "question" and planned.get("round") == "trace":
            return planned["expected"]
        rubric = cur.get("rubric") or planned["rubric"] or [["it"]]
        # a full sentence: answers under four words are capped as too short to show understanding
        return "I think it is about " + ", ".join(group[0] for group in rubric) + " in my code"
    return answer


def test_viva_has_15_questions_in_6_rounds_built_from_this_code():
    problem = catalog.problem("py.assess.inventory")
    plan = viva.plan_questions("python", INVENTORY, problem)
    assert len(plan) == 15
    assert Counter(p["round"] for p in plan) == {"understanding": 3, "code_specific": 4, "trace": 2, "complexity": 2,
                                                 "edge_cases": 2, "change_and_concept": 2}
    lines = INVENTORY.splitlines()
    assert all(p["line"] is None or 1 <= p["line"] <= len(lines) for p in plan)
    assert len({p["question"] for p in plan}) == 15, "no two questions alike"
    assert any("dictionary" in p["question"] for p in plan if p["round"] == "code_specific")
    # trace answers come from the real program, never from a model
    traces = [p for p in plan if p["round"] == "trace"]
    assert traces[0]["expected"] == "apple 2\npear 2" and traces[1]["expected"] == "empty"
    rec = viva.plan_questions("python", NESTED, catalog.problem("py.assess.nested-sum"))
    assert "recursion" in [p["focus"] for p in rec]
    assert "`total`" in next(p["question"] for p in rec if p["focus"] == "recursion")


def test_trace_answers_are_marked_against_the_real_output():
    assert viva_plan.evaluate_trace("it prints apple 2 and then pear 2", "apple 2\npear 2")["score"] == 1.0
    assert viva_plan.evaluate_trace("apple 5", "apple 2\npear 2")["score"] < 0.5


def test_model_questions_are_validated_and_fall_back_to_templates():
    problem = catalog.problem("py.assess.inventory")

    class Model:
        def viva_questions(self, system, prompt):
            return json.dumps({"questions": [
                {"round": "code_specific", "focus": "dict", "line": 5, "question": "Line 5 makes stock a dict: why?",
                 "rubric": [["key", "item"], ["lookup", "find"]], "probe": "What is a key?", "deeper": "And a list of pairs?"},
                {"round": "code_specific", "focus": "ghost", "line": 99, "question": "What does line 99 do?",
                 "rubric": [["nothing"]]},
                {"round": "trace", "focus": "trace", "line": None, "run": 1, "question": "What does it print for run 1?",
                 "expected": "made up by the model"}]})

    plan = viva.plan_questions("python", INVENTORY, problem, llm=Model())
    assert len(plan) == 15
    assert any(p["question"] == "Line 5 makes stock a dict: why?" for p in plan)
    assert not any("line 99" in p["question"] for p in plan), "a line that does not exist is refused"
    assert all(p.get("expected") != "made up by the model" for p in plan)


def test_viva_scores_reasoning_not_style():
    rubric = viva.TEMPLATES["dict"]["rubric"]
    assert viva.evaluate("i dont know", rubric)["score"] == 0.0
    a = viva.evaluate("so um like I used it for fast lookup by key, it is O(1) hashing", rubric)
    b = viva.evaluate("A dictionary provides constant-time lookup by key through hashing.", rubric)
    assert a["score"] == b["score"] == 1.0


def test_full_verification_updates_verified_profile(client, as_user, db):
    h = as_user("student@demo.talentpath.dev")
    fin = _pass_assessment(client, h)
    first = client.get(f"/api/viva/{fin['viva_id']}", headers=h).json()
    assert first["progress"]["question"] == 1 and first["progress"]["planned"] == 15
    assert first["progress"]["round_name"]
    v, out = _answer_viva(client, h, fin["viva_id"], _expert(db, fin["viva_id"]))
    assert v["status"] == "completed" and v["score"] >= 0.85 and v["summary"]["passed"], v["summary"]
    assert len(v["summary"]["rounds"]) == 6 and v["reteach"] == []
    asked = [t for t in v["transcript"] if t["role"] == "examiner"]
    assert 15 <= len(asked) <= 20
    assert out["verification"]["met"] is True and out["verification"]["level"] >= 2
    profile = client.get("/api/me/skill-profile", headers=h).json()
    assert any(x["technology_id"] == "python" and x["met"] for x in profile["verified"])
    # tutor lock released after assessment
    r = client.post("/api/studio/tutor", json={"concept_id": "python.dicts", "message": "thanks"}, headers=h)
    assert r.status_code == 200


def test_good_code_but_weak_viva_is_not_verified_and_retraining_is_planned(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    client.post("/api/roadmap/regenerate", headers=h)
    fin = _pass_assessment(client, h)
    v, out = _answer_viva(client, h, fin["viva_id"], lambda q: "I don't know")
    rep = out["verification"]
    assert rep["met"] is False and rep["components"]["gates"]["viva"] is False
    rm = client.get("/api/roadmap", headers=h).json()
    assert any(i["title"].startswith("Reassessment") for i in rm["items"])


def test_assessment_chatbot_turns_the_attempt_into_practice_with_a_reteach(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    reach_assessment(client, h, "python")
    s = client.post("/api/assessments", json={"technology_id": "python"}, headers=h).json()
    assert s["ai_assistance"] == "chatbot_recorded"
    doubt = "How do I keep a running count per item?"
    first = s["problems"][0]
    out = client.post(f"/api/assessments/{s['id']}/help", headers=h,
                      json={"problem_id": first["id"], "message": doubt, "code": "stock = {}"}).json()
    assert out["reply"] and out["counted"] is False
    assert client.get(f"/api/assessments/{s['id']}", headers=h).json()["doubts"][0]["message"] == doubt
    for p in s["problems"]:
        client.post(f"/api/assessments/{s['id']}/submit", headers=h, json={"problem_id": p["id"], "code": reference_code(p)})
    fin = client.post(f"/api/assessments/{s['id']}/finish", headers=h).json()
    res = fin["result"]
    # perfect code, but the chatbot was used: no viva, no verification; the doubts are analysed and re-taught
    assert res["counted"] is False and not res["passed"] and fin["viva_id"] is None
    assert res["doubts"][0]["message"] == doubt and res["reteach"] and res["analysis"]
    assert client.get("/api/verifications", headers=h).json() == [] or all(
        v.get("assessment_id") != s["id"] for v in client.get("/api/verifications", headers=h).json())
    # a retake on their own goes on to the viva
    assert _pass_assessment(client, h)["viva_id"]


def test_viva_below_the_pass_mark_is_retaught_and_retaken_with_new_questions_then_a_mentor_reviews(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    fin = _pass_assessment(client, h)
    vid = fin["viva_id"]
    v, _ = _answer_viva(client, h, vid, lambda q: "I don't know")
    assert v["summary"]["passed"] is False and v["summary"]["pass_mark"] == 0.5 and v["summary"]["round_min"] == 0.4
    assert any(not r["passed"] for r in v["summary"]["rounds"])
    assert v["reteach"] and "**Why we use it:**" in v["reteach"][0]["lesson"]
    assert client.get(f"/api/viva/{vid}", headers=h).json()["reteach"] == v["reteach"], "re-teach is kept, not redone"
    first_qs = {t["text"] for t in v["transcript"] if t["role"] == "examiner"}
    assert v["retakes_left"] == 3
    other = as_user("student@demo.talentpath.dev")
    assert client.post(f"/api/viva/{vid}/retake", headers=other).status_code == 403
    for left in (2, 1, 0):
        nid = client.post(f"/api/viva/{vid}/retake", headers=h).json()["viva_id"]
        nv = client.get(f"/api/viva/{nid}", headers=h).json()
        assert nv["status"] == "open" and nv["retakes_left"] == left
        if left == 2:
            assert nv["current_question"] not in first_qs, "a retake asks new questions"
        _answer_viva(client, h, nid, lambda q: "I don't know")
        vid = nid
    r = client.post(f"/api/viva/{vid}/retake", headers=h)
    assert r.status_code == 409 and r.json()["error"] == "viva_retakes_used"
    db.expire_all()
    assert db.scalar(select(Escalation).where(Escalation.reason.contains("mentor review")))


def test_a_strong_answer_gets_a_deeper_follow_up_and_follow_ups_are_capped(client, as_user, db):
    h = as_user("student@demo.talentpath.dev")
    fin = _pass_assessment(client, h)
    v, _ = _answer_viva(client, h, fin["viva_id"], _expert(db, fin["viva_id"]))
    kinds = [t.get("kind") for t in v["transcript"] if t["role"] == "examiner"]
    assert "deeper" in kinds and kinds.count("deeper") + kinds.count("probe") <= 5


def test_every_problem_gets_15_viva_questions_even_for_very_short_code():
    for p in catalog.problems():
        st = p.get("starter")
        for lang, code in (st.items() if isinstance(st, dict) else [(p.get("tech") or "python", st or "")]):
            assert len(viva.plan_questions(lang, code or "", p)) == 15, (p["id"], lang)


def test_viva_retakes_keep_the_roadmap_tidy_and_a_passed_retake_reports_verified(client, as_user, db):
    from app.db.models import Roadmap, RoadmapItem, User
    h = as_user("student2@demo.talentpath.dev")
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    client.post("/api/roadmap/regenerate", headers=h)
    uid = db.scalar(select(User.id).where(User.email == "student2@demo.talentpath.dev"))

    def counts():
        db.expire_all()
        ids = list(db.scalars(select(Roadmap.id).where(Roadmap.user_id == uid)))
        rows = db.scalars(select(RoadmapItem).where(RoadmapItem.roadmap_id.in_(ids))).all()
        return Counter((r.kind, r.status) for r in rows if r.kind in ("assessment", "viva", "remediation"))

    vid = _pass_assessment(client, h)["viva_id"]
    _answer_viva(client, h, vid, lambda q: "I don't know")
    after_first = counts()
    assert after_first[("assessment", "pending")] == 1 and after_first[("remediation", "pending")] >= 1
    for _ in range(2):  # failed retakes add nothing new and close nothing the learner did not do
        vid = client.post(f"/api/viva/{vid}/retake", headers=h).json()["viva_id"]
        _answer_viva(client, h, vid, lambda q: "I don't know")
        assert counts() == after_first
    vid = client.post(f"/api/viva/{vid}/retake", headers=h).json()["viva_id"]
    _, out = _answer_viva(client, h, vid, _expert(db, vid))
    assert out["verification"]["met"] is True, "the reply shows this viva's result, not the first failed one"
    final = counts()
    assert not any(status == "pending" for (kind, status) in final), final


def test_the_viva_passes_at_50_percent_with_every_round_at_least_40():
    from types import SimpleNamespace
    from app.core import viva, viva_plan
    names = [r[0] for r in viva_plan.ROUNDS]
    plan = [{"round": r} for r in names for _ in range(2)]

    def run(scores):  # one score per round, for both of its questions
        transcript = [{"role": "candidate", "plan_index": i, "evaluation": {"score": scores[names.index(p["round"])]}}
                      for i, p in enumerate(plan)]
        return viva.summary(SimpleNamespace(plan=plan, transcript=transcript))
    assert run([0.5] * len(names))["passed"]                       # exactly 50%, every round 50%
    low = run([0.9] * (len(names) - 1) + [0.3])
    assert low["score"] >= 0.5 and not low["passed"]               # one round under 40%
    assert run([0.4] * len(names))["passed"] is False              # every round at 40%, but 40% overall
