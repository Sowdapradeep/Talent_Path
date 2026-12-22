"""Messages to the people you manage, the inbox, and the follow-up list with one-click nudges."""
from datetime import timedelta

from sqlalchemy import select

from app.core import messages
from app.db.models import AssessmentSession, Evidence, User, VerifiedSkill, utcnow

MENTOR, STUDENT, OTHER_STUDENT = "mentor@demo.talentpath.dev", "student@demo.talentpath.dev", "student3@demo.talentpath.dev"


def _user(db, email):
    return db.scalar(select(User).where(User.email == email))


def test_mentor_messages_their_students_who_read_it_in_their_inbox(client, db, as_user):
    m = as_user(MENTOR)
    audience = client.get("/api/messages/audience", headers=m).json()
    assert audience and {p["role"] for p in audience} == {"student"}
    ids = [p["id"] for p in audience]
    r = client.post("/api/messages", json={"subject": "Checkpoint this week", "body": "Finish the Python checkpoint by Friday.",
                                           "user_ids": ids[:1], "email": False}, headers=m)
    assert r.status_code == 201 and r.json()["recipients"] == 1, r.text

    reader = next(p for p in audience if p["id"] == ids[0])
    s = as_user(reader["email"])
    assert client.get("/api/messages/unread", headers=s).json()["unread"] == 1
    box = client.get("/api/messages/inbox", headers=s).json()
    assert box[0]["subject"] == "Checkpoint this week" and box[0]["from"]["role"] == "mentor" and not box[0]["read"]
    assert client.post(f"/api/messages/{box[0]['id']}/read", headers=s).status_code == 204
    assert client.get("/api/messages/unread", headers=s).json()["unread"] == 0
    sent = client.get("/api/messages/sent", headers=m).json()
    assert sent[0]["recipients"] == 1 and sent[0]["read"] == 1


def test_everyone_option_and_scope_rules(client, db, as_user):
    m = as_user(MENTOR)
    everyone = client.post("/api/messages", json={"subject": "Hello class", "body": "Welcome!", "email": False}, headers=m)
    assert everyone.status_code == 201
    assert everyone.json()["recipients"] == len(client.get("/api/messages/audience", headers=m).json())
    # another college's student, and a manager's associate, are out of a mentor's reach
    outsider = _user(db, "associate@demo.talentpath.dev")
    r = client.post("/api/messages", json={"subject": "x", "body": "y", "user_ids": [outsider.id], "email": False}, headers=m)
    assert r.status_code == 403
    # learners cannot send messages at all
    s = as_user(STUDENT)
    assert client.post("/api/messages", json={"subject": "x", "body": "y", "email": False}, headers=s).status_code == 403
    assert client.get("/api/messages/follow-up", headers=s).status_code == 403
    # but someone else's message cannot be marked read
    msg_id = everyone.json()["id"]
    assert client.post(f"/api/messages/{msg_id}/read", headers=as_user("manager@demo.talentpath.dev")).status_code == 404


def test_daily_limit(client, as_user, monkeypatch):
    monkeypatch.setattr(messages, "MAX_PER_DAY", 2)
    m = as_user(MENTOR)
    for _ in range(2):
        assert client.post("/api/messages", json={"subject": "s", "body": "b", "email": False}, headers=m).status_code == 201
    r = client.post("/api/messages", json={"subject": "s", "body": "b", "email": False}, headers=m)
    assert r.status_code == 409 and r.json()["error"] == "daily_limit"


def test_follow_up_lists_stalled_learners_and_nudges_once_a_day(client, db, as_user):
    mentor = _user(db, MENTOR)
    students = [u for u in messages.audience(db, mentor)]
    stalled, failing, fine = students[0], students[1], students[2] if len(students) > 2 else None
    now = utcnow()
    db.query(Evidence).filter(Evidence.user_id.in_([s.id for s in students])).delete(synchronize_session=False)
    db.add(Evidence(user_id=stalled.id, verb="answered", source="quiz", created_at=now - timedelta(days=12)))
    db.add(Evidence(user_id=failing.id, verb="answered", source="quiz", created_at=now - timedelta(hours=2)))
    db.add(AssessmentSession(user_id=failing.id, kind="topic_check", status="completed", completed_at=now - timedelta(days=1),
                             state={"title": "Checkpoint 1: Python basics"}, result={"passed": False, "score": 0.5}))
    for met in (False, False):
        db.add(VerifiedSkill(user_id=failing.id, technology_id="python", met=met, level=1, score=0.4))
    if fine:
        db.add(Evidence(user_id=fine.id, verb="answered", source="quiz", created_at=now - timedelta(hours=1)))
    db.commit()

    h = as_user(MENTOR)
    rows = {r["user"]["id"]: r for r in client.get("/api/messages/follow-up", headers=h).json()}
    assert [x["code"] for x in rows[stalled.id]["reasons"]] == ["inactive"]
    assert "12 days" in rows[stalled.id]["reasons"][0]["text"]
    assert {x["code"] for x in rows[failing.id]["reasons"]} == {"failed_check", "viva_failures"}
    assert "Checkpoint 1: Python basics (50%)" in rows[failing.id]["reasons"][0]["text"]
    if fine:
        assert fine.id not in rows

    first = client.post(f"/api/messages/follow-up/{failing.id}/nudge", headers=h)
    assert first.status_code == 201, first.text
    again = client.post(f"/api/messages/follow-up/{failing.id}/nudge", headers=h)
    assert again.status_code == 409 and again.json()["error"] == "nudged_recently"
    if fine:
        assert client.post(f"/api/messages/follow-up/{fine.id}/nudge", headers=h).json()["error"] == "nothing_to_nudge"
    box = client.get("/api/messages/inbox", headers=as_user(failing.email)).json()
    assert box[0]["kind"] == "nudge" and "retake" in box[0]["body"] and "viva" in box[0]["body"]


