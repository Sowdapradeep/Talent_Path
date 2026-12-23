"""OWASP ZAP findings: every API response carries the browser security headers, and the API docs are off in
production."""
import dataclasses

from fastapi.testclient import TestClient

from app.ai.llm import FakeLLM
from app.config import settings
from app.core.code_runner import LocalRunner
from app.main import create_app


def test_every_response_has_the_security_headers(client):
    for r in (client.get("/health"), client.get("/api/me"), client.post("/api/auth/login", json={})):
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["x-frame-options"] == "DENY"
        assert r.headers["referrer-policy"] == "no-referrer"
        assert r.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert "strict-transport-security" not in client.get("/health").headers  # plain HTTP: no HSTS


def test_https_responses_tell_the_browser_to_stay_on_https(client):
    r = client.get("/health", headers={"X-Forwarded-Proto": "https"})
    assert r.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"


def test_api_docs_are_off_in_production_and_on_in_development(session_factory, monkeypatch):
    dev = TestClient(create_app(session_factory, llm=FakeLLM(), runner_factory=LocalRunner, seed_demo=False))
    assert dev.get("/openapi.json").status_code == 200 and dev.get("/docs").status_code == 200
    monkeypatch.setattr("app.main.settings", dataclasses.replace(settings, env="production"))
    prod_app = create_app(session_factory, llm=FakeLLM(), runner_factory=LocalRunner, seed_demo=False)
    prod = TestClient(prod_app)
    assert [prod.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [404, 404, 404]
    assert prod_app.openapi()["paths"]  # the schema still exists in code (the endpoint test uses it)
    monkeypatch.setenv("TALENTPATH_API_DOCS", "true")  # can be switched on deliberately
    assert TestClient(create_app(session_factory, llm=FakeLLM(), runner_factory=LocalRunner,
                                 seed_demo=False)).get("/openapi.json").status_code == 200


def test_saved_text_never_comes_back_as_raw_html(client, as_user):
    """ZAP "persistent XSS in JSON": text with HTML is kept exactly, but every JSON response writes < > & as
    \\u escapes, so the raw markup never appears in a response body."""
    h = as_user("student@demo.talentpath.dev")
    text = "<script>alert(1);</script> & <b>bold</b>"
    r = client.post("/api/queries", json={"subject": "Markup test", "body": text, "category": "other"}, headers=h)
    assert r.status_code == 201, r.text
    for res in (r, client.get(f"/api/queries/{r.json()['id']}", headers=h), client.get("/api/queries", headers=h)):
        assert b"<" not in res.content and b">" not in res.content and b"&" not in res.content
        assert res.headers["content-type"] == "application/json"
    assert r.json()["thread"][0]["body"] == text  # the client reads exactly what was written
    # error replies too
    bad = client.post("/api/queries", json={"subject": "<x>"}, headers=h)
    assert bad.status_code == 422 and b"<" not in bad.content


def test_the_api_root_says_what_it_is(client):
    r = client.get("/")
    assert r.status_code == 200 and r.json() == {"name": "TalentPath API", "health": "/health"}


def test_a_college_name_cannot_look_like_a_file_path(client, db):
    from tests.test_accounts import _admin
    h, _ = _admin(client, db)
    for name in ("../../etc/passwd", "/colleges", "Engineering College/", "A//B College", "St.. Mary"):
        r = client.post("/api/admin/colleges", json={"name": name}, headers=h)
        assert r.status_code == 422, name
    ok = client.post("/api/admin/colleges", json={"name": "A/B Engineering College"}, headers=h)
    assert ok.status_code == 201 and ok.json()["name"] == "A/B Engineering College"
