"""Two-way conversations along the reporting chain: who may write to whom, threads, read state and the badge."""
from sqlalchemy import select

from app.api.security import hash_password
from app.core import chat
from app.db.models import User
from app.seed import DEMO_PASSWORD

STUDENT, STUDENT2, OTHER_COLLEGE_STUDENT = "student@demo.talentpath.dev", "student2@demo.talentpath.dev", "student3@demo.talentpath.dev"
MENTOR, MENTOR3, MANAGER, ASSOCIATE = ("mentor@demo.talentpath.dev", "mentor2@demo.talentpath.dev",
                                        "manager@demo.talentpath.dev", "associate@demo.talentpath.dev")


def _user(db, email):
    return db.scalar(select(User).where(User.email == email))


def _admin(db):
    u = User(email="chatadmin@demo.talentpath.dev", name="Admin Person", password_hash=hash_password(DEMO_PASSWORD), role="admin")
    db.add(u)
    db.commit()
    return u


def _emails(client, headers):
    r = client.get("/api/chat/contacts", headers=headers)
    assert r.status_code == 200, r.text
    return {p["id"] for p in r.json()}


def test_contacts_follow_the_chain_up_and_down(client, db, as_user):
    admin = _admin(db)
    ids = {e: _user(db, e).id for e in (STUDENT, STUDENT2, OTHER_COLLEGE_STUDENT, MENTOR, MENTOR3, MANAGER, ASSOCIATE)}
    student = _emails(client, as_user(STUDENT))
    assert ids[MENTOR] in student                       # up: the mentor of their college
    assert ids[STUDENT2] not in student                 # never sideways
    assert ids[MENTOR3] not in student and ids[MANAGER] not in student and admin.id not in student
    mentor = _emails(client, as_user(MENTOR))
    assert {ids[STUDENT], ids[STUDENT2], ids[MANAGER]} <= mentor   # down to students, up to the granted manager
    assert ids[OTHER_COLLEGE_STUDENT] not in mentor and ids[ASSOCIATE] not in mentor and admin.id not in mentor
    associate = _emails(client, as_user(ASSOCIATE))
    assert ids[MANAGER] in associate and ids[MENTOR] not in associate and admin.id not in associate
    manager = _emails(client, as_user(MANAGER))
    assert {ids[ASSOCIATE], ids[MENTOR], admin.id} <= manager and ids[STUDENT] not in manager
    everyone = _emails(client, as_user("chatadmin@demo.talentpath.dev"))
    assert set(ids.values()) <= everyone


def test_contacts_carry_the_college_for_the_admin_filters(client, db, as_user):
    from app.db.models import College
    _admin(db)
    people = client.get("/api/chat/contacts", headers=as_user("chatadmin@demo.talentpath.dev")).json()
    student = _user(db, STUDENT)
    row = next(p for p in people if p["id"] == student.id)
    assert row["college"] == db.get(College, student.college_id).name
    assert next(p for p in people if p["id"] == _user(db, MANAGER).id)["college"] is None   # no college of their own

def test_student_writes_to_mentor_who_replies_in_the_same_thread(client, db, as_user):
    s, m = as_user(STUDENT), as_user(MENTOR)
    student_id, mentor_id = _user(db, STUDENT).id, _user(db, MENTOR).id
    r = client.post(f"/api/chat/{mentor_id}", json={"body": "  Can you check my roadmap?  "}, headers=s)
    assert r.status_code == 201, r.text
    assert r.json()["mine"] and r.json()["body"] == "Can you check my roadmap?"
    assert client.get("/api/messages/unread", headers=m).json()["unread"] == 1      # the Messages badge counts chats
    convo = client.get("/api/chat/conversations", headers=m).json()
    assert convo[0]["person"]["id"] == student_id and convo[0]["unread"] == 1 and convo[0]["can_reply"]
    t = client.get(f"/api/chat/{student_id}", headers=m).json()                     # opening it marks it read
    assert [x["body"] for x in t["messages"]] == ["Can you check my roadmap?"] and not t["messages"][0]["mine"]
    assert client.get("/api/messages/unread", headers=m).json()["unread"] == 0
    assert client.post(f"/api/chat/{student_id}", json={"body": "Yes, after class."}, headers=m).status_code == 201
    t = client.get(f"/api/chat/{mentor_id}", headers=s).json()
    assert [(x["mine"], x["body"]) for x in t["messages"]] == [(True, "Can you check my roadmap?"), (False, "Yes, after class.")]
    assert t["messages"][0]["read"]                                                 # the mentor has read it


def test_out_of_chain_is_refused_but_a_received_message_can_be_answered(client, db, as_user):
    admin = _admin(db)
    s = as_user(STUDENT)
    student = _user(db, STUDENT)
    for target in (STUDENT2, MANAGER, OTHER_COLLEGE_STUDENT):
        r = client.post(f"/api/chat/{_user(db, target).id}", json={"body": "hi"}, headers=s)
        assert r.status_code == 403 and r.json()["error"] == "user_out_of_scope"
    assert client.get(f"/api/chat/{_user(db, STUDENT2).id}", headers=s).status_code == 403
    assert client.post(f"/api/chat/{admin.id}", json={"body": "hi"}, headers=s).status_code == 403
    # an administrator writes to the student: the student may now answer
    assert client.post(f"/api/chat/{student.id}", json={"body": "Welcome!"}, headers=as_user("chatadmin@demo.talentpath.dev")).status_code == 201
    assert client.post(f"/api/chat/{admin.id}", json={"body": "Thank you"}, headers=s).status_code == 201
    assert client.post("/api/chat/999999", json={"body": "hi"}, headers=s).status_code == 404


def test_message_rules_and_daily_limit(client, db, as_user, monkeypatch):
    s = as_user(STUDENT)
    mentor_id = _user(db, MENTOR).id
    assert client.post(f"/api/chat/{mentor_id}", json={"body": "   "}, headers=s).status_code == 422
    assert client.post(f"/api/chat/{mentor_id}", json={"body": "x" * (chat.BODY_MAX + 1)}, headers=s).status_code == 422
    monkeypatch.setattr(chat, "MAX_PER_DAY", 2)
    for _ in range(2):
        assert client.post(f"/api/chat/{mentor_id}", json={"body": "hello"}, headers=s).status_code == 201
    r = client.post(f"/api/chat/{mentor_id}", json={"body": "hello"}, headers=s)
    assert r.status_code == 409 and r.json()["error"] == "daily_limit"


def test_the_recipient_is_notified_without_the_text(client, db, as_user, app):
    s = as_user(STUDENT)
    mentor = _user(db, MENTOR)
    assert client.post(f"/api/chat/{mentor.id}", json={"body": "private words"}, headers=s).status_code == 201
    items = app.state.runtime.notifications(mentor.id)
    note = next(n for n in items if n["topic"] == "chat.message")
    assert note["payload"]["from_id"] == _user(db, STUDENT).id and "private words" not in str(note["payload"])
