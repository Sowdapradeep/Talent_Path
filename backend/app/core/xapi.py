"""C23 Learning activity log. Every learning interaction is stored as an
xAPI-shaped Evidence row; `to_statement` renders it as an xAPI statement for
forwarding to an external LRS (SQL LRS)."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models import Evidence, User

# Statement ids must be UUIDs (xAPI 1.0.3). uuid5 makes them stable, so re-sending a statement
# after a failed forward is idempotent at the LRS.
STATEMENT_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://talentpath.dev/xapi/statements")
HOME_PAGE = "https://talentpath.dev"

VERB_IRIS = {
    "answered": "http://adlnet.gov/expapi/verbs/answered",
    "executed": "https://talentpath.dev/xapi/verbs/executed",
    "submitted": "https://talentpath.dev/xapi/verbs/submitted",
    "requested-hint": "https://talentpath.dev/xapi/verbs/requested-hint",
    "asked": "http://adlnet.gov/expapi/verbs/asked",
    "responded": "http://adlnet.gov/expapi/verbs/responded",
}


def record(db: Session, *, user_id: int, verb: str, source: str, concept_id: str | None = None,
           technology_id: str | None = None, score: float | None = None, mode: str = "learning",
           detail: dict | None = None) -> Evidence:
    """Save one piece of learning evidence (an xAPI-style statement) with its score clamped to 0-1."""
    if score is not None:
        score = max(0.0, min(1.0, float(score)))
    ev = Evidence(user_id=user_id, verb=verb, source=source, concept_id=concept_id,
                  technology_id=technology_id, score=score, mode=mode, detail=detail or {})
    db.add(ev)
    db.flush()
    return ev


def statement_id(ev: Evidence) -> str:
    """Return a stable statement id for a piece of evidence, so it is never sent twice."""
    return str(uuid.uuid5(STATEMENT_NS, f"evidence:{ev.id}"))


def to_statement(ev: Evidence, user: User) -> dict:
    """Convert evidence to an xAPI statement for the Learning Record Store; the actor is a pseudonymous id, never a name
    or email.
    """
    # The actor is a pseudonymous account (platform user id), never the email address or name,
    # so the external LRS holds no direct personal identifiers.
    stmt: dict = {
        "id": statement_id(ev),
        "actor": {"objectType": "Agent", "account": {"homePage": HOME_PAGE, "name": f"user-{user.id}"}},
        "verb": {"id": VERB_IRIS.get(ev.verb, f"https://talentpath.dev/xapi/verbs/{ev.verb}"),
                 "display": {"en-US": ev.verb}},
        "object": {"objectType": "Activity",
                   "id": f"https://talentpath.dev/concepts/{ev.concept_id or ev.technology_id or 'general'}"},
        "context": {"extensions": {"https://talentpath.dev/xapi/source": ev.source,
                                   "https://talentpath.dev/xapi/mode": ev.mode}},
        "timestamp": ev.created_at.isoformat() + "Z",
    }
    if ev.score is not None:
        stmt["result"] = {"score": {"scaled": ev.score}, "success": ev.score >= 0.5}
    return stmt
