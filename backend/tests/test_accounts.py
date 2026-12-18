"""Real-use accounts: invite-only access (admin -> managers, mentors, associates; mentor -> students),
password reset links, removing access, sign-in attempt limits, privacy consent, and the Groq backend."""
import dataclasses

import httpx
import pytest
from sqlalchemy import select

from app.ai import llm
from app.api.routes import auth as auth_routes
from app.core import accounts
from app.db.models import ConsentRecord, User


def _admin(client, db):
    raw = accounts.bootstrap_admin(db, "Admin@Virtusa.example")
    db.commit()
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Virtusa Admin", "password": "admin-pass-1",
                                                              "consent": True})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


def _accept(client, link, **extra):
    raw = link.rsplit("/", 1)[1]
    body = {"name": "New Person", "password": "new-pass-123", "consent": True, **extra}
    return client.post(f"/api/invites/token/{raw}/accept", json=body)


def test_admin_invites_mentor_who_invites_a_student(client, db):
    h, admin = _admin(client, db)
    assert admin["role"] == "admin" and admin["email"] == "admin@virtusa.example"
    college = client.post("/api/admin/colleges", json={"name": "Real Engineering College", "city": "Chennai"},
                          headers=h).json()
    assert college["is_synthetic"] is False

    inv = client.post("/api/invites", json={"email": "mentor@real.example", "role": "mentor",
                                            "college_id": college["id"]}, headers=h)
    assert inv.status_code == 201 and inv.json()["link"].startswith("http") and inv.json()["emailed"] is False
    details = client.get(f"/api/invites/token/{inv.json()['link'].rsplit('/', 1)[1]}").json()
    assert details == {**details, "email": "mentor@real.example", "role": "mentor", "college": "Real Engineering College"}
    m = _accept(client, inv.json()["link"], department="CSE")
    assert m.status_code == 201 and m.json()["user"]["college_id"] == college["id"]
    mh = {"Authorization": f"Bearer {m.json()['token']}"}

    # a mentor invites only students, always into their own college
    assert client.post("/api/invites", json={"email": "x@real.example", "role": "manager"}, headers=mh).status_code == 403
    s = client.post("/api/invites", json={"email": "student@real.example", "role": "student", "college_id": 1},
                    headers=mh).json()
    assert s["college_id"] == college["id"]
    st = _accept(client, s["link"], year_of_study=2)
    assert st.json()["user"]["role"] == "student" and st.json()["user"]["is_synthetic"] is False
    # an invite works once
    assert _accept(client, s["link"]).status_code == 404

    # the mentor sees and monitors the new student
    people = client.get("/api/people", headers=mh).json()
    assert [p["email"] for p in people] == ["student@real.example"]
    assert st.json()["user"]["id"] in {x["user_id"] for x in client.get("/api/college/students", headers=mh).json()}
    assert db.scalar(select(ConsentRecord).where(ConsentRecord.user_id == st.json()["user"]["id"])) is not None


def test_consent_is_required_and_only_admins_and_mentors_invite(client, db, as_user):
    h, _ = _admin(client, db)
    inv = client.post("/api/invites", json={"email": "assoc@virtusa.example", "role": "associate"}, headers=h).json()
    r = _accept(client, inv["link"], consent=False)
    assert r.status_code == 422 and r.json()["error"] == "consent_required"
    for email in ("student@demo.talentpath.dev", "associate@demo.talentpath.dev", "manager@demo.talentpath.dev"):
        r = client.post("/api/invites", json={"email": "z@z.example", "role": "student"}, headers=as_user(email))
        assert r.status_code == 403
    assert client.post("/api/invites", json={"email": "student@demo.talentpath.dev", "role": "associate"},
                       headers=h).status_code == 409


def test_manager_invite_carries_college_grants_and_admin_can_change_them(client, db):
    h, _ = _admin(client, db)
    c1 = client.post("/api/admin/colleges", json={"name": "College One"}, headers=h).json()["id"]
    c2 = client.post("/api/admin/colleges", json={"name": "College Two"}, headers=h).json()["id"]
    inv = client.post("/api/invites", json={"email": "mgr@virtusa.example", "role": "manager",
                                            "manager_college_ids": [c1]}, headers=h).json()
    mgr = _accept(client, inv["link"], employee_id="V123").json()["user"]
    row = next(p for p in client.get("/api/people", headers=h).json() if p["id"] == mgr["id"])
    assert row["manager_college_ids"] == [c1]
    r = client.put(f"/api/people/{mgr['id']}/colleges", json={"college_ids": [c1, c2]}, headers=h)
    assert r.json()["manager_college_ids"] == sorted([c1, c2])


