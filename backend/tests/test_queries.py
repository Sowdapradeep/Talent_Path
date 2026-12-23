"""Help desk: users raise queries, administrators answer and resolve them; email goes through SMTP."""
import dataclasses

from app.core import accounts, mailer


def _admin(client, db):
    raw = accounts.bootstrap_admin(db, "desk@virtusa.example")
    db.commit()
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Help Desk", "password": "admin-pass-1", "consent": True})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_user_raises_query_admin_answers_user_resolves(client, db, as_user):
    admin = _admin(client, db)
    student = as_user("student@demo.talentpath.dev")
    other = as_user("associate@demo.talentpath.dev")
    r = client.post("/api/queries", json={"subject": "Viva did not start", "body": "The viva page stays empty.",
                                          "category": "assessment"}, headers=student)
    assert r.status_code == 201 and r.json()["status"] == "open" and len(r.json()["thread"]) == 1
    qid = r.json()["id"]

    # only the owner and administrators can see it
    assert client.get(f"/api/queries/{qid}", headers=other).status_code == 404
    assert [q["id"] for q in client.get("/api/queries", headers=other).json()] == []
    assert [q["id"] for q in client.get("/api/queries?status=open", headers=admin).json()] == [qid]

    a = client.post(f"/api/queries/{qid}/messages", json={"body": "Please allow the microphone, then reload."}, headers=admin)
    assert a.json()["status"] == "answered" and a.json()["thread"][-1]["from_admin"] is True
    # the student replies (re-opens), then marks it resolved
    assert client.post(f"/api/queries/{qid}/messages", json={"body": "Still empty."}, headers=student).json()["status"] == "open"
    assert client.put(f"/api/queries/{qid}/status", json={"status": "open"}, headers=student).status_code == 403
    assert client.put(f"/api/queries/{qid}/status", json={"status": "resolved"}, headers=student).json()["status"] == "resolved"
    assert client.get("/api/queries?status=resolved", headers=admin).json()[0]["user"]["email"] == "student@demo.talentpath.dev"


def test_admins_do_not_raise_queries(client, db):
    admin = _admin(client, db)
    r = client.post("/api/queries", json={"subject": "Test", "body": "Hello there"}, headers=admin)
    assert r.status_code == 403


def test_smtp_mail_is_sent_with_starttls_and_login(monkeypatch):
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            sent["server"] = (host, port)
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def starttls(self, context):
            sent["tls"] = True
        def login(self, user, password):
            sent["login"] = (user, password)
        def send_message(self, msg):
            sent["to"], sent["from"], sent["subject"] = msg["To"], msg["From"], msg["Subject"]

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mailer, "settings", dataclasses.replace(
        mailer.settings, smtp_host="smtp.gmail.com", smtp_port=587, smtp_user="me@gmail.com",
        smtp_password="abcdabcdabcdabcd", mail_from="", resend_api_key=""))
    assert mailer.send("new@college.example", "You're invited", "Hello") is True
    assert sent == {"server": ("smtp.gmail.com", 587), "tls": True, "login": ("me@gmail.com", "abcdabcdabcdabcd"),
                    "to": "new@college.example", "from": "TalentPath <me@gmail.com>", "subject": "You're invited"}


def test_mail_failure_never_raises(monkeypatch):
    def boom(*a, **k):
        raise OSError("network down")
    monkeypatch.setattr(mailer.smtplib, "SMTP", boom)
    monkeypatch.setattr(mailer, "settings", dataclasses.replace(
        mailer.settings, smtp_host="smtp.gmail.com", smtp_user="me@gmail.com", smtp_password="x"))
    assert mailer.send("a@b.example", "s", "t") is False


def test_emails_describe_talentpath_and_never_name_a_person(client, monkeypatch):
    """Invite, reset and help-desk emails explain TalentPath in detail and carry no person's name."""
    from app.core import emails

    for role in ("student", "associate", "mentor", "manager", "admin"):
        subject, text = emails.invite(role, "Example College", "https://x/invite/abc")
        assert "TalentPath" in subject and "HOW TO JOIN" in text and "https://x/invite/abc" in text
        assert "Virtusa" in text and len(text) > 900
    s, t = emails.password_reset("https://x/reset/abc")
    assert "https://x/reset/abc" in t and "not affected" in t
    s, t = emails.query_new("student", "technical", "Editor", "It froze", "https://x/queries/1")
    assert t.startswith("Hello,\n\nA student has raised")
    s, t = emails.query_reply_to_user("Editor", "Fixed now", "https://x/queries/1")
    assert "support team" in t


def test_invite_email_does_not_contain_the_inviters_name(client, db, monkeypatch):
    from tests.test_accounts import _admin
    sent = []
    monkeypatch.setattr("app.api.routes.admin.mailer.send",
                        lambda to, subject, text, client=None: sent.append((to, subject, text)) or True)
    h, admin = _admin(client, db)
    r = client.post("/api/invites", json={"email": "assoc@virtusa.example", "role": "associate"}, headers=h)
    assert r.status_code == 201 and r.json()["emailed"] is True
    (to, subject, text), = sent
    assert to == "assoc@virtusa.example" and "as an Associate" in subject
    assert admin["name"] not in text and admin["email"] not in text and r.json()["link"] in text


def test_student_invite_email_reads_exactly_as_agreed(monkeypatch):
    """The agreed wording of the invite email (checked against the text approved by the team)."""
    import dataclasses

    from app.config import settings
    from app.core import emails
    monkeypatch.setattr(emails, "settings", dataclasses.replace(settings, public_url="https://talentpath-rose.vercel.app",
                                                                invite_days=7))
    subject, text = emails.invite("student", "KIT", "https://talentpath-rose.vercel.app/invite/TOKEN")
    assert subject == "Your invitation to join TalentPath as a Student"
    assert text == (
        "Hello,\n\nYou have been invited to join TalentPath as a Student for KIT.\n\n"
        "TalentPath is Virtusa's learning platform. It finds what you already know, builds a learning path for your "
        "goal, teaches each topic with E.D.I.T.H., an AI tutor, and verifies skills through hands-on coding, assessments and a viva, "
        "so that every skill on a profile is backed by evidence.\n\n"
        "As a Student you will be able to:\n"
        "  - Follow a personalised roadmap built from a short diagnostic of what you already know.\n"
        "  - Learn each topic step by step in the Studio with E.D.I.T.H., an AI tutor that explains why and how.\n"
        "  - Write and run code in the browser, take topic checks and checkpoints, and see your strong and weak areas.\n"
        "  - Prove your skill with an independent assessment and a viva on your own code.\n\n"
        "HOW TO JOIN\n  1. Open the link below.\n  2. Enter your name and choose a password (at least 8 characters).\n"
        "  3. Read and accept the privacy notice.\n  4. You are signed in and can start straight away.\n\n"
        "Your personal invite link (valid for 7 days, usable once):\nhttps://talentpath-rose.vercel.app/invite/TOKEN\n\n"
        "Keep this link private: anyone who opens it first can create the account. If the link has expired, ask for a "
        "new invite. If you were not expecting this invitation, you can ignore this email; no account is created unless "
        "the link is used.\n\n--\nTalentPath\nAI-powered learning, practice and skill verification for Virtusa\n"
        "https://talentpath-rose.vercel.app\n\nThis is an automated message from TalentPath. Please do not reply to this "
        "email; use Help & queries inside TalentPath instead.")
