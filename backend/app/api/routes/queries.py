"""Help desk endpoints: users raise queries and follow the conversation; administrators answer them."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runtime
from app.config import settings
from app.core import emails, mailer, queries
from app.core.validation import line, text
from app.db.models import User

router = APIRouter(prefix="/api/queries", tags=["help desk"])


class QueryIn(BaseModel):
    """Request body for a help-desk query: subject, text and category."""
    subject: line(200, 3)
    body: text(5000, 3)
    category: str = "other"


class MessageIn(BaseModel):
    """Request body: a reply to a query."""
    body: text(5000)


class StatusIn(BaseModel):
    """Request body: the new status of a query."""
    status: str


def _mail_all(to: list[str], message: tuple[str, str]) -> None:
    subject, text = message
    for addr in to:
        mailer.send(addr, subject, text)


@router.post("", status_code=201)
def create(body: QueryIn, background: BackgroundTasks, user: User = Depends(current_user), db: Session = Depends(get_db),
           rt: AgentRuntime = Depends(get_runtime)):
    """Raise a help-desk query; administrators are notified and emailed."""
    q = queries.create(db, user, body.subject, body.body, body.category)
    db.commit()
    queries.notify(rt, db, q, user, new=True)
    background.add_task(_mail_all, queries.admin_emails(db),
                        emails.query_new(user.role, q.category, q.subject, body.body, f"{settings.public_url}/queries/{q.id}"))
    return queries.detail(db, q)


@router.get("")
def list_queries(status: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the queries the user may see (their own, or all for administrators)."""
    return [queries.summary(db, q) for q in queries.list_for(db, user, status)]


@router.get("/{query_id}")
def get_query(query_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return a query with its messages."""
    return queries.detail(db, queries.get(db, user, query_id))


@router.get("/{query_id}/attachments/{attachment_id}")
def get_attachment(query_id: int, attachment_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Download an attachment of a query, such as a tester's screenshot."""
    a = queries.attachment(db, user, query_id, attachment_id)
    return Response(a.data, media_type=a.content_type, headers={"Cache-Control": "private, max-age=3600"})


@router.post("/{query_id}/messages")
def add_message(query_id: int, body: MessageIn, background: BackgroundTasks, user: User = Depends(current_user),
                db: Session = Depends(get_db), rt: AgentRuntime = Depends(get_runtime)):
    """Reply to a query; the other side is notified and emailed."""
    q = queries.reply(db, user, query_id, body.body)
    db.commit()
    queries.notify(rt, db, q, user, new=False)
    link = f"{settings.public_url}/queries/{q.id}"
    if user.role == "admin":
        owner = db.get(User, q.user_id)
        if owner is not None:
            background.add_task(_mail_all, [owner.email], emails.query_reply_to_user(q.subject, body.body, link))
    else:
        background.add_task(_mail_all, queries.admin_emails(db), emails.query_reply_to_admins(user.role, q.subject, body.body, link))
    return queries.detail(db, q)


@router.put("/{query_id}/status")
def set_status(query_id: int, body: StatusIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Set a query's status (open, answered or resolved)."""
    return queries.detail(db, queries.set_status(db, user, query_id, body.status))
