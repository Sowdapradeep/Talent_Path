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
