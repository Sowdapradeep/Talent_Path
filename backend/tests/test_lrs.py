"""C23 Learning Record Store forwarding: valid xAPI, pseudonymous actors, no loss and no duplicates."""
import json
import uuid

import httpx
import pytest
from sqlalchemy import func, select

from app.core import lrs, xapi
from app.core.errors import ExternalServiceError
from app.db.models import Evidence, User


def make_evidence(db, n=3):
    user = db.scalar(select(User).where(User.email == "student@demo.talentpath.dev"))
    for i in range(n):
        xapi.record(db, user_id=user.id, verb="answered", source="quiz", concept_id="python.dicts", score=i / max(1, n - 1))
    db.commit()
    return user


class FakeLRS:
    def __init__(self, fail_times=0):
        self.fail_times = fail_times
        self.received: list[dict] = []
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.fail_times:
            self.fail_times -= 1
            return httpx.Response(500, text="LRS down")
        batch = json.loads(request.content)
        self.received.extend(batch)
        return httpx.Response(200, json=[s["id"] for s in batch])

    def client(self):
        return httpx.Client(base_url="http://lrs", transport=httpx.MockTransport(self.handler),
                            headers={"X-Experience-API-Version": lrs.XAPI_VERSION})


def test_statements_are_valid_xapi_and_pseudonymous(db):
    user = make_evidence(db, 1)
    ev = db.scalar(select(Evidence).order_by(Evidence.id.desc()))
    stmt = xapi.to_statement(ev, user)
    uuid.UUID(stmt["id"])  # xAPI requires a UUID statement id
    assert stmt["id"] == xapi.to_statement(ev, user)["id"]  # stable, so re-sending is idempotent
    assert stmt["actor"] == {"objectType": "Agent", "account": {"homePage": xapi.HOME_PAGE, "name": f"user-{user.id}"}}
    assert user.email not in json.dumps(stmt) and user.name not in json.dumps(stmt)


def test_forwarding_sends_each_statement_once(db):
    make_evidence(db, 5)
    total = db.scalar(select(func.count(Evidence.id)))
    fake = FakeLRS()
    with fake.client() as c:
        assert lrs.forward_all(db, c, batch=2) == total
        assert lrs.forward_all(db, c, batch=2) == 0  # nothing new
    ids = [s["id"] for s in fake.received]
    assert len(ids) == len(set(ids)) == total
    assert all(r.headers["X-Experience-API-Version"] == "1.0.3" for r in fake.requests)


def test_failed_batch_keeps_the_cursor_and_is_retried(db):
    make_evidence(db, 2)
    fake = FakeLRS(fail_times=1)
    with fake.client() as c:
        before = lrs.cursor(db).last_evidence_id
        with pytest.raises(ExternalServiceError):
            lrs.forward_pending(db, c)
        assert lrs.cursor(db).last_evidence_id == before
        sent = lrs.forward_pending(db, c)["sent"]
    assert sent > 0 and len(fake.received) == sent


def test_learner_sees_own_statements(client, as_user, db):
    make_evidence(db, 2)
    rows = client.get("/api/me/statements", headers=as_user("student@demo.talentpath.dev")).json()
    assert len(rows) >= 2 and all(r["actor"]["account"]["name"] == rows[0]["actor"]["account"]["name"] for r in rows)
    other = client.get("/api/me/statements", headers=as_user("student2@demo.talentpath.dev")).json()
    assert all(r["actor"]["account"]["name"] != rows[0]["actor"]["account"]["name"] for r in other)
