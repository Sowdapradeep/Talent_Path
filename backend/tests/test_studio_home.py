"""Several goals in progress at once, each with its own roadmap; Studio home and resuming (C09, C10)."""
from tests.test_topic_checks import clear_topic


def _goal(client, h, **body):
    r = client.post("/api/goals", json=body, headers=h)
    assert r.status_code == 201, r.text
    client.post(f"/api/roadmap/regenerate?goal_id={r.json()['id']}", headers=h)
    return r.json()


def test_overview_without_a_goal_has_no_goals(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    out = client.get("/api/studio/overview", headers=h).json()
    assert out["goals"] == [] and out["earlier"] == []


def test_overview_shows_each_goal_with_its_roadmap_and_recent_topics(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    _goal(client, h, entry_option="technology", technology_ids=["python"])
    out = client.get("/api/studio/overview", headers=h).json()
    [g] = out["goals"]
    road = g["roadmap"]
    assert g["label"] == "Python" and road["next"]["concept_id"]
    assert [t["technology_id"] for t in road["tracks"]] == ["python"]
    cid = road["next"]["concept_id"]
    ctx = client.get(f"/api/studio/context?concept_id={cid}", headers=h).json()
    item = ctx["quiz"][0]
    assert client.post("/api/studio/quiz", json={"item_id": item["id"], "choice": 0}, headers=h).status_code == 200
    recent = client.get("/api/studio/overview", headers=h).json()["recent"]
    assert recent[0]["concept_id"] == cid and recent[0]["technology"] == "Python"


def test_goals_run_side_by_side_with_separate_roadmaps_sharing_the_day(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    py = _goal(client, h, entry_option="technology", technology_ids=["python"])
    js = _goal(client, h, entry_option="technology", technology_ids=["javascript"])
    goals = client.get("/api/goals", headers=h).json()
    assert {g["id"] for g in goals} == {py["id"], js["id"]}

    rm = client.get("/api/roadmaps", headers=h).json()
    by_goal = {r["goal"]["label"]: r for r in rm["roadmaps"]}
    assert set(by_goal) == {"Python", "JavaScript"}
    assert {i["technology_id"] for i in by_goal["Python"]["items"]} == {"python"}
    js_techs = {i["technology_id"] for i in by_goal["JavaScript"]["items"]}
    assert "javascript" in js_techs and "python" not in js_techs  # prerequisites like HTML/CSS may be included
    # the learner's daily time is split between the two roadmaps
    assert all(abs(r["daily_hours"] - rm["daily_hours"] / 2) < 0.01 for r in rm["roadmaps"])
    assert rm["overall"]["total"] == sum(r["progress"]["total"] for r in rm["roadmaps"])
    # each roadmap can be read on its own
    assert client.get(f"/api/roadmap?goal_id={py['id']}", headers=h).json()["goal"]["label"] == "Python"
    # choosing a goal already in progress does not start it twice
    again = client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    assert again.status_code == 200 and again.json()["existing"] is True and again.json()["id"] == py["id"]

    # stopping one gives its time back to the other
    assert client.post(f"/api/goals/{js['id']}/stop", headers=h).status_code == 200
    rm = client.get("/api/roadmaps", headers=h).json()
    assert [r["goal"]["label"] for r in rm["roadmaps"]] == ["Python"]
    assert abs(rm["roadmaps"][0]["daily_hours"] - rm["daily_hours"]) < 0.01
    out = client.get("/api/studio/overview", headers=h).json()
    assert [g["label"] for g in out["goals"]] == ["Python"] and [g["label"] for g in out["earlier"]] == ["JavaScript"]


def test_a_shared_topic_is_learned_once(client, as_user, db):
    h = as_user("student2@demo.talentpath.dev")
    _goal(client, h, entry_option="technology", technology_ids=["python"])
    _goal(client, h, entry_option="role", role_id="ai-engineer")
    rm = client.get("/api/roadmaps", headers=h).json()["roadmaps"]
    py = next(r for r in rm if r["goal"]["label"] == "Python")
    item = next(i for i in py["items"] if i["kind"] == "learn")
    other = next(r for r in rm if r["goal"]["label"] != "Python")
    assert any(i["concept_id"] == item["concept_id"] for i in other["items"]), "test needs a shared topic"
    assert clear_topic(client, h, db, item["id"])["result"]["passed"]
    other = client.get(f"/api/roadmap?goal_id={other['goal_id']}", headers=h).json()
    assert all(i["status"] == "done" for i in other["items"] if i["concept_id"] == item["concept_id"] and i["kind"] == "learn")


def test_resume_a_stopped_goal(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    first = _goal(client, h, entry_option="technology", technology_ids=["python"])
    client.post(f"/api/goals/{first['id']}/stop", headers=h)
    out = client.get("/api/studio/overview", headers=h).json()
    assert out["goals"] == [] and [g["label"] for g in out["earlier"]] == ["Python"]
    out = client.post("/api/studio/resume", json={"goal_id": first["id"]}, headers=h).json()
    assert [g["label"] for g in out["goals"]] == ["Python"] and out["goals"][0]["roadmap"] is not None
    other = as_user("student@demo.talentpath.dev")
    assert client.post("/api/studio/resume", json={"goal_id": first["id"]}, headers=other).status_code == 403
    assert client.post(f"/api/goals/{first['id']}/stop", headers=other).status_code == 404
