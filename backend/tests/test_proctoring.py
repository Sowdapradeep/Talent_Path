"""Proctoring log for the independent assessment and its viva, and ending the viva early (C07, C13, C14)."""
from tests.test_verification_flow import _good, _pass_assessment


def _start(client, h):
    return client.post("/api/assessments", json={"technology_id": "python"}, headers=h).json()


def test_integrity_events_are_recorded_and_flagged(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    for kind in ("tab_hidden", "paste_blocked", "fullscreen_exit", "window_blur"):
        out = client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": kind}, headers=h)
        assert out.status_code == 200, out.text
    body = out.json()
    assert body["counts"]["paste_blocked"] == 1 and body["left_assessment"] == 3 and body["flagged"] is True
    assert client.get(f"/api/assessments/{s['id']}", headers=h).json()["integrity"]["total"] == 4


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
