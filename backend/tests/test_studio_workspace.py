"""Learning Studio workspace: free runs in the terminal, topic navigation, Assessment Mode lock."""
from __future__ import annotations

from app.core import catalog
from tests.conftest import reach_assessment

STUDENT = "student@demo.talentpath.dev"


def test_scratch_runs_learner_code_with_their_input_and_is_not_graded(client, as_user):
    h = as_user(STUDENT)
    r = client.post("/api/studio/scratch", headers=h,
                    json={"concept_id": "python.basics", "code": "n = int(input())\nprint(n * 2)", "stdin": "21\n"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["stdout"].strip() == "42"
    assert out["exit_code"] == 0 and out["error_type"] is None
    # free runs never become evidence: only graded exercises move mastery
    assert client.get("/api/me/statements", headers=h).json() == []


def test_scratch_reports_the_error_type(client, as_user):
    h = as_user(STUDENT)
    out = client.post("/api/studio/scratch", headers=h,
                      json={"concept_id": "python.basics", "code": "print(1/0)", "stdin": ""}).json()
    assert out["exit_code"] != 0
    assert out["error_type"] == "ZeroDivisionError"
    assert '"main.py"' in out["stderr"] and "Temp" not in out["stderr"]  # no server paths in tracebacks


def test_scratch_refuses_technologies_that_cannot_run(client, as_user):
    h = as_user(STUDENT)
    r = client.post("/api/studio/scratch", headers=h, json={"concept_id": "git.basics", "code": "git status"})
    assert r.status_code == 422
    assert r.json()["error"] == "not_executable"


def test_stacks_without_their_own_runtime_are_practised_in_python_or_javascript(client, as_user):
    h = as_user(STUDENT)
    for cid, lang in (("rest-api.http", "python"), ("sql.joins", "python"), ("auth.tokens", "python"),
                      ("nodejs.express", "javascript")):
        c = client.get(f"/api/studio/context?concept_id={cid}", headers=h).json()["concept"]
        assert c["language"] == lang and c["practice_language"] is True and c["starter"], cid
        out = client.post("/api/studio/scratch", headers=h, json={"concept_id": cid, "code": c["starter"]}).json()
        assert out["exit_code"] == 0 and out["stdout"], (cid, out["stderr"])
    py = client.get("/api/studio/context?concept_id=python.basics", headers=h).json()["concept"]
    assert py["language"] == "python" and py["practice_language"] is False


def test_context_gives_language_and_neighbouring_topics(client, as_user):
    h = as_user(STUDENT)
    ctx = client.get("/api/studio/context", headers=h, params={"concept_id": "python.lists"}).json()
    assert ctx["concept"]["language"] == "python"
    seq = ctx["sequence"]
    assert seq["source"] == "technology"  # no roadmap yet: the technology's own order
    assert seq["position"] > 1 and seq["total"] >= 3
    first = client.get("/api/studio/context", headers=h, params={"concept_id": "python.basics"}).json()["sequence"]
    assert first["position"] == 1 and first["previous"] is None  # prerequisites come first
    assert first["next"] is not None


def test_scratch_is_locked_during_an_independent_assessment(client, as_user):
    h = as_user(STUDENT)
    reach_assessment(client, h, "python")
    assert client.post("/api/assessments", headers=h, json={"technology_id": "python"}).status_code == 201
    ctx = client.get("/api/studio/context", headers=h, params={"concept_id": "python.basics"}).json()
    assert ctx["mode"] == "assessment"
    r = client.post("/api/studio/scratch", headers=h, json={"concept_id": "python.basics", "code": "print(1)"})
    assert r.status_code == 403
    assert r.json()["error"] == "assessment_mode_active"


def test_claims_are_personal_and_read_back_before_editing(client, as_user):
    h = as_user(STUDENT)
    claims = [{"technology_id": "angular", "level": 2, "source": "certificate"},
              {"technology_id": "docker", "level": 1, "source": "self"}]
    assert client.put("/api/me/claims", headers=h, json=claims).status_code == 200
    assert [{k: c[k] for k in ("technology_id", "level", "source")} for c in client.get("/api/me/claims", headers=h).json()] == claims
    # another user starts with their own (empty) list
    assert client.get("/api/me/claims", headers=as_user("associate@demo.talentpath.dev")).json() != claims


def test_resources_stay_on_topic_and_are_readable(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    ctx = client.get("/api/studio/context?concept_id=python.basics", headers=h).json()
    # "types" appears in PostgreSQL and TypeScript notes too; grounding must stay within Python and prerequisites
    assert ctx["retrieved"] and all(r["concept_id"].startswith("python.") for r in ctx["retrieved"])
    res = ctx["resources"]
    assert res["key_points"], "authored explanations for the topic are shown as key points"
    refs = res["builds_on"] + res["leads_to"] + res["related"]
    assert refs and all(r["name"] and r["technology"] == "Python" for r in refs)
    assert "python.basics" not in {r["concept_id"] for r in refs}


def test_offline_tutor_answers_how_to_write_with_a_worked_example(client, as_user):
    h = as_user(STUDENT)
    out = client.post("/api/studio/tutor", headers=h, json={"concept_id": "rest-api.http", "message": "how to write"}).json()
    assert "```python" in out["reply"] and "def handle" in out["reply"]
    assert "test input" not in out["reply"]  # no exercise is open, so no talk of tests


def test_tutor_opens_a_new_topic_by_name_once_and_the_lesson_has_theory_and_a_task(client, as_user):
    h = as_user("associate@demo.talentpath.dev")  # "Ravi (synthetic associate)"
    assert client.post("/api/studio/tutor/start", headers=h, json={"concept_id": "python.dicts"}).json() == {"started": True}
    assert client.post("/api/studio/tutor/start", headers=h, json={"concept_id": "python.dicts"}).json() == {"started": False}
    ctx = client.get("/api/studio/context?concept_id=python.dicts", headers=h).json()
    [intro] = ctx["history"]
    assert intro["author"] == "tutor" and intro["content"].startswith("Hi Ravi! Let's start **Python**: Dictionaries.")
    # the opening is one short step (why and the idea), not the whole lesson: code and the task come in later steps
    assert "```" not in intro["content"] and "Your turn" not in intro["content"] and len(intro["content"]) < 700
    total = ctx["lesson_progress"]["of"]
    assert ctx["lesson_progress"] == {"shown": 1, "of": total} and total >= 3
    steps = []
    for n in range(2, total + 1):
        out = client.post("/api/studio/tutor/next", headers=h, json={"concept_id": "python.dicts"}).json()
        assert out == {"step": n, "of": total, "done": n == total}
        steps.append(client.get("/api/studio/context?concept_id=python.dicts", headers=h).json()["history"][-1]["content"])
    assert any("```python" in s for s in steps) and "Your turn" in steps[-1]
    assert all("Press **Next step**" in s for s in steps[:-1])  # every step but the task invites the next one
    # after the task there is nothing more to give
    assert client.post("/api/studio/tutor/next", headers=h, json={"concept_id": "python.dicts"}).json()["done"] is True
    assert len(client.get("/api/studio/context?concept_id=python.dicts", headers=h).json()["history"]) == total
    lesson = ctx["lesson"]
    assert lesson["theory"] and lesson["key_points"] and lesson["example"]["code"]
    assert lesson["task"]["kind"] == "exercise" and lesson["task"]["problem_id"] == "py.char-count" and lesson["task"]["steps"]
    # a topic practised in another language gets a scratch task taken from its starter
    rest = client.get("/api/studio/context?concept_id=rest-api.http", headers=h).json()["lesson"]["task"]
    assert rest["kind"] == "scratch" and "PUT" in rest["statement"]
    # a stack without an editor gets the quick check as its task
    assert client.get("/api/studio/context?concept_id=git.basics", headers=h).json()["lesson"]["task"]["kind"] == "quiz"


def test_key_points_never_repeat_the_theory(client, as_user, db):
    from app.core.studio import _norm, _sentences
    from app.db.models import Concept
    h = as_user("associate@demo.talentpath.dev")
    for cid in ("python.dicts", "python.lists", "git.basics", "rest-api.http"):
        lesson = client.get(f"/api/studio/context?concept_id={cid}", headers=h).json()["lesson"]
        theory = {_norm(x) for x in _sentences(db.get(Concept, cid).notes)}
        assert not theory & {_norm(k) for k in lesson["key_points"]}, cid

def test_a_beginner_gets_a_step_by_step_java_lesson_and_a_full_quiz(client, as_user):
    h = as_user("associate@demo.talentpath.dev")
    client.post("/api/studio/tutor/start", headers=h, json={"concept_id": "java.basics"})
    ctx = client.get("/api/studio/context?concept_id=java.basics", headers=h).json()
    lesson = ctx["lesson"]
    headings = [s["heading"] for s in lesson["sections"]]
    assert headings[0] == "1. Your first program" and len(headings) >= 6 and lesson["code_language"] == "java"
    assert "public static void main(String[] args)" in lesson["sections"][0]["code"] and lesson["intro"]
    # Java runs in the editor, so the task is a practice exercise with tests (not a write-it-yourself task)
    assert lesson["task"]["kind"] == "exercise" and lesson["task"]["problem_id"] == "java.sum-line"
    # the tutor starts from zero: the first program, its code, and what comes next
    [intro] = ctx["history"]
    assert intro["content"].startswith("Hi Ravi! Let's start **Java**: Java syntax and types.")
    client.post("/api/studio/tutor/next", headers=h, json={"concept_id": "java.basics"})
    first = client.get("/api/studio/context?concept_id=java.basics", headers=h).json()["history"][-1]["content"]
    assert first.startswith("**Step 2 of") and "Your first program" in first
    assert "```java" in first and "System.out.println" in first
    # several authored questions, not one generated restatement of the notes
    # every authored question is in the pool, with "why" and "what does this code print" from the lesson
    ids = [q["id"] for q in ctx["quiz"]]
    assert sum(i.startswith("q.java.basics") for i in ids) >= 5 and "why.java.basics" in ids
    assert any(i.startswith("out.java.basics.") for i in ids) and len(set(ids)) == len(ids)


def test_offline_tutor_explains_beginner_words_and_never_repeats_itself(client, as_user):
    h = as_user("associate@demo.talentpath.dev")
    ask = lambda m: client.post("/api/studio/tutor", headers=h, json={"concept_id": "java.basics", "message": m}).json()["reply"]
    syntax = ask("what is mean by syntax")
    assert syntax.startswith("**Why we use it:** The computer cannot guess what you mean.")
    assert "**Explanation:** Syntax is the set of spelling and grammar rules" in syntax and "Reply **more**" in syntax
    loop = ask("how do I write a for loop")
    assert loop.startswith("**Why we use it:** Computers are good at repeating work.") and "**Explanation:** A loop repeats code." in loop and "```java" in loop and "**How it works**" in loop and "**Practice:**" in loop and "Step 5. Loops" in loop
    first, second = ask("ok"), ask("ok")
    assert first != second


def test_every_topic_says_why_we_use_it_in_the_lesson_and_the_opening_message(client, as_user):
    h = as_user("associate@demo.talentpath.dev")
    client.post("/api/studio/tutor/start", headers=h, json={"concept_id": "python.dicts"})
    ctx = client.get("/api/studio/context?concept_id=python.dicts", headers=h).json()
    assert ctx["lesson"]["why"].startswith("Searching a list item by item gets slow")
    assert "**Why we use it:** Searching a list" in ctx["history"][0]["content"]
    reply = client.post("/api/studio/tutor", headers=h, json={"concept_id": "python.dicts", "message": "what is a dictionary"}).json()["reply"]
    assert reply.startswith("**Why we use it:**")


def test_notes_download_as_pdf_for_a_topic_or_the_whole_subject(client, as_user):
    from io import BytesIO
    from pypdf import PdfReader

    def text(r):
        assert r.status_code == 200, r.text
        assert r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF-")
        return "\n".join(p.extract_text() for p in PdfReader(BytesIO(r.content)).pages)

    h = as_user("associate@demo.talentpath.dev")
    # Lesson notes are there even before anything is discussed.
    first = client.get("/api/studio/tutor/notes?concept_id=java.basics", headers=h)
    assert 'filename="talentpath-java-syntax-and-types-notes.pdf"' in first.headers["content-disposition"]
    assert "Why we use it" in text(first) and "Your questions to the AI tutor" not in text(first)
    client.post("/api/studio/tutor", headers=h, json={"concept_id": "java.basics", "message": "what is <static>? →"})
    topic = text(client.get("/api/studio/tutor/notes?concept_id=java.basics", headers=h))
    assert "Java syntax and types: study notes" in topic and "Q: what is <static>? ->" in topic
    # The whole subject: every Java topic, not only the discussed one, so the two downloads differ.
    r = client.get("/api/studio/tutor/notes?concept_id=java.basics&scope=subject", headers=h)
    assert 'filename="talentpath-java-complete-notes.pdf"' in r.headers["content-disposition"]
    subject = text(r)
    java = [n for n in __import__("json").load(open("app/data/catalog.json", encoding="utf-8"))["concepts"]
            if n["tech"] == "java"]
    assert "Java: complete notes" in subject and all(c["name"].split()[0] in subject for c in java)
    assert len(subject) > 2 * len(topic)
    # Another learner's download has the lesson but none of this learner's questions.
    other = text(client.get("/api/studio/tutor/notes?concept_id=java.basics", headers=as_user("student@demo.talentpath.dev")))
    assert "<static>" not in other
    assert client.get("/api/studio/tutor/notes?concept_id=java.basics&scope=everything", headers=h).status_code == 422



def test_every_python_and_javascript_topic_has_a_step_by_step_lesson_and_keeps_its_exercise(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    ids = [c["id"] for c in catalog._load("catalog.json")["concepts"] if c["tech"] in ("python", "javascript")]
    assert len(ids) == 16
    for cid in ids:
        lesson = client.get(f"/api/studio/context?concept_id={cid}", headers=h).json()["lesson"]
        headings = [s["heading"] for s in lesson["sections"]]
        assert len(headings) == 4 and headings[-1] == "4. Common mistakes", cid
        assert lesson["why"] and lesson["intro"] and all(s["code"] and s["notes"] for s in lesson["sections"]), cid
        assert lesson["task"]["kind"] in ("exercise", "scratch"), f"{cid}: the runnable editor task stays"


def test_theory_only_topic_has_no_code_in_the_lesson(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    lesson = client.get("/api/studio/context?concept_id=aws.core", headers=h).json()["lesson"]
    assert lesson["example"] is None and lesson["trace"] is None
    assert lesson["theory"] and "working code" not in lesson["objective"]


def test_next_topic_opens_only_after_this_topics_check_and_the_sections_checkpoint(client, as_user, db):
    from sqlalchemy import select

    from app.core import roadmap as roadmaps
    from app.db.models import LearningGoal, User
    h = as_user(STUDENT)
    user = db.scalar(select(User).where(User.email == STUDENT))
    goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=["python"])
    db.add(goal)
    db.flush()
    road = roadmaps.generate(db, user, goal)
    db.commit()
    rows = roadmaps.items(db, road)
    learn = [r for r in rows if r.kind == "learn" and r.technology_id == "python"]
    seq = lambda cid: client.get("/api/studio/context", headers=h, params={"concept_id": cid}).json()["sequence"]  # noqa: E731
    first = seq(learn[0].concept_id)
    assert first["source"] == "roadmap" and first["next"] and first["next_locked"]
    assert "check" in first["next_locked_reason"]
    learn[0].status = "done"  # as if its topic check was passed
    db.commit()
    assert not seq(learn[0].concept_id)["next_locked"]
    # the last topic of a section, done: the next section waits for that section's checkpoint
    first_sec = roadmaps.sections(rows)[0]
    for r in rows:
        if r.id in first_sec["item_ids"] and r.kind == "learn":
            r.status = "done"
    db.commit()
    end = seq(first_sec["concepts"][-1])
    assert end["next_locked"] and "checkpoint" in end["next_locked_reason"]


def test_the_tutor_greets_by_first_name_and_skips_a_title():
    from types import SimpleNamespace
    from app.core.studio import first_name
    assert first_name(SimpleNamespace(name="Prof. Kumar (synthetic mentor)")) == "Kumar"
    assert first_name(SimpleNamespace(name="Dr Anitha Rao")) == "Anitha"
    assert first_name(SimpleNamespace(name="Ravi (synthetic associate)")) == "Ravi"
    assert first_name(SimpleNamespace(name="")) == "there"
