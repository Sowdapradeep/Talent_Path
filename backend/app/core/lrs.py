"""C23 Learning Record Store forwarding.

Evidence rows are the system of record; this module copies them, as xAPI 1.0.3 statements, to an
external LRS (SQL LRS in the Compose deployment). A single cursor row remembers the last forwarded
Evidence id. The cursor only moves after the LRS accepts a batch, and statement ids are stable
UUIDs, so a failed or repeated forward never loses or duplicates a statement.
"""
from __future__ import annotations

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.errors import ExternalServiceError
from app.core.xapi import to_statement
from app.db.models import Evidence, LrsCursor, User, utcnow

XAPI_VERSION = "1.0.3"


def cursor(db: Session) -> LrsCursor:
    """Return the record of how far evidence has been forwarded to the Learning Record Store, creating it if needed."""
    row = db.get(LrsCursor, 1)
    if row is None:
        row = LrsCursor(id=1, last_evidence_id=0, forwarded_total=0)
        db.add(row)
        db.flush()
    return row


def pending(db: Session, limit: int = 100) -> list[tuple[Evidence, User]]:
    """Return evidence not yet forwarded to the Learning Record Store, oldest first."""
    after = cursor(db).last_evidence_id
    q = (select(Evidence, User).join(User, User.id == Evidence.user_id)
         .where(Evidence.id > after).order_by(Evidence.id).limit(limit))
    return [(ev, user) for ev, user in db.execute(q)]


def make_client(base_url: str | None = None, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """Create the HTTP client for the Learning Record Store (xAPI version header, optional key and secret)."""
    return httpx.Client(
        base_url=(base_url or settings.lrs_url).rstrip("/"),
        auth=(settings.lrs_api_key, settings.lrs_api_secret) if settings.lrs_api_key else None,
        headers={"X-Experience-API-Version": XAPI_VERSION},
        timeout=15, transport=transport,
    )


def forward_pending(db: Session, client: httpx.Client, batch: int = 100) -> dict:
    """Send one batch of new statements. Commits the cursor only after the LRS accepts the batch."""
    rows = pending(db, batch)
    if not rows:
        return {"sent": 0, "last_evidence_id": cursor(db).last_evidence_id}
    statements = [to_statement(ev, user) for ev, user in rows]
    try:
        r = client.post("/xapi/statements", json=statements)
    except httpx.HTTPError as exc:
        db.rollback()
        raise ExternalServiceError(f"Learning Record Store unreachable: {exc}") from exc
    if r.status_code not in (200, 204):
        db.rollback()
        raise ExternalServiceError(f"Learning Record Store rejected the batch: HTTP {r.status_code} {r.text[:200]}")
    c = cursor(db)
    c.last_evidence_id = rows[-1][0].id
    c.forwarded_total += len(rows)
    c.updated_at = utcnow()
    db.commit()
    return {"sent": len(rows), "last_evidence_id": c.last_evidence_id}


def forward_all(db: Session, client: httpx.Client, batch: int = 100, max_batches: int = 50) -> int:
    """Forward pending evidence to the Learning Record Store in batches; returns how many statements were sent."""
    sent = 0
    for _ in range(max_batches):
        n = forward_pending(db, client, batch)["sent"]
        sent += n
        if n < batch:
            break
    return sent
