"""A8 Curriculum Agent: every technology from Foundations to Master class, written by an AI writer and passed by a
reviewer before anything is shown. The AI model is replaced by a predictable stand-in (test seam 2)."""
import json

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.ai.llm import FakeLLM
from app.core import catalog, curriculum
from app.core import roadmap as roadmaps
from app.core.code_runner import LocalRunner
from app.db.models import Concept, ConceptPrereq, EventLog, LearningGoal, RoadmapItem, TechLadder, TopicContent, User
from app.main import create_app
from tests.conftest import login


def _quiz(topic: str, n: int = 3) -> list[dict]:
    return [{"prompt": f"What does {topic} help with ({i})?", "options": [f"{topic} right {i}", "Nothing at all",
                                                                          "Only styling", "Only printing"],
             "answer": 0, "explanation": f"{topic} is used for exactly that."} for i in range(n)]


def _topic(name: str, stage: int, after=None, quiz=None) -> dict:
    return {"name": name, "stage": stage, "notes": f"{name} is a key Git idea explained in a few accurate sentences.",
            "why": f"Without {name} teams lose work.", "hours": 2, "after": after or [], "quiz": quiz or _quiz(name)}


WRITER_TOPICS = [
    _topic("Working tree and status", 1), _topic("Staging area", 1, after=["Commits and history"]),
    _topic("Staging area", 1),                                                        # repeated: dropped
    _topic("Setting up Git", 1, quiz=[{**q, "prompt": "Which pip install command sets up Git?"} for q in _quiz("x")]),
    _topic("Merging", 2), _topic("Remotes", 2), _topic("Pull requests", 2, after=["Rebasing workflows"]),
    _topic("Rebasing workflows", 3), _topic("Bisect", 3), _topic("Hooks", 3),
    _topic("Monorepo strategies", 4), _topic("Release engineering", 4), _topic("Git internals", 4),
]

LESSON = {"intro": "This lesson builds the idea step by step from what you already know about Git.",
          "sections": [{"heading": "1. The idea", "body": "Start with the problem this solves in a real team.",
                        "code": ["git status"], "output": "On branch main"},
                       {"heading": "2. Using it", "body": "Now apply it to a small repository of your own."}],
          "try": {"title": "Try it", "statement": "Do it in a practice repository.", "expected": "A clean history"}}


class StubLLM(FakeLLM):
    """Writer and reviewer with fixed answers: the reviewer flags Bisect and Hooks; the rewrite fixes only Bisect."""
    name = "stub"

    def __init__(self, reviewer_answers: bool = True) -> None:
        self.reviewer_answers = reviewer_answers
        self.lesson_reviews: dict[str, int] = {}
        self.calls: list[str] = []

    def catalog_json(self, system: str, prompt: str) -> str | None:
        if "Complete the curriculum" in prompt:
            self.calls.append("write")
            return json.dumps({"topics": WRITER_TOPICS})
        if prompt.startswith("A reviewer flagged"):
            self.calls.append("rewrite")
            return json.dumps({"topics": [_topic("Bisect", 3), _topic("Hooks", 3)]})
        if prompt.startswith("Review these new"):
            self.calls.append("review")
            if not self.reviewer_answers:
                return None
            issues = [{"topic": "Hooks", "problem": "the quiz answer is wrong"}]
            if "Monorepo" in prompt:  # the first review sees everything
                issues.append({"topic": "Bisect", "problem": "placed in the wrong stage"})
            return json.dumps({"issues": issues})
        if prompt.startswith("Write a step-by-step lesson"):
            return json.dumps(LESSON)
        if prompt.startswith("Review this"):
            key = prompt.split('"')[1]
            self.lesson_reviews[key] = self.lesson_reviews.get(key, 0) + 1
            first_merging = "Merging" in key and self.lesson_reviews[key] == 1
            return json.dumps({"issues": ["the output shown is wrong"] if first_merging else []})
        return None


def test_the_ladder_keeps_only_what_the_checks_and_the_reviewer_passed(db):
    out = curriculum.build_ladder(db, StubLLM(), "git")
    assert out["status"] == "ready"
    added = {c.name: c for c in db.scalars(select(Concept).where(Concept.technology_id == "git"))}
    # passed: stored as topics of their stage; dropped: the repeat, the trivia quiz, and Hooks (still flagged)
    assert {"Working tree and status", "Staging area", "Merging", "Rebasing workflows", "Bisect", "Git internals"} <= set(added)
    assert "Setting up Git" not in added and "Hooks" not in added
    assert added["Git internals"].difficulty == 4 and added["Working tree and status"].difficulty == 1
    problems = " ".join(i["problem"] for i in out["issues"])
    assert "repeats a topic" in problems and "versions or install steps" in problems and "quiz answer is wrong" in problems
    assert "later-stage" in problems or "comes later" in problems  # Pull requests' link to a stage-3 topic dropped
    # learning order: the explicit link, and a stage's first new topic follows the stage before
    pre = {(p.concept_id, p.prereq_id) for p in db.scalars(select(ConceptPrereq))}
    assert (added["Staging area"].id, "git.basics") in pre  # linked to the listed topic by its name
    assert not any(c == added["Pull requests"].id and p == added["Rebasing workflows"].id for c, p in pre)
    # reviewed content is what the app reads
    cid = added["Merging"].id
    assert catalog.why(cid) == "Without Merging teams lose work."
    qs = catalog.questions_for(cid)
    assert len(qs) == 3 and all(q["id"].startswith(f"cur.{cid}.") and len(q["options"]) == 4 for q in qs)
    assert catalog.question(qs[0]["id"])["answer"] == 0
    assert db.get(TechLadder, "git").status == "ready" and not curriculum.needs_build(db, "git")
    status = curriculum.ladder_status(db, "git")
    assert [s["name"] for s in status["stages"]] == ["Foundations", "Intermediate", "Advanced", "Master class"]
    assert all(len(s["topics"]) >= 3 for s in status["stages"])