def test_reset_link_and_removing_access(client, db, as_user):
    h, _ = _admin(client, db)
    target = db.scalar(select(User).where(User.email == "associate@demo.talentpath.dev"))
    link = client.post(f"/api/people/{target.id}/reset-link", headers=h).json()["link"]
    token = link.rsplit("/", 1)[1]
    r = client.post("/api/auth/reset", json={"token": token, "password": "brand-new-pass1"})
    assert r.status_code == 200
    assert client.post("/api/auth/reset", json={"token": token, "password": "again-again1"}).status_code == 404
    ok = client.post("/api/auth/login", json={"email": "associate@demo.talentpath.dev", "password": "brand-new-pass1"})
    assert ok.status_code == 200
    th = {"Authorization": f"Bearer {ok.json()['token']}"}

    assert client.put(f"/api/people/{target.id}/access", json={"disabled": True}, headers=h).json()["disabled"]
    assert client.get("/api/me", headers=th).status_code == 401
    r = client.post("/api/auth/login", json={"email": "associate@demo.talentpath.dev", "password": "brand-new-pass1"})
    assert r.status_code == 401
    client.put(f"/api/people/{target.id}/access", json={"disabled": False}, headers=h)
    assert client.get("/api/me", headers=th).status_code == 200

    # a mentor manages only the students of their own college
    mh = as_user("mentor@demo.talentpath.dev")
    other = db.scalar(select(User).where(User.email == "student3@demo.talentpath.dev"))
    own = db.scalar(select(User).where(User.email == "student@demo.talentpath.dev"))
    assert client.post(f"/api/people/{other.id}/reset-link", headers=mh).status_code == 403
    assert client.post(f"/api/people/{own.id}/reset-link", headers=mh).status_code == 200


