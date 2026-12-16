"""Topic checks: a roadmap topic is cleared only by passing a check taken without the AI tutor; help is
allowed, but an attempt that used it is practice; the doubts are analysed and re-taught (C07, C09, C10)."""
from app.core import topic_check


def _python_roadmap(client, h, tech="python"):
    r = client.post("/api/goals", json={"entry_option": "technology", "technology_ids": [tech]}, headers=h)
    client.post(f"/api/roadmap/regenerate?goal_id={r.json()['id']}", headers=h)
    return client.get(f"/api/roadmap?goal_id={r.json()['id']}", headers=h).json()


def _first(road, kind="learn"):
    return next(i for i in road["items"] if i["kind"] == kind and i["status"] != "done")


def _answer_all(client, h, db, check, right=True, skip_code=True):
    for q in check["questions"]:
        if q["type"] == "coding":
            if not skip_code:
                client.post(f"/api/checks/{check['id']}/answer", json={"item_id": q["id"], "code": "pass"}, headers=h)
            continue
        key = topic_check._get(db, q["id"])["answer"]
        choice = key if right else (key + 1) % len(q["options"])
        r = client.post(f"/api/checks/{check['id']}/answer", json={"item_id": q["id"], "choice": choice}, headers=h)
        assert r.status_code == 200, r.text
        assert "correct" not in r.json()  # no feedback until the end


def clear_topic(client, h, db, item_id):
    check = client.post("/api/checks", json={"item_id": item_id}, headers=h).json()
    _answer_all(client, h, db, check)
    return client.post(f"/api/checks/{check['id']}/finish", headers=h).json()