def test_nothing_is_shown_without_a_reviewer_or_a_model(db):
    out = curriculum.build_ladder(db, StubLLM(reviewer_answers=False), "git")
    assert out["status"] == "failed" and out["added"] == 0
    assert len(catalog.concepts_of(db, "git")) == 3  # only the listed topics
    out = curriculum.build_ladder(db, FakeLLM(), "docker")  # no AI model: nothing invented, built later
    assert out["status"] == "unavailable" and db.get(TechLadder, "docker") is None


def test_quiz_and_lesson_checks():
    good = _quiz("Merging", 1)[0]
    bad = [{**good, "options": ["a", "a", "b", "c"]}, {**good, "answer": 7}, {**good, "explanation": ""},
           {**good, "prompt": "Which version 3 release added it?"}]
    ok, issues = curriculum.check_quiz([good, *bad], "git.merging")
    assert len(ok) == 1 and len(issues) == 4
    lesson, problems = curriculum.check_lesson(LESSON)
    assert lesson and not problems and lesson["sections"][0]["code"] == "git status"
    assert curriculum.check_lesson({"intro": "short", "sections": []})[0] is None


def test_lessons_are_rewritten_once_when_flagged_and_shown_only_when_passed(db):
    llm = StubLLM()
    curriculum.build_ladder(db, llm, "git")
    merging = db.scalar(select(Concept).where(Concept.name == "Merging"))
    out = curriculum.write_lesson(db, llm, merging.id)
    assert out["status"] == "ready" and llm.lesson_reviews[merging.name] == 2  # flagged, rewritten, passed
    shown = catalog.lesson_content(merging.id)
    assert shown["intro"].startswith("This lesson") and shown["generated"]
    assert not curriculum.needs_lesson(db, merging.id)


def test_roadmap_goes_stage_by_stage_and_the_master_class_comes_last(db):
    curriculum.build_ladder(db, StubLLM(), "git")
    user = db.scalar(select(User).where(User.email == "student@demo.talentpath.dev"))
    goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=["git"])
    db.add(goal)
    db.flush()
    road = roadmaps.to_dict(db, roadmaps.generate(db, user, goal))
    phases = list(dict.fromkeys(i["phase"] for i in road["items"] if i["technology_id"] == "git"))
    assert phases == ["Git · Foundations", "Git · Intermediate", "Git · Advanced", "Git · Master class"]
    first = next(i for i in road["items"] if i["kind"] == "learn")
    assert first["concept_id"] == "git.basics"  # always from the basics
    master = [i for i in road["items"] if i["phase"] == "Git · Master class"]
    assert master[-1]["kind"] == "checkpoint"
    assert all(i["reason"].startswith("Go deeper") for i in master if i["kind"] == "learn")
    assert road["items"][-1]["phase"] == "Git · Master class"
    # each stage ends in its own checkpoint
    for p in phases:
        assert [i for i in road["items"] if i["phase"] == p][-1]["kind"] == "checkpoint"


def test_listed_topics_without_a_ladder_keep_one_phase_until_it_is_built(db):
    user = db.scalar(select(User).where(User.email == "student@demo.talentpath.dev"))
    goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=["git"])
    db.add(goal)
    db.flush()
    road = roadmaps.to_dict(db, roadmaps.generate(db, user, goal))
    assert {i["phase"] for i in road["items"]} == {"Git · Foundations to Advanced"}