def test_failed_sign_ins_are_limited_per_email(client):
    for _ in range(5):
        r = client.post("/api/auth/login", json={"email": "student@demo.talentpath.dev", "password": "wrong-pass"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", json={"email": "student@demo.talentpath.dev", "password": "talentpath123"})
    assert r.status_code == 429 and r.json()["error"] == "too_many_requests"
    # another account from the same address is not blocked by one account's failures
    assert client.post("/api/auth/login", json={"email": "mentor@demo.talentpath.dev",
                                                "password": "talentpath123"}).status_code == 200


def test_forgot_password_tells_you_when_an_email_is_not_registered(client):
    a = client.post("/api/auth/forgot", json={"email": "Student@Demo.TalentPath.dev"})
    assert a.status_code == 202, a.text
    b = client.post("/api/auth/forgot", json={"email": "nobody@nowhere.example"})
    assert b.status_code == 404 and b.json()["error"] == "email_not_registered"
    assert "registered with" in b.json()["message"]


def test_invite_only_mode_refuses_self_registration(client, monkeypatch):
    monkeypatch.setattr(auth_routes, "settings", dataclasses.replace(auth_routes.settings, open_signup=False))
    r = client.post("/api/auth/register", json={"email": "self@x.example", "name": "Self", "password": "pass1234",
                                                "role": "associate"})
    assert r.status_code == 403 and r.json()["error"] == "invite_only"
    assert client.get("/api/public-config").json()["open_signup"] is False


def test_admin_has_no_learning_screens(client, db):
    h, _ = _admin(client, db)
    assert client.get("/api/me/roadmaps", headers=h).status_code in (403, 404)
    assert client.get("/api/manager/associates", headers=h).status_code == 403


def test_groq_backend_comes_first_and_uses_openai_format(monkeypatch):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["auth"] = str(req.url), req.headers["authorization"]
        return httpx.Response(200, json={"choices": [{"message": {"content": "Hello from Groq"}}]})

    b = llm.GroqBackend("gsk-test", "llama-test", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert b.generate("sys", "hi") == "Hello from Groq"
    assert seen == {"url": "https://api.groq.com/openai/v1/chat/completions", "auth": "Bearer gsk-test"}
    monkeypatch.setattr(llm, "settings", dataclasses.replace(llm.settings, groq_api_key="g", xai_api_key="x",
                                                             gemini_api_key=""))
    assert [x.name for x in llm.backends_from_settings()] == ["groq", "grok"]


@pytest.mark.parametrize("role", ["student", "mentor"])
def test_student_and_mentor_invites_need_a_college(client, db, role):
    h, _ = _admin(client, db)
    if role == "student":  # admins do not invite students; mentors do
        r = client.post("/api/invites", json={"email": "s@x.example", "role": "student"}, headers=h)
        assert r.status_code == 422
    else:
        r = client.post("/api/invites", json={"email": "m@x.example", "role": "mentor"}, headers=h)
        assert r.status_code == 422


def test_manager_invites_and_manages_mentors_of_granted_colleges_only(client, db, as_user):
    mh = as_user("manager@demo.talentpath.dev")
    scope = client.get("/api/invites/scope", headers=mh).json()
    assert scope["roles"] == ["associate", "mentor"]
    granted = {c["id"] for c in scope["colleges"]}
    assert len(granted) == 2 and 3 not in granted
    cid = sorted(granted)[0]

    # only mentors, only into a granted college
    assert client.post("/api/invites", json={"email": "s@x.example", "role": "student", "college_id": cid},
                       headers=mh).status_code == 403
    r = client.post("/api/invites", json={"email": "m@x.example", "role": "mentor", "college_id": 3}, headers=mh)
    assert r.status_code == 403 and r.json()["error"] == "college_out_of_scope"
    inv = client.post("/api/invites", json={"email": "newmentor@x.example", "role": "mentor", "college_id": cid},
                      headers=mh)
    assert inv.status_code == 201 and inv.json()["college_id"] == cid
    assert [i["email"] for i in client.get("/api/invites", headers=mh).json()] == ["newmentor@x.example"]  # before the associate invite
    new = _accept(client, inv.json()["link"]).json()["user"]
    assert new["role"] == "mentor" and new["college_id"] == cid

    # an associate needs no college
    a = client.post("/api/invites", json={"email": "newassoc@virtusa.example", "role": "associate"}, headers=mh)
    assert a.status_code == 201 and a.json()["college_id"] is None
    assert client.post("/api/invites", json={"email": "boss@x.example", "role": "manager"}, headers=mh).status_code == 403

    # the manager sees and manages associates and the mentors of granted colleges, nobody else
    people = client.get("/api/people", headers=mh).json()
    assert {p["role"] for p in people} == {"associate", "mentor"}
    assert all(p["college_id"] in granted for p in people if p["role"] == "mentor")
    associate = db.scalar(select(User).where(User.email == "associate@demo.talentpath.dev"))
    assert client.post(f"/api/people/{associate.id}/reset-link", headers=mh).status_code == 200
    assert client.post(f"/api/people/{new['id']}/reset-link", headers=mh).status_code == 200
    student = db.scalar(select(User).where(User.email == "student@demo.talentpath.dev"))
    assert client.post(f"/api/people/{student.id}/reset-link", headers=mh).status_code == 403
    # mentors and associates still cannot invite mentors
    assert client.get("/api/invites/scope", headers=as_user("mentor@demo.talentpath.dev")).json()["roles"] == ["student"]
    assert client.get("/api/invites/scope", headers=as_user("associate@demo.talentpath.dev")).status_code == 403


def test_profiles_open_only_for_the_people_one_manages(client, db, as_user):
    """Admins open anyone's profile, managers their colleges' mentors, mentors their own students."""
    student = db.scalar(select(User).where(User.email == "student@demo.talentpath.dev"))
    mentor = db.scalar(select(User).where(User.email == "mentor@demo.talentpath.dev"))
    associate = db.scalar(select(User).where(User.email == "associate@demo.talentpath.dev"))

    # a mentor opens their own student's profile, with learning details
    mh = as_user("mentor@demo.talentpath.dev")
    r = client.get(f"/api/people/{student.id}", headers=mh)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["person"]["name"] == student.name and body["person"]["role_title"] == "Student"
    assert body["person"]["college"] and "learning" in body and "goals" in body["learning"]
    assert "last_active" in body["account"] and "password_hash" not in str(body)
    # ...but not an associate's or another mentor's
    assert client.get(f"/api/people/{associate.id}", headers=mh).status_code == 403

    # a manager opens mentors of granted colleges only
    gh = as_user("manager@demo.talentpath.dev")
    granted = {c["id"] for c in client.get("/api/invites/scope", headers=gh).json()["colleges"]}
    expected = 200 if mentor.college_id in granted else 403
    m = client.get(f"/api/people/{mentor.id}", headers=gh)
    assert m.status_code == expected
    if expected == 200:
        assert m.json()["mentor"]["students"] >= 1
    assert client.get(f"/api/people/{student.id}", headers=gh).status_code == 403

    # an administrator opens anyone, including themselves
    ah, admin = _admin(client, db)
    for uid in (student.id, mentor.id, associate.id, admin["id"]):
        assert client.get(f"/api/people/{uid}", headers=ah).status_code == 200
    me = client.get(f"/api/people/{admin['id']}", headers=ah).json()
    assert me["person"]["role_title"] == "Administrator" and "learning" not in me
    # learners cannot open profiles
    assert client.get(f"/api/people/{student.id}", headers=as_user("associate@demo.talentpath.dev")).status_code == 403
    assert client.get("/api/people/999999", headers=ah).status_code == 404


def test_admin_invites_every_role_and_a_student_needs_a_college(client, db):
    h, _ = _admin(client, db)
    scope = client.get("/api/invites/scope", headers=h).json()
    assert scope["roles"] == ["manager", "associate", "mentor", "student", "admin", "tester"]
    college = client.post("/api/admin/colleges", json={"name": "KIT", "city": "Coimbatore"}, headers=h).json()
    assert client.post("/api/invites", json={"email": "s1@kit.example", "role": "student"}, headers=h).status_code == 422
    inv = client.post("/api/invites", json={"email": "s1@kit.example", "role": "student", "college_id": college["id"]},
                      headers=h)
    assert inv.status_code == 201 and inv.json()["role"] == "student" and inv.json()["college_id"] == college["id"]
    joined = _accept(client, inv.json()["link"]).json()["user"]
    assert joined["role"] == "student" and joined["college_id"] == college["id"]


def test_manager_adds_a_college_which_is_granted_to_them(client, db, as_user):
    mh = as_user("manager@demo.talentpath.dev")
    r = client.post("/api/colleges", json={"name": "  Kumaraguru   College ", "city": "Coimbatore"}, headers=mh)
    assert r.status_code == 201 and r.json()["name"] == "Kumaraguru College"
    cid = r.json()["id"]
    assert cid in {c["id"] for c in client.get("/api/invites/scope", headers=mh).json()["colleges"]}
    inv = client.post("/api/invites", json={"email": "kc.mentor@x.example", "role": "mentor", "college_id": cid}, headers=mh)
    assert inv.status_code == 201
    # same name again (any case) is refused; learners and mentors cannot add colleges
    assert client.post("/api/colleges", json={"name": "kumaraguru college"}, headers=mh).status_code == 409
    for who in ("mentor@demo.talentpath.dev", "associate@demo.talentpath.dev", "student@demo.talentpath.dev"):
        assert client.post("/api/colleges", json={"name": "Other College"}, headers=as_user(who)).status_code == 403


def test_split_emails_reads_pasted_text_and_csv():
    text = 'email\n"A.One@kit.example", b@kit.example; c@kit.example\nnot-an-email\na.one@kit.example'
    found, bad = accounts.split_emails(text)
    assert found == ["a.one@kit.example", "b@kit.example", "c@kit.example"] and bad == ["not-an-email"]


def test_mentor_invites_a_whole_class_at_once(client, db, as_user, monkeypatch):
    from app.api.routes import admin as admin_routes
    sent = []
    monkeypatch.setattr(admin_routes.mailer, "send", lambda to, subject, text, client=None: sent.append(to) or True)
    monkeypatch.setattr(type(admin_routes.settings), "email_enabled", property(lambda self: True))
    mh = as_user("mentor@demo.talentpath.dev")
    existing = "student@demo.talentpath.dev"
    r = client.post("/api/invites/bulk", headers=mh, json={
        "role": "student", "emails": f"s1@kit.example, s2@kit.example\ns3@kit.example\n{existing}\nbad-entry"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["invited"] == 3 and body["skipped"] == 1 and body["invalid"] == ["bad-entry"] and body["emailing"]
    assert [x["status"] for x in body["results"]] == ["invited", "invited", "invited", "skipped"]
    assert sorted(sent) == ["s1@kit.example", "s2@kit.example", "s3@kit.example"]  # one email each
    # each link is personal and joins the mentor's college
    joined = _accept(client, body["results"][0]["link"]).json()["user"]
    assert joined["role"] == "student" and joined["email"] == "s1@kit.example"
    # a mentor still cannot bulk-invite another role; limits are enforced
    assert client.post("/api/invites/bulk", headers=mh, json={"role": "mentor", "emails": "x@kit.example"}).status_code == 403
    many = ",".join(f"p{i}@kit.example" for i in range(accounts.BULK_MAX + 1))
    assert client.post("/api/invites/bulk", headers=mh, json={"role": "student", "emails": many}).status_code == 422
    assert client.post("/api/invites/bulk", headers=mh, json={"role": "student", "emails": "nothing here"}).status_code == 422


def test_everyone_can_open_their_own_profile_only(client, as_user):
    for who in ("student@demo.talentpath.dev", "associate@demo.talentpath.dev", "mentor@demo.talentpath.dev",
                "manager@demo.talentpath.dev"):
        h = as_user(who)
        me = client.get("/api/me", headers=h).json()
        r = client.get(f"/api/people/{me['id']}", headers=h)
        assert r.status_code == 200 and r.json()["person"]["email"] == who
    student = as_user("student@demo.talentpath.dev")
    other = client.get("/api/me", headers=as_user("associate@demo.talentpath.dev")).json()["id"]
    assert client.get(f"/api/people/{other}", headers=student).status_code == 403


def test_admin_profile_shows_the_administration_summary(client, db):
    h, admin = _admin(client, db)
    college = client.post("/api/admin/colleges", json={"name": "KIT", "city": "Coimbatore"}, headers=h).json()
    client.post("/api/invites", json={"email": "m@kit.example", "role": "mentor", "college_id": college["id"]}, headers=h)
    d = client.get(f"/api/people/{admin['id']}", headers=h).json()
    a = d["admin"]
    assert a["colleges"] >= 1 and a["open_invites"] >= 1 and a["invites_sent"] == 1 and a["people"]["admin"] >= 1
    assert d["account"]["last_active"] is not None  # sending an invite counts as activity


def test_users_edit_their_own_profile_within_their_role(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    r = client.put("/api/me/profile", headers=h, json={"name": "  Asha   Kumar ", "department": "CSE", "year_of_study": 3,
                                                        "interests": ["web", " web ", "", "data"]})
    assert r.status_code == 200 and r.json()["name"] == "Asha Kumar"
    me = client.get("/api/me", headers=h).json()
    prof = client.get(f"/api/people/{me['id']}", headers=h).json()
    assert prof["about"]["department"] == "CSE" and prof["about"]["year_of_study"] == 3
    assert prof["about"]["interests"] == ["web", "data"]
    # an empty name, a silly year and another role's fields are refused
    assert client.put("/api/me/profile", headers=h, json={"name": " "}).status_code == 422
    assert client.put("/api/me/profile", headers=h, json={"year_of_study": 9}).status_code == 422
    assert client.put("/api/me/profile", headers=h, json={"current_project": "X"}).status_code == 422


def test_agent_activity_is_for_administrators_only(client, db, as_user):
    student = as_user("student@demo.talentpath.dev")
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=student)
    assert client.get("/api/agent-activity", headers=student).status_code == 403
    assert client.get("/api/agent-activity", headers=as_user("manager@demo.talentpath.dev")).status_code == 403
    admin, _ = _admin(client, db)
    rows = client.get("/api/agent-activity", headers=admin).json()
    assert any(r["topic"] == "goal.selected" and r["user"]["role"] == "student" for r in rows)


def _college(client, h, name="Reinvite College"):
    return client.post("/api/admin/colleges", json={"name": name, "city": "Chennai"}, headers=h).json()


def test_admin_reinvites_a_removed_account_as_a_tester(client, db):
    h, _ = _admin(client, db)
    c = _college(client, h)
    inv = client.post("/api/invites", json={"email": "back@real.example", "role": "student", "college_id": c["id"]},
                      headers=h).json()
    old = _accept(client, inv["link"], department="CSE").json()
    old_h = {"Authorization": f"Bearer {old['token']}"}
    uid = old["user"]["id"]

    # an active account cannot be invited again; the admin is pointed to Change role
    r = client.post("/api/invites", json={"email": "back@real.example", "role": "tester"}, headers=h)
    assert r.status_code == 409 and "Change role" in r.json()["message"]

    assert client.put(f"/api/people/{uid}/access", json={"disabled": True}, headers=h).status_code == 200
    r = client.post("/api/invites", json={"email": "Back@Real.example", "role": "tester"}, headers=h)
    assert r.status_code == 201 and r.json()["reinvite"] is True
    back = _accept(client, r.json()["link"], name="Back Again", password="brand-new-pass9")
    assert back.status_code == 201
    u = back.json()["user"]
    assert u["id"] == uid and u["role"] == "tester" and u["college_id"] is None and u["name"] == "Back Again"
    person = next(p for p in client.get("/api/people", headers=h).json() if p["id"] == uid)
    assert person["disabled"] is False and person["role"] == "tester"
    # the old password and session no longer work
    assert client.get("/api/me", headers=old_h).status_code == 401
    assert client.post("/api/auth/login", json={"email": "back@real.example", "password": "new-pass-123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "back@real.example", "password": "brand-new-pass9"}).status_code == 200


def test_only_an_admin_can_reinvite_a_removed_student(client, db):
    h, _ = _admin(client, db)
    c = _college(client, h)
    m = _accept(client, client.post("/api/invites", json={"email": "m@real.example", "role": "mentor",
                                                          "college_id": c["id"]}, headers=h).json()["link"])
    mh = {"Authorization": f"Bearer {m.json()['token']}"}
    s = _accept(client, client.post("/api/invites", json={"email": "s@real.example", "role": "student"},
                                    headers=mh).json()["link"]).json()["user"]
    assert client.put(f"/api/people/{s['id']}/access", json={"disabled": True}, headers=mh).status_code == 200
    r = client.post("/api/invites", json={"email": "s@real.example", "role": "student"}, headers=mh)
    assert r.status_code == 409 and "Give back" in r.json()["message"]


def test_admin_changes_a_role(client, db):
    h, admin = _admin(client, db)
    c = _college(client, h)
    s = _accept(client, client.post("/api/invites", json={"email": "r@real.example", "role": "student",
                                                          "college_id": c["id"]}, headers=h).json()["link"],
                department="CSE", year_of_study=2).json()
    sid = s["user"]["id"]
    sh = {"Authorization": f"Bearer {s['token']}"}

    def put(body, who=h, uid=sid):
        return client.put(f"/api/people/{uid}/role", json=body, headers=who)

    assert put({"role": "manager"}).status_code == 422                      # a manager needs a college
    assert put({"role": "mentor"}).status_code == 422                       # a mentor needs a college
    assert put({"role": "owner"}).status_code == 422
    assert put({"role": "associate"}, who=sh).status_code == 403            # only an admin
    assert put({"role": "student", "college_id": c["id"]}, uid=admin["id"]).status_code == 403  # not yourself
    r = put({"role": "manager", "manager_college_ids": [c["id"]]})
    assert r.status_code == 200 and r.json()["role"] == "manager" and r.json()["manager_college_ids"] == [c["id"]]
    assert r.json()["college_id"] is None
    assert client.get("/api/me", headers=sh).json()["role"] == "manager"   # the same session sees the new role
    r = put({"role": "associate"})
    assert r.json()["role"] == "associate" and r.json()["manager_college_ids"] == []
    u = db.get(User, sid)
    db.refresh(u)
    assert u.year_of_study is None and u.department is None