def test_message_email_names_the_role_never_the_person():
    from app.core import emails
    subject, text = emails.message("mentor", "Week 3", "Please finish the checkpoint.", "https://x/messages")
    assert subject == "TalentPath: Week 3" and "from your mentor" in text and "https://x/messages" in text
    _, admin_text = emails.message("admin", "Maintenance", "Down on Sunday.", "https://x/messages")
    assert "the TalentPath administrators" in admin_text


def _make_admin(db):
    from app.api.security import hash_password
    from app.seed import DEMO_PASSWORD
    u = User(email="followadmin@demo.talentpath.dev", name="Admin Person", password_hash=hash_password(DEMO_PASSWORD), role="admin")
    db.add(u)
    db.commit()
    return u


def test_an_administrator_follows_up_managers_first_and_can_switch_to_others(client, db, as_user):
    _make_admin(db)
    manager = _user(db, "manager@demo.talentpath.dev")
    h = as_user("followadmin@demo.talentpath.dev")
    # signing in the test admin does not touch the manager; make the manager inactive for 10 days
    from app.db.models import UserActivity
    row = db.get(UserActivity, manager.id)
    if row is None:
        row = UserActivity(user_id=manager.id)
        db.add(row)
    row.last_login_at = utcnow() - timedelta(days=10)
    db.commit()

    default = client.get("/api/messages/follow-up", headers=h).json()
    assert default and {r["user"]["role"] for r in default} == {"manager"}
    mine = next(r for r in default if r["user"]["id"] == manager.id)
    assert any(x["code"] == "lead_inactive" and "10 days" in x["text"] for x in mine["reasons"])
    learners = client.get("/api/messages/follow-up?scope=learners", headers=h)
    assert learners.status_code == 200 and {r["user"]["role"] for r in learners.json()} <= {"student", "associate"}
    assert client.get("/api/messages/follow-up?scope=mentors", headers=h).status_code == 200
    assert client.get("/api/messages/follow-up?scope=everyone", headers=h).status_code == 422

    sent = client.post(f"/api/messages/follow-up/{manager.id}/nudge", headers=h)
    assert sent.status_code == 201, sent.text
    box = client.get("/api/messages/inbox", headers=as_user("manager@demo.talentpath.dev")).json()
    assert box[0]["subject"] == "Your team on TalentPath" and "signed in" in box[0]["body"]


def test_a_new_query_rings_the_admin_bell_and_a_reply_rings_the_asker(client, db, as_user):
    _make_admin(db)
    s = as_user(STUDENT)
    q = client.post("/api/queries", json={"subject": "Roadmap empty", "body": "Nothing shows.", "category": "learning"}, headers=s)
    assert q.status_code == 201, q.text
    a = as_user("followadmin@demo.talentpath.dev")
    notes = client.get("/api/notifications?latest=true", headers=a).json()
    new = [n for n in notes if n["topic"] == "query.new"]
    assert new and new[-1]["payload"]["subject"] == "Roadmap empty" and not new[-1]["read"]
    assert client.post("/api/notifications/read", headers=a).status_code == 200
    assert all(n["read"] for n in client.get("/api/notifications?latest=true", headers=a).json())

    client.post(f"/api/queries/{q.json()['id']}/messages", json={"body": "Fixed now."}, headers=a)
    mine = client.get("/api/notifications?latest=true", headers=s).json()
    assert any(n["topic"] == "query.reply" and n["payload"]["from_role"] == "admin" and not n["read"] for n in mine)


def test_recipients_hear_about_an_announcement_at_once_without_its_text(client, db, as_user, app):
    m = as_user(MENTOR)
    reader = client.get("/api/messages/audience", headers=m).json()[0]
    assert client.post("/api/messages", json={"subject": "Private subject", "body": "private words", "user_ids": [reader["id"]],
                                              "email": False}, headers=m).status_code == 201
    note = next(n for n in app.state.runtime.notifications(reader["id"]) if n["topic"] == "message.received")
    assert note["payload"]["from_id"] == _user(db, MENTOR).id
    assert "private words" not in str(note["payload"]) and "Private subject" not in str(note["payload"])