def test_a_topic_cannot_simply_be_marked_done(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    r = client.post(f"/api/roadmap/items/{item['id']}/complete", headers=h)
    assert r.status_code == 403 and r.json()["error"] == "check_required"


def test_passing_the_check_clears_the_topic_with_an_analysis(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    check = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    assert len(check["questions"]) >= 2 and all("answer" not in q for q in check["questions"])
    # starting again resumes the same check
    assert client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()["id"] == check["id"]
    _answer_all(client, h, db, check)
    out = client.post(f"/api/checks/{check['id']}/finish", headers=h).json()
    res = out["result"]
    assert out["status"] == "completed" and res["passed"] and res["help_used"] == 0
    assert res["strengths"] and res["analysis"] and all(r["correct_choice"] is not None for r in res["review"] if r["type"] != "coding")
    road = client.get("/api/roadmap", headers=h).json()
    assert next(i for i in road["items"] if i["id"] == item["id"])["status"] == "done"


def test_using_the_chatbot_makes_the_attempt_practice_and_reteaches(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    check = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    # the Studio tutor is paused: the check's own chatbot is the one to ask, so every doubt is seen
    r = client.post("/api/studio/tutor", json={"concept_id": item["concept_id"], "message": "what is the answer?"}, headers=h)
    assert r.status_code == 403 and r.json()["error"] == "topic_check_active"
    q = next(q for q in check["questions"] if q["type"] != "coding")
    doubt = "I do not understand what this question is asking"
    out = client.post(f"/api/checks/{check['id']}/help", json={"item_id": q["id"], "message": doubt}, headers=h).json()
    assert out["reply"] and out["counted"] is False and "practice" in out["note"]
    _answer_all(client, h, db, check)  # every answer right, but the chatbot was used
    res = client.post(f"/api/checks/{check['id']}/finish", headers=h).json()["result"]
    assert res["score"] >= res["pass_mark"] and not res["passed"] and res["counted"] is False
    assert res["doubts"][0]["message"] == doubt
    # strength comes from the answers AND the doubts: right after asking is not strong
    topic = next(t for t in res["topics"] if t["concept_id"] == q["concept"])
    assert topic["label"] in ("needs_practice", "weak") and any("you asked" in r for r in topic["reasons"])
    lesson = next(t for t in res["reteach"] if t["concept_id"] == q["concept"])
    assert lesson["doubts"] == [doubt] and lesson["lesson"].startswith("**What you asked:**")
    assert "**Why we use it:**" in lesson["lesson"] and "**Practice:**" in lesson["lesson"]
    assert "retake" in res["analysis"] and "practice" in res["analysis"]
    road = client.get("/api/roadmap", headers=h).json()
    assert next(i for i in road["items"] if i["id"] == item["id"])["status"] != "done"
    # retaken on their own, it completes the topic
    assert clear_topic(client, h, db, item["id"])["result"]["passed"]
    # the tutor is back once the check is over
    r = client.post("/api/studio/tutor", json={"concept_id": item["concept_id"], "message": "explain"}, headers=h)
    assert r.status_code == 200


def test_failing_keeps_the_topic_open_and_names_the_weaknesses(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    check = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    _answer_all(client, h, db, check, right=False)
    res = client.post(f"/api/checks/{check['id']}/finish", headers=h).json()["result"]
    assert not res["passed"] and res["weaknesses"] and not res["strengths"]
    assert "retake" in res["analysis"]
    road = client.get("/api/roadmap", headers=h).json()
    assert next(i for i in road["items"] if i["id"] == item["id"])["status"] != "done"
    # a retake is a new check
    again = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    assert again["id"] != check["id"] and again["status"] == "open"


def test_checkpoint_covers_the_technology_and_checks_are_private(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    road = _python_roadmap(client, h, "git")  # stacks you cannot run code in end with a checkpoint
    cp = _first(road, "checkpoint")
    check = client.post("/api/checks", json={"item_id": cp["id"]}, headers=h).json()
    assert len({q["concept"] for q in check["questions"]}) >= 3
    other = as_user("student@demo.talentpath.dev")
    assert client.get(f"/api/checks/{check['id']}", headers=other).status_code == 403
    assert client.post(f"/api/checks/{check['id']}/finish", headers=other).status_code == 403
    # only one open check at a time
    r = client.post("/api/checks", json={"item_id": _first(road)["id"]}, headers=h)
    assert r.status_code == 409 and r.json()["error"] == "check_open"


def test_topic_strength_rules():
    from app.core.help_review import topic_strength
    r = lambda c, sc, helped=False: {"concept_id": c, "score": sc, "helped": helped}  # noqa: E731
    out = topic_strength([r("a", 1), r("a", 1), r("b", 1, True), r("b", 1), r("c", 0), r("c", 1)],
                         [{"concept_id": "b", "message": "why?"}, {"concept_id": "c", "message": "how?"},
                          {"concept_id": "c", "message": "what?"}, {"concept_id": "c", "message": "and?"}])
    assert out["a"]["label"] == "strong" and out["a"]["score"] == 1.0
    assert out["b"]["score"] == 0.625 and out["b"]["label"] == "needs_practice"   # (0.5 + 1 - 0.25) / 2
    assert out["c"]["score"] == 0.25 and out["c"]["label"] == "weak"               # (0 + 1 - 0.5 cap) / 2


def test_a_retake_asks_questions_not_seen_before(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    first = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    _answer_all(client, h, db, first, right=False)
    client.post(f"/api/checks/{first['id']}/finish", headers=h)
    second = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    seen = {q["id"] for q in first["questions"]}
    again = [q["id"] for q in second["questions"] if q["id"] in seen]
    assert len(again) < len(second["questions"]) and any(q["id"].startswith("why.") for q in first["questions"] + second["questions"])


def test_every_stack_is_split_into_sections_each_ending_in_a_checkpoint(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    road = _python_roadmap(client, h)
    secs = road["sections"]
    python_secs = [s for s in secs if s["technology_id"] == "python"]
    assert len(python_secs) >= 2  # Python is executable, and still gets section checkpoints
    for s in python_secs:
        assert 3 <= len(s["concepts"]) <= 8 and s["checkpoint_id"]
    by_id = {i["id"]: i for i in road["items"]}
    assert by_id[python_secs[0]["checkpoint_id"]]["kind"] == "checkpoint"
    # the next section is locked until the first checkpoint is passed
    later = [i for i in road["items"] if i["section"] == python_secs[1]["number"] and i["kind"] == "learn"]
    assert later and all(i["locked"] for i in later)
    r = client.post("/api/checks", json={"item_id": later[0]["id"]}, headers=h)
    assert r.status_code == 403 and r.json()["error"] == "section_locked"
    # the checkpoint asks about its own section's topics, with coding tasks because Python runs in the browser
    for c in python_secs[0]["concepts"]:
        item = next(i for i in road["items"] if i["concept_id"] == c and i["kind"] == "learn")
        assert clear_topic(client, h, db, item["id"])["result"]["passed"]
    check = client.post("/api/checks", json={"item_id": python_secs[0]["checkpoint_id"]}, headers=h).json()
    concepts = {q["concept"] for q in check["questions"] if q["type"] != "coding"}
    assert concepts <= set(python_secs[0]["concepts"]) and len(concepts) >= 3
    assert any(q["type"] == "coding" for q in check["questions"])
    _answer_all(client, h, db, check, skip_code=False)
    client.post(f"/api/checks/{check['id']}/finish", headers=h)
    road = client.get(f"/api/roadmap?goal_id={road['goal_id']}", headers=h).json()
    assert not any(i["locked"] for i in road["items"] if i["section"] == python_secs[1]["number"])


def test_the_tutor_gets_only_its_section_and_a_progress_note_and_keeps_to_it(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    road = _python_roadmap(client, h)
    first, second = [s for s in road["sections"] if s["technology_id"] == "python"][:2]
    here = first["concepts"][0]
    ctx = client.get(f"/api/studio/context?concept_id={here}", headers=h).json()
    assert ctx["section"]["number"] == first["number"] and [t["id"] for t in ctx["section"]["topics"]] == first["concepts"]
    assert all(t["why"] for t in ctx["section"]["topics"]) and any(n.startswith("Pace:") for n in ctx["progress_note"])
    later = next(t for t in ctx["roadmap_topics"] if t["id"] == second["concepts"][0])
    ask = lambda m: client.post("/api/studio/tutor", headers=h, json={"concept_id": here, "message": m}).json()["reply"]  # noqa: E731
    reply = ask(f"can you explain {later['name'].lower()}?")
    assert reply.startswith("**Coming later:**") and f"section {second['number']}" in reply
    assert ask("teach me kubernetes and docker please").startswith("**Different stack:**")
    # a weak topic shows up in the progress note
    item = next(i for i in road["items"] if i["concept_id"] == here and i["kind"] == "learn")
    check = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    _answer_all(client, h, db, check, right=False)
    client.post(f"/api/checks/{check['id']}/finish", headers=h)
    note = client.get(f"/api/studio/context?concept_id={here}", headers=h).json()["progress_note"]
    assert any(n.startswith("Weak:") for n in note)


def test_a_finished_check_reaches_the_coach_agent_with_its_weak_topics(client, as_user, db):
    from sqlalchemy import select
    from app.db.models import EventLog
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    check = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    _answer_all(client, h, db, check, right=False)
    res = client.post(f"/api/checks/{check['id']}/finish", headers=h).json()["result"]
    db.expire_all()
    ev = db.scalar(select(EventLog).where(EventLog.topic == "check.finished", EventLog.handled_by.is_(None)))
    assert ev and ev.payload["passed"] is False and ev.payload["check_id"] == check["id"]
    assert set(ev.payload["concepts"]) == {t["concept_id"] for t in res["topics"] if t["label"] != "strong"}
    handled = set(db.scalars(select(EventLog.handled_by).where(EventLog.event_id == ev.event_id,
                                                               EventLog.handled_by.is_not(None))))
    assert {"coach", "analytics"} <= handled
    # the coach actually finds a weakness from the failed check's answers
    # the coach really acts on the failed answers: a topic with 2+ wrong answers gets an intervention
    from app.db.models import Intervention
    helped = {i.concept_id for i in db.scalars(select(Intervention).where(Intervention.user_id == ev.user_id))}
    assert helped & set(ev.payload["concepts"])


def test_checks_are_proctored_and_record_integrity_events(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    item = _first(_python_roadmap(client, h))
    check = client.post("/api/checks", json={"item_id": item["id"]}, headers=h).json()
    assert check["integrity"]["total"] == 0
    for kind in ("tab_hidden", "paste_blocked", "window_blur"):
        assert client.post(f"/api/checks/{check['id']}/integrity", json={"kind": kind}, headers=h).status_code == 200
    assert client.post(f"/api/checks/{check['id']}/integrity", json={"kind": "nonsense"}, headers=h).status_code == 422
    # another learner cannot write to it
    other = as_user("student@demo.talentpath.dev")
    assert client.post(f"/api/checks/{check['id']}/integrity", json={"kind": "tab_hidden"}, headers=other).status_code == 403
    _answer_all(client, h, db, check)
    out = client.post(f"/api/checks/{check['id']}/finish", headers=h).json()
    assert out["integrity"]["total"] == 3 and out["integrity"]["left_assessment"] == 2
    # the score is not changed by the events, and a finished check takes no more events
    assert out["result"]["passed"]
    assert client.post(f"/api/checks/{check['id']}/integrity", json={"kind": "tab_hidden"}, headers=h).status_code == 409


def test_practice_quiz_has_a_pool_and_output_questions_are_marked_right(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    ctx = client.get("/api/studio/context?concept_id=python.lists", headers=h)
    assert ctx.status_code == 200, ctx.text
    quiz = ctx.json()["quiz"]
    assert len(quiz) >= 5 and len({q["id"] for q in quiz}) == len(quiz)
    out = next(q for q in quiz if q["type"] == "output")
    assert "What does this code print?" in out["prompt"] and len(set(out["options"])) == len(out["options"])
    from app.core import assessment
    key = assessment.get_item(None, out["id"])["answer"]
    assert client.post("/api/studio/quiz", json={"item_id": out["id"], "choice": key}, headers=h).json()["correct"]
    assert not client.post("/api/studio/quiz", json={"item_id": out["id"], "choice": (key + 1) % 4}, headers=h).json()["correct"]
