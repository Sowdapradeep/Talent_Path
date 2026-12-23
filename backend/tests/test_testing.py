"""Testers: 'View as' test accounts kept apart from real people, and issue reports with a screenshot."""
from __future__ import annotations

import base64

from app.core import accounts

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64).decode()


def _admin(client, db):
    raw = accounts.bootstrap_admin(db, "Admin@Virtusa.example")
    db.commit()
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Virtusa Admin", "password": "admin-pass-1",
                                                              "consent": True})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _view(client, headers, role):
    r = client.post("/api/testing/view-as", json={"role": role}, headers=headers)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


def test_tester_switches_views_and_gets_the_same_test_account_each_time(client, as_user):
    tester = as_user("tester@demo.talentpath.dev")
    assert client.get("/api/testing/views", headers=tester).json()["current"] is None
    student, u1 = _view(client, tester, "student")
    assert u1["role"] == "student"
    assert client.get("/api/me", headers=student).json()["id"] == u1["id"]
    # switching from one test account to another works, and the same account comes back
    mentor, m = _view(client, student, "mentor")
    assert m["role"] == "mentor"
    _, again = _view(client, mentor, "student")
    assert again["id"] == u1["id"]
    assert client.post("/api/testing/view-as", json={"role": "admin"}, headers=tester).status_code == 422


def test_only_testers_can_switch_or_report(client, as_user):
    student = as_user("student@demo.talentpath.dev")
    assert client.post("/api/testing/view-as", json={"role": "mentor"}, headers=student).status_code == 403
    r = client.post("/api/testing/reports", json={"title": "Broken", "description": "It broke"}, headers=student)
    assert r.status_code == 403


def test_test_people_and_real_people_never_see_each_other(client, db, as_user):
    tester = as_user("tester@demo.talentpath.dev")
    manager, _ = _view(client, tester, "manager")
    test_assoc = client.get("/api/manager/associates", headers=manager).json()
    names = {a["name"] for a in test_assoc}
    assert names and all(n.startswith(("Sample associate", "Test associate")) for n in names)
    mentor, _ = _view(client, tester, "mentor")
    people = client.get("/api/people", headers=mentor).json()
    assert people and all("tester" in p["email"] for p in people)
    # a real manager and a real admin do not see test accounts
    real = client.get("/api/manager/associates", headers=as_user("manager@demo.talentpath.dev")).json()
    assert not any("Sample associate" in a["name"] for a in real)
    admin_people = client.get("/api/people", headers=_admin(client, db)).json()
    assert not any(p["email"].endswith("test.talentpath.invalid") for p in admin_people)
    # and a test manager cannot open a real associate's profile
    real_id = next(a["user_id"] if "user_id" in a else a["id"] for a in real)
    assert client.get(f"/api/people/{real_id}", headers=manager).status_code in (403, 404)


def test_report_with_screenshot_reaches_the_help_desk(client, db, as_user):
    tester = as_user("tester@demo.talentpath.dev")
    student, _ = _view(client, tester, "student")
    r = client.post("/api/testing/reports", headers=student, json={
        "title": "Run button does nothing", "description": "I clicked Run and nothing happened.",
        "page": "/studio", "device": "Chrome on Android, 390x844", "screenshot": PNG})
    assert r.status_code == 201, r.text
    q = r.json()
    assert q["category"] == "bug" and q["user"]["role"] == "tester" and len(q["attachments"]) == 1
    assert "Viewing as: Student" in q["thread"][0]["body"] and "Page: /studio" in q["thread"][0]["body"]
    # the tester sees it from any view; the admin sees it and can open the screenshot
    assert any(x["id"] == q["id"] for x in client.get("/api/queries", headers=tester).json())
    admin = _admin(client, db)
    assert any(x["id"] == q["id"] for x in client.get("/api/queries", headers=admin).json())
    img = client.get(f"/api/queries/{q['id']}/attachments/{q['attachments'][0]['id']}", headers=admin)
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    # other users cannot open it
    other = as_user("student@demo.talentpath.dev")
    assert client.get(f"/api/queries/{q['id']}/attachments/{q['attachments'][0]['id']}", headers=other).status_code == 404


def test_a_fake_screenshot_is_refused(client, as_user):
    tester = as_user("tester@demo.talentpath.dev")
    bad = "data:image/png;base64," + base64.b64encode(b"<script>alert(1)</script>").decode()
    r = client.post("/api/testing/reports", headers=tester, json={"title": "Bad", "description": "x" * 5, "screenshot": bad})
    assert r.status_code == 422


def test_admin_can_invite_a_tester(client, db):
    admin = _admin(client, db)
    assert "tester" in client.get("/api/invites/scope", headers=admin).json()["roles"]
    # one invite and a bulk invite both work, and the invited tester can join and switch views
    r = client.post("/api/invites", json={"email": "new.tester@example.com", "role": "tester"}, headers=admin)
    assert r.status_code == 201, r.text
    raw = r.json()["link"].rsplit("/", 1)[1]
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "New Tester", "password": "tester-pass-1", "consent": True})
    assert r.status_code == 201, r.text
    assert r.json()["user"]["role"] == "tester"
    tester = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.post("/api/testing/view-as", json={"role": "student"}, headers=tester).status_code == 200
    r = client.post("/api/invites/bulk", json={"emails": "t2@example.com, t3@example.com", "role": "tester"}, headers=admin)
    assert r.status_code in (200, 201), r.text


def test_switching_views_at_the_same_moment_does_not_fail(tmp_path):
    """Two switches at once both created the test college: the second failed with a server error (e2e, View as)."""
    import concurrent.futures

    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker

    from app.ai.llm import FakeLLM
    from app.core.code_runner import LocalRunner
    from app.db.session import create_schema, make_engine
    from app.main import create_app
    from app.seed import DEMO_PASSWORD

    engine = make_engine(f"sqlite:///{tmp_path / 'views.db'}")  # a file: real concurrent connections
    create_schema(engine)
    app = create_app(sessionmaker(bind=engine, autoflush=False, expire_on_commit=False), llm=FakeLLM(),
                     runner_factory=LocalRunner, seed_demo=True)
    c = TestClient(app, raise_server_exceptions=False)
    token = c.post("/api/auth/login", json={"email": "tester@demo.talentpath.dev", "password": DEMO_PASSWORD}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        codes = list(ex.map(lambda r: c.post("/api/testing/view-as", json={"role": r}, headers=h).status_code,
                            ["student", "associate", "student", "mentor"]))
    engine.dispose()
    assert codes == [200, 200, 200, 200]