def test_the_agent_builds_in_the_background_then_the_roadmap_is_replanned(session_factory):
    llm = StubLLM()
    app = create_app(session_factory, llm=llm, runner_factory=LocalRunner, seed_demo=True)
    rt = app.state.runtime
    rt.background = False  # run the agent's work inline so the test can see the result
    client = TestClient(app)
    h = login(client, "student@demo.talentpath.dev")
    goal = client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["git"],
                                           "knows_it": False}, headers=h).json()
    road = client.get(f"/api/roadmap?goal_id={goal['id']}", headers=h).json()
    # inline the ladder was ready before the first roadmap, so it already runs to the master class
    assert any(i["phase"] == "Git · Master class" for i in road["items"])
    assert llm.calls == ["write", "review", "rewrite", "review"]
    with session_factory() as db:
        lessons = [r for r in db.scalars(select(TopicContent)) if r.lesson_status == "ready"]
        assert lessons, "the next topics' lessons were written and reviewed ahead of the learner"
    # in the background the roadmap usually exists first: curriculum.ready then re-plans it, keeping done topics
    first = road["items"][0]
    with session_factory() as db:  # as if its topic check was passed
        db.get(RoadmapItem, first["id"]).status = "done"
        db.commit()
    uid = db_user_id(session_factory)
    rt.publish("curriculum.ready", {"goal_id": goal["id"], "technology_ids": ["git"]}, user_id=uid, source="curriculum")
    again = client.get(f"/api/roadmap?goal_id={goal['id']}", headers=h).json()
    assert again["version"] == road["version"] + 1
    assert all(i["status"] == "done" for i in again["items"] if i["concept_id"] == first["concept_id"])
    with session_factory() as db:  # logged for the admin's agent view, but not a notification
        assert db.scalar(select(EventLog.id).where(EventLog.topic == "roadmap.modified", EventLog.user_id == uid))
    assert not any(n["topic"] == "roadmap.modified" for n in rt.notifications(uid, latest=True))


def db_user_id(session_factory) -> int:
    with session_factory() as db:
        return db.scalar(select(User.id).where(User.email == "student@demo.talentpath.dev"))


def test_an_assessment_opens_only_after_its_roadmap_topics_and_checkpoints(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    r = client.post("/api/assessments", json={"technology_id": "python"}, headers=h)
    assert r.status_code == 403 and r.json()["error"] == "assessment_locked"  # no roadmap with Python
    assert client.get("/api/assessments/available", headers=h).json()["technologies"] == []
    user = db.scalar(select(User).where(User.email == "student2@demo.talentpath.dev"))
    goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=["python"])
    db.add(goal)
    db.flush()
    roadmaps.generate(db, user, goal)
    db.commit()
    state = client.get("/api/assessments/available", headers=h).json()["technologies"]
    assert state[0]["technology_id"] == "python" and not state[0]["ready"] and state[0]["left"] > 0
    r = client.post("/api/assessments", json={"technology_id": "python"}, headers=h)
    assert r.status_code == 403 and "Finish your roadmap first" in r.json()["message"]
    from tests.conftest import reach_assessment
    reach_assessment(client, h, "python")
    assert client.get("/api/assessments/available", headers=h).json()["technologies"][0]["ready"]
    assert client.post("/api/assessments", json={"technology_id": "python"}, headers=h).status_code == 201


def test_stacks_verified_by_projects_get_an_assessment_on_the_roadmap(db):
    user = db.scalar(select(User).where(User.email == "student2@demo.talentpath.dev"))
    goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=["react"])
    db.add(goal)
    db.flush()
    road = roadmaps.to_dict(db, roadmaps.generate(db, user, goal))
    assert {"assessment", "viva"} <= {i["kind"] for i in road["items"] if i["technology_id"] == "react"}


def test_retraining_practice_starts_from_the_basics(db):
    user = db.scalar(select(User).where(User.email == "student2@demo.talentpath.dev"))
    goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=["python"])
    db.add(goal)
    db.flush()
    road = roadmaps.generate(db, user, goal)
    weak = ["python.basics", "python.control-flow", "python.lists", "python.dicts"]
    roadmaps.add_retraining(db, road, "python", weak, "not yet verified")
    practice = [r.concept_id for r in roadmaps.items(db, road) if r.kind == "remediation"]
    assert practice == weak  # easiest first, never Dictionaries before the basics
    # a roadmap saved hardest-first (before this fix) is put right at startup
    rows = [r for r in roadmaps.items(db, road) if r.kind == "remediation"]
    places = [r.position for r in rows]
    for r, at in zip(rows, reversed(places)):
        r.position = at
    db.flush()
    assert roadmaps.order_all_practice(db) >= 1
    assert [r.concept_id for r in roadmaps.items(db, road) if r.kind == "remediation"] == weak


def test_retraining_for_several_stacks_keeps_each_stack_together_from_its_basics(db):
    user = db.scalar(select(User).where(User.email == "student2@demo.talentpath.dev"))
    goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=["python", "javascript"])
    db.add(goal)
    db.flush()
    road = roadmaps.generate(db, user, goal)
    py = [c.id for c in catalog.concepts_of(db, "python")][:3]
    js = [c.id for c in catalog.concepts_of(db, "javascript")][:3]
    roadmaps.add_retraining(db, road, "python", list(reversed(py)), "not yet verified")
    roadmaps.add_retraining(db, road, "javascript", list(reversed(js)), "not yet verified")
    practice = [r.concept_id for r in roadmaps.items(db, road) if r.kind == "remediation"]
    techs = [c.split(".")[0] for c in practice]
    assert techs == sorted(techs, key=techs.index)  # no interleaving: one stack, then the other
    for ids in (py, js):  # within a stack, prerequisites and easier topics first
        mine = [c for c in practice if c in ids]
        assert [catalog.get_concept(db, c).difficulty for c in mine] == sorted(catalog.get_concept(db, c).difficulty for c in mine)
        assert mine == roadmaps.kg.topological_order(roadmaps.kg.graph(db), set(ids))  # prerequisites first
