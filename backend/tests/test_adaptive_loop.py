"""Coach → Tutor + Learning Path → mentor escalation (autonomous agent behaviour)."""
from app.core import policy

BROKEN = "word = input().strip()\ncounts = {}\nfor ch in word:\n    counts[ch] += 1\n"
FIXED = ("word = input().strip()\ncounts = {}\nfor ch in word:\n    counts[ch] = counts.get(ch, 0) + 1\n"
         "for ch in sorted(counts):\n    print(f'{ch}:{counts[ch]}')\n")


def _setup(client, h):
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    # skip the diagnostic for this test: build the roadmap directly
    client.post("/api/roadmap/regenerate", headers=h)


def _fail(client, h, n):
    for _ in range(n):
        r = client.post("/api/studio/run", json={"problem_id": "py.char-count", "code": BROKEN}, headers=h)
        assert r.status_code == 200
        assert r.json()["run"]["error_type"] == "KeyError"


def test_repeated_failures_trigger_intervention_and_roadmap_change(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    _setup(client, h)
    before = client.get("/api/roadmap", headers=h).json()["version"]
    _fail(client, h, policy.FAILED_RUNS_THRESHOLD)
    ctx = client.get("/api/studio/context", params={"concept_id": "python.dicts", "problem_id": "py.char-count"},
                     headers=h).json()
    assert len(ctx["interventions"]) == 1
    iv = ctx["interventions"][0]
    assert iv["strategy"] == "simpler_explanation"
    assert "KeyError" in iv["explanation"] and iv["exercise_id"]
    rm = client.get("/api/roadmap", headers=h).json()
    assert rm["version"] > before
    assert any(i["kind"] == "remediation" and i["concept_id"] == "python.dicts" for i in rm["items"])
    # strategy changes on the next intervention
    _fail(client, h, policy.FAILED_RUNS_THRESHOLD)
    ctx = client.get("/api/studio/context", params={"concept_id": "python.dicts"}, headers=h).json()
    assert [i["strategy"] for i in ctx["interventions"]][:2] == ["worked_example", "simpler_explanation"]
    # passing the targeted exercise resolves interventions (reassessment through practice)
    r = client.post("/api/studio/run", json={"problem_id": "py.char-count", "code": FIXED}, headers=h).json()
    assert r["run"]["passed"] == r["run"]["total"]
    ctx = client.get("/api/studio/context", params={"concept_id": "python.dicts"}, headers=h).json()
    assert all(i["status"] == "resolved" for i in ctx["interventions"])


def test_student_escalated_to_own_mentor_only(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    _setup(client, h)
    _fail(client, h, policy.FAILED_RUNS_THRESHOLD * (len(policy.TEACHING_STRATEGIES) + 1))
    own = client.get("/api/college/escalations", headers=as_user("mentor@demo.talentpath.dev")).json()
    assert len(own) == 1 and own[0]["concept_id"] == "python.dicts" and own[0]["evidence_count"] > 0
    other = client.get("/api/college/escalations", headers=as_user("mentor2@demo.talentpath.dev")).json()
    assert other == []
    fb = client.post(f"/api/college/escalations/{own[0]['id']}/feedback", json={"feedback": "Let's meet tomorrow"},
                     headers=as_user("mentor@demo.talentpath.dev"))
    assert fb.status_code == 200 and fb.json()["status"] == "resolved"


def test_tutor_uses_shared_context(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    _setup(client, h)
    _fail(client, h, 1)
    r = client.post("/api/studio/tutor", json={"concept_id": "python.dicts", "problem_id": "py.char-count",
                                               "message": "why does my code fail?"}, headers=h).json()
    assert "KeyError" in r["reply"] and r["grounding"]
    hint1 = client.post("/api/studio/hint", json={"concept_id": "python.dicts", "problem_id": "py.char-count"},
                        headers=h).json()
    hint2 = client.post("/api/studio/hint", json={"concept_id": "python.dicts", "problem_id": "py.char-count"},
                        headers=h).json()
    assert (hint1["level"], hint2["level"]) == (1, 2)
    assert FIXED not in hint2["hint"]


def test_weakness_adds_one_practice_step_and_needs_no_roadmap(client, as_user):
    # repeated weaknesses on the same topic add one open practice step, not one each time
    h = as_user("student@demo.talentpath.dev")
    _setup(client, h)
    _fail(client, h, policy.FAILED_RUNS_THRESHOLD)
    _fail(client, h, policy.FAILED_RUNS_THRESHOLD)
    rm = client.get("/api/roadmap", headers=h).json()
    assert sum(1 for i in rm["items"] if i["kind"] == "remediation" and i["concept_id"] == "python.dicts"
               and i["status"] != "done") == 1
    # a learner with no roadmap still gets the tutor's intervention, and nothing fails in the background
    h2 = as_user("student2@demo.talentpath.dev")
    _fail(client, h2, policy.FAILED_RUNS_THRESHOLD)
    ctx = client.get("/api/studio/context", params={"concept_id": "python.dicts"}, headers=h2).json()
    assert len(ctx["interventions"]) == 1
    rt = client.app.state.runtime
    assert not [d for d in getattr(rt.bus, "dead_letters", []) if d[1] == "learning-path"]
