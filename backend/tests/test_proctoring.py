"""Proctoring log for the independent assessment and its viva, and ending the viva early (C07, C13, C14)."""
from tests.test_verification_flow import _good, _pass_assessment
from tests.conftest import reach_assessment


def _start(client, h):
    reach_assessment(client, h, "python")
    return client.post("/api/assessments", json={"technology_id": "python"}, headers=h).json()


def test_integrity_events_are_recorded_and_blocked_actions_do_not_count_as_leaving(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    for kind in ("paste_blocked", "copy_blocked", "context_menu_blocked", "tab_hidden"):
        out = client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": kind}, headers=h)
        assert out.status_code == 200, out.text
    body = out.json()
    assert body["counts"]["paste_blocked"] == 1 and body["left_assessment"] == 1 and body["flagged"] is False
    assert body["left_in_assessment"] == 1 and body["leave_limit"] == 2 and body["ended"] is False
    session = client.get(f"/api/assessments/{s['id']}", headers=h).json()
    assert session["status"] == "open" and session["integrity"]["total"] == 4


def test_leaving_the_assessment_twice_ends_it_without_a_viva(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    first = client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": "tab_hidden"}, headers=h).json()
    assert first["ended"] is False and first["left_in_assessment"] == 1
    second = client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": "fullscreen_exit"}, headers=h).json()
    assert second["ended"] is True and second["left_in_assessment"] == 2
    session = client.get(f"/api/assessments/{s['id']}", headers=h).json()
    assert session["status"] == "completed" and session["viva_id"] is None
    assert session["result"]["counted"] is False and session["result"]["ended"] == "left_limit"
    assert session["result"]["score"] == 0.0
    # the attempt is over: no more events, submissions or finishing
    assert client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": "tab_hidden"}, headers=h).status_code == 409
    assert client.post(f"/api/assessments/{s['id']}/finish", headers=h).status_code == 409
    # and a new attempt can be started
    again = _start(client, h)
    assert again["id"] != s["id"] and again["status"] == "open"


def test_unknown_event_and_someone_elses_assessment_are_refused(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    assert client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": "nap"}, headers=h).status_code == 422
    other = as_user("student@demo.talentpath.dev")
    assert client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": "tab_hidden"},
                       headers=other).status_code == 403


def test_ending_the_viva_early_scores_unanswered_questions_zero_and_keeps_integrity(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    fin = _pass_assessment(client, h)
    sid, vid = fin["id"], fin["viva_id"]
    # the viva is still proctored: events are accepted while it is open
    assert client.post(f"/api/assessments/{sid}/integrity", json={"kind": "tab_hidden"}, headers=h).status_code == 200
    v = client.get(f"/api/viva/{vid}", headers=h).json()
    client.post(f"/api/viva/{vid}/answer", json={"text": _good(v["current_question"])}, headers=h)
    out = client.post(f"/api/viva/{vid}/end", headers=h).json()
    assert out["done"] is True and out["score"] < 0.5
    rep = out["verification"]
    assert rep is not None and rep["met"] is False
    assert rep["integrity"]["counts"] == {"tab_hidden": 1}
    v = client.get(f"/api/viva/{vid}", headers=h).json()
    assert v["status"] == "completed" and v["current_question"] is None and v["transcript"][-1]["kind"] == "ended"
    # nothing is open any more
    assert client.post(f"/api/viva/{vid}/end", headers=h).status_code == 409
    assert client.post(f"/api/assessments/{sid}/integrity", json={"kind": "tab_hidden"}, headers=h).status_code == 409


def test_run_shows_only_the_examples_and_saves_nothing(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    p = s["problems"][0]
    r = client.post(f"/api/assessments/{s['id']}/run", json={"problem_id": p["id"], "code": p["starter"]}, headers=h)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["total"] == len(p["tests"]) and all(not t["hidden"] for t in out["tests"])
    assert all(t["expected"] is not None for t in out["tests"])
    # running is not submitting
    assert client.post(f"/api/assessments/{s['id']}/finish", headers=h).status_code == 422


def test_run_on_my_own_inputs_shows_what_the_program_returns_and_prints(client, as_user):
    from tests.test_verification_flow import reference_code
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    p = s["problems"][0]
    sample = p["tests"][0]
    name = sample["names"][0]
    # the reference solution, plus a print, so both the returned value and the printed text show
    code = reference_code(p) + "\nprint('loaded')\n"
    own_input = sample["input"].replace(sample["input"].split(" = ", 1)[1], '"abc"' if isinstance(sample["args"][0], str) else "7", 1)
    r = client.post(f"/api/assessments/{s['id']}/run",
                    json={"problem_id": p["id"], "code": code, "inputs": [own_input, sample["input"]]}, headers=h)
    assert r.status_code == 200, r.text
    out = r.json()
    own, example = out["tests"]
    # the learner's own input: no expected value, it only has to run; what it returned is shown
    assert own["input"].startswith(f"{name} = ") and own["expected"] is None and own["actual"] is not None and own["passed"]
    # an input equal to an example is checked against that example's expected value
    assert example["expected"] == sample["output"] and example["passed"] is True
    assert "loaded" in out["stdout"]  # printed at the top level, outside the function, is shown too
    # a badly written input is explained
    bad = client.post(f"/api/assessments/{s['id']}/run",
                      json={"problem_id": p["id"], "code": code, "inputs": ["just text"]}, headers=h)
    assert bad.status_code == 422 and "name = value" in bad.json()["message"]
    # limits: at most 5 cases, each of reasonable size
    too_many = client.post(f"/api/assessments/{s['id']}/run",
                           json={"problem_id": p["id"], "code": code, "inputs": [sample["input"]] * 6}, headers=h)
    assert too_many.status_code == 422
    too_big = client.post(f"/api/assessments/{s['id']}/run",
                          json={"problem_id": p["id"], "code": code, "inputs": ["x" * 10_001]}, headers=h)
    assert too_big.status_code == 422


def test_a_proctoring_event_saved_at_the_same_time_does_not_drop_a_submission(client, db, as_user):
    """The tester's bug: Submit and a 'left the window' event overlapped, and the event's save erased the
    submission, so End assessment said 'Submit at least one solution'."""
    from app.core import assessment as core
    from app.db.models import AssessmentSession, User
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    stale = db.get(AssessmentSession, s["id"])  # the event request read the state before the submit saved
    _ = stale.state
    p = s["problems"][0]
    assert client.post(f"/api/assessments/{s['id']}/submit", json={"problem_id": p["id"], "code": p["starter"]},
                       headers=h).status_code == 200
    core.record_integrity(db, db.get(User, stale.user_id), stale, "window_blur", "assessment")
    db.commit()
    now = client.get(f"/api/assessments/{s['id']}", headers=h).json()
    assert now["integrity"]["total"] == 1
    assert client.post(f"/api/assessments/{s['id']}/finish", headers=h).status_code == 200
