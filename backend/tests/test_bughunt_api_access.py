"""Bug hunt (API): access control, account identity and session handling."""
from sqlalchemy import select

from app.core import accounts
from app.db.models import AssessmentSession, Submission, User, VerifiedSkill, VivaSession


def _uid(db, email):
    return db.scalar(select(User).where(User.email == email)).id


def _a2a(topic, payload):
    return {"jsonrpc": "2.0", "id": 1, "method": "message/send",
            "params": {"message": {"role": "user", "parts": [{"kind": "data", "data": {
                "topic": topic, "payload": payload}}]}}}


def _completed_viva_of(db, user_id):
    s = AssessmentSession(user_id=user_id, kind="independent", technology_id="python", status="completed",
                          state={"problems": [], "submissions": {}}, result={"score": 1.0})
    db.add(s)
    db.flush()
    sub = Submission(user_id=user_id, session_id=s.id, problem_id="p", language="python", code="print(1)",
                     passed=1, total=1, mode="assessment", result={"score": 1.0})
    db.add(sub)
    db.flush()
    v = VivaSession(user_id=user_id, assessment_id=s.id, submission_id=sub.id, status="completed", plan=[],
                    transcript=[], score=1.0)
    db.add(v)
    db.commit()
    return s.id, v.id


def test_a2a_cannot_verify_a_skill_from_someone_elses_assessment(client, db, as_user):
    victim = _uid(db, "student2@demo.talentpath.dev")
    attacker = _uid(db, "student@demo.talentpath.dev")
    aid, vid = _completed_viva_of(db, victim)
    r = client.post("/a2a/assessment", json=_a2a("viva.completed", {"assessment_id": aid, "viva_id": vid}),
                    headers=as_user("student@demo.talentpath.dev"))
    assert r.status_code in (403, 404), r.text
    db.expire_all()
    assert db.scalar(select(VerifiedSkill).where(VerifiedSkill.user_id == attacker)) is None


def test_a2a_owner_may_still_address_their_own_records(client, db, as_user):
    me = _uid(db, "student@demo.talentpath.dev")
    aid, vid = _completed_viva_of(db, me)
    r = client.post("/a2a/assessment", json=_a2a("viva.completed", {"assessment_id": aid, "viva_id": vid}),
                    headers=as_user("student@demo.talentpath.dev"))
    assert r.status_code == 200 and r.json()["result"]["status"]["state"] == "completed", r.text


def test_a2a_malformed_messages_are_client_errors_not_500(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    bad = [
        {"jsonrpc": "2.0", "id": 1, "method": "message/send", "params": "x"},
        {"jsonrpc": "2.0", "id": 1, "method": "message/send", "params": {"message": {"parts": [{"kind": "data", "data": "x"}]}}},
        {"jsonrpc": "2.0", "id": 1, "method": "message/send", "params": {"message": {"parts": ["x"]}}},
        _a2a("viva.completed", {}),  # payload keys the agent needs are missing
        _a2a("viva.completed", "x"),
    ]
    for body in bad:
        r = client.post("/a2a/assessment", json=body, headers=h)
        assert r.status_code < 500, (body, r.status_code, r.text)


def test_old_sessions_end_when_the_password_is_reset(client, db, as_user):
    old = as_user("associate@demo.talentpath.dev")
    assert client.get("/api/me", headers=old).status_code == 200
    raw = accounts.create_reset(db, db.scalar(select(User).where(User.email == "associate@demo.talentpath.dev")))
    db.commit()
    r = client.post("/api/auth/reset", json={"token": raw, "password": "brand-new-pass1"})
    assert r.status_code == 200
    assert client.get("/api/me", headers=old).status_code == 401
    assert client.get("/api/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).status_code == 200


def test_requesting_a_reset_does_not_end_sessions(client, db, as_user):
    h = as_user("associate@demo.talentpath.dev")
    accounts.create_reset(db, db.scalar(select(User).where(User.email == "associate@demo.talentpath.dev")))
    db.commit()
    assert client.get("/api/me", headers=h).status_code == 200


def test_register_refuses_an_email_that_differs_only_in_case(client):
    r = client.post("/api/auth/register", json={"email": "Student@Demo.Talentpath.dev", "name": "Dup",
                                                "password": "pass1234", "role": "associate"})
    assert r.status_code == 409, r.text
    r = client.post("/api/auth/register", json={"email": "New.Person@X.example", "name": "New", "password": "pass1234",
                                                "role": "associate"})
    assert r.status_code == 201 and r.json()["user"]["email"] == "new.person@x.example"
    assert client.post("/api/auth/login", json={"email": "NEW.person@x.example", "password": "pass1234"}).status_code == 200


def test_invite_refuses_an_existing_account_with_different_case(client, db):
    db.add(User(email="Mixed.Case@Virtusa.example", name="Mixed", password_hash="x", role="associate"))
    db.commit()
    raw = accounts.bootstrap_admin(db, "root@virtusa.example")
    db.commit()
    tok = client.post(f"/api/invites/token/{raw}/accept",
                      json={"name": "Root", "password": "root-pass-1", "consent": True}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    r = client.post("/api/invites", json={"email": "mixed.case@virtusa.example", "role": "associate"}, headers=h)
    assert r.status_code == 409, r.text


def test_open_websocket_ends_when_access_is_removed(client, db, monkeypatch):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    from app.api import ws as ws_module
    from app.db.models import AccountStatus
    from app.seed import DEMO_PASSWORD
    from threading import Event
    checked = Event()
    original = ws_module._user_id
    def record_check(app, token):
        result = original(app, token)
        checked.set()
        return result
    monkeypatch.setattr(ws_module, "_user_id", record_check)
    monkeypatch.setattr(ws_module, "RECHECK_EVERY", 1)
    token = client.post("/api/auth/login", json={"email": "student4@demo.talentpath.dev",
                                                  "password": DEMO_PASSWORD}).json()["token"]
    uid = _uid(db, "student4@demo.talentpath.dev")
    with client.websocket_connect("/ws") as ws:
        ws.send_text(token)
        assert checked.wait(2)
        db.add(AccountStatus(user_id=uid, disabled_by=uid))
        db.commit()
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
