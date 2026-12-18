"""Smoke test of the whole API: every endpoint that reads data is called as every role.

An answer may be a refusal (401, 403, 404, 409, 422) but never a server error (500). Endpoints that change data are
covered by their own feature tests; here they are only called with an empty body, which must be refused cleanly.
"""
import re

import pytest

from app.core import accounts

DEMO = {
    "manager": "manager@demo.talentpath.dev", "mentor": "mentor@demo.talentpath.dev",
    "associate": "associate@demo.talentpath.dev", "student": "student@demo.talentpath.dev",
    "tester": "tester@demo.talentpath.dev",
}
SKIP = {"/ws", "/api/ws", "/mcp", "/api/mcp", "/health", "/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"}
SAMPLE = {"concept_id": "python.lists", "conceptId": "python.lists", "technology_id": "python", "tech_id": "python",
          "role_id": "backend_developer", "token": "not-a-real-token-000000000000"}


def _admin(client, db):
    raw = accounts.bootstrap_admin(db, "Admin@Virtusa.example")
    db.commit()
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Virtusa Admin", "password": "admin-pass-1",
                                                              "consent": True})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _path(path: str) -> str:
    return re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: SAMPLE.get(m.group(1), "1"), path)


def _routes(app, method):
    """Every endpoint, from the API's own OpenAPI description (it lists nested routers too)."""
    paths = app.openapi()["paths"]
    return sorted(p for p, ops in paths.items() if method.lower() in ops and p not in SKIP and p.startswith("/api"))


@pytest.fixture
def everyone(client, db, as_user):
    heads = {role: as_user(email) for role, email in DEMO.items()}
    heads["admin"] = _admin(client, db)
    heads["signed out"] = {}
    return heads


def test_every_read_endpoint_answers_every_role_without_a_server_error(app, client, everyone):
    crashes = []
    paths = _routes(app, "GET")
    assert len(paths) > 40
    for path in paths:
        for role, h in everyone.items():
            r = client.get(_path(path), headers=h)
            if r.status_code >= 500:
                crashes.append(f"GET {path} as {role}: {r.status_code} {r.text[:120]}")
    assert not crashes, "\n".join(crashes)


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_every_write_endpoint_refuses_an_empty_request_cleanly(app, client, everyone, method):
    crashes = []
    for path in _routes(app, method):
        for role in ("admin", "student", "signed out"):
            r = client.request(method, _path(path), json={}, headers=everyone[role])
            if r.status_code >= 500:
                crashes.append(f"{method} {path} as {role}: {r.status_code} {r.text[:120]}")
    assert not crashes, "\n".join(crashes)
