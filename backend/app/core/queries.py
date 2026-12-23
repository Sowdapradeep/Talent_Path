"""Help desk: any signed-in user raises a query; administrators answer and resolve it.

Status: open (waiting for an administrator) -> answered (an administrator replied) -> resolved.
A reply from the user re-opens an answered or resolved query."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, Invalid, NotFound
from app.db.models import SupportAttachment, SupportMessage, SupportQuery, User, utcnow

CATEGORIES = ("account", "learning", "assessment", "technical", "other", "bug")
STATUSES = ("open", "answered", "resolved")


def _clean(text: str, limit: int, what: str) -> str:
    text = (text or "").strip()
    if not text:
        raise Invalid(f"{what} is required")
    if len(text) > limit:
        raise Invalid(f"{what} is too long (at most {limit} characters)")
    return text


def _owner(db: Session, user: User) -> User:
    """A tester's test accounts raise and follow queries as the tester, so all reports stay in one list."""
    from app.core import testing
    return testing.tester_of(db, user) or user


def create(db: Session, user: User, subject: str, body: str, category: str = "other") -> SupportQuery:
    """Raise a new help-desk query with its first message; administrators answer queries and cannot raise them."""
    user = _owner(db, user)
    if user.role == "admin":
        raise Forbidden("Administrators answer queries; they do not raise them", code="capability_denied")
    if category not in CATEGORIES:
        raise Invalid("Unknown category")
    q = SupportQuery(user_id=user.id, subject=_clean(subject, 200, "Subject"), category=category)
    db.add(q)
    db.flush()
    db.add(SupportMessage(query_id=q.id, author_id=user.id, body=_clean(body, 5000, "Message")))
    db.flush()
    return q


def get(db: Session, viewer: User, query_id: int) -> SupportQuery:
    """Return a query the viewer may see: their own, or any query for an administrator."""
    viewer = _owner(db, viewer)
    q = db.get(SupportQuery, query_id)
    if q is None or not (viewer.role == "admin" or q.user_id == viewer.id):
        raise NotFound("Query not found")
    return q


def list_for(db: Session, viewer: User, status: str | None = None) -> list[SupportQuery]:
    """List queries newest first: all for an administrator, otherwise the viewer's own; optionally by status."""
    viewer = _owner(db, viewer)
    stmt = select(SupportQuery)
    if viewer.role != "admin":
        stmt = stmt.where(SupportQuery.user_id == viewer.id)
    if status:
        if status not in STATUSES:
            raise Invalid("Unknown status")
        stmt = stmt.where(SupportQuery.status == status)
    return list(db.scalars(stmt.order_by(SupportQuery.updated_at.desc()).limit(500)))


def reply(db: Session, viewer: User, query_id: int, body: str) -> SupportQuery:
    """Add a message to a query; an administrator's reply marks it answered, the owner's reply reopens it."""
    q = get(db, viewer, query_id)
    viewer = _owner(db, viewer)
    db.add(SupportMessage(query_id=q.id, author_id=viewer.id, body=_clean(body, 5000, "Message")))
    q.status = "answered" if viewer.role == "admin" else "open"
    q.updated_at = utcnow()
    db.flush()
    return q


def set_status(db: Session, viewer: User, query_id: int, status: str) -> SupportQuery:
    """Change a query's status; a non-administrator may only mark their own query resolved."""
    q = get(db, viewer, query_id)
    viewer = _owner(db, viewer)
    if status not in STATUSES:
        raise Invalid("Unknown status")
    if viewer.role != "admin" and status != "resolved":
        raise Forbidden("You can only mark your own query as resolved", code="capability_denied")
    q.status = status
    q.updated_at = utcnow()
    db.flush()
    return q


def summary(db: Session, q: SupportQuery) -> dict:
    """Return a query's summary for lists: subject, status, dates, message count and who raised it."""
    u = db.get(User, q.user_id)
    count = db.scalar(select(func.count(SupportMessage.id)).where(SupportMessage.query_id == q.id)) or 0
    return {"id": q.id, "subject": q.subject, "category": q.category, "status": q.status,
            "created_at": q.created_at.isoformat(), "updated_at": q.updated_at.isoformat(), "messages": count,
            "user": {"id": u.id, "name": u.name, "email": u.email, "role": u.role} if u else None}


def detail(db: Session, q: SupportQuery) -> dict:
    """Return a query with its full message thread and screenshot ids."""
    msgs = db.scalars(select(SupportMessage).where(SupportMessage.query_id == q.id).order_by(SupportMessage.id))
    out = []
    for m in msgs:
        a = db.get(User, m.author_id)
        out.append({"id": m.id, "body": m.body, "created_at": m.created_at.isoformat(),
                    "author": {"id": a.id, "name": a.name, "role": a.role} if a else None,
                    "from_admin": bool(a and a.role == "admin")})
    shots = db.scalars(select(SupportAttachment.id).where(SupportAttachment.query_id == q.id).order_by(SupportAttachment.id))
    return {**summary(db, q), "thread": out, "attachments": [{"id": a} for a in shots]}


def attachment(db: Session, viewer: User, query_id: int, attachment_id: int) -> SupportAttachment:
    """Return a screenshot attached to a query the viewer may see."""
    q = get(db, viewer, query_id)
    a = db.get(SupportAttachment, attachment_id)
    if a is None or a.query_id != q.id:
        raise NotFound("Attachment not found")
    return a


def admin_ids(db: Session) -> list[int]:
    """Return the ids of all active (not disabled) administrators."""
    from app.core.accounts import is_disabled
    return [u.id for u in db.scalars(select(User).where(User.role == "admin")) if not is_disabled(db, u.id)]


def notify(rt, db: Session, q, author: User, new: bool) -> None:
    """Bell notifications for the help desk: a new query or a user's message goes to every administrator, an
    administrator's reply to the person who asked. The author is never notified of their own message."""
    payload = {"query_id": q.id, "subject": q.subject, "from_role": author.role}
    if author.role == "admin" and not new:
        targets = [q.user_id]
    else:
        targets = admin_ids(db)
    for uid in targets:
        if uid != author.id:
            rt.publish("query.new" if new else "query.reply", payload, user_id=uid)


def admin_emails(db: Session) -> list[str]:
    """Return the email addresses of all active (not disabled) administrators."""
    from app.core.accounts import is_disabled
    return [u.email for u in db.scalars(select(User).where(User.role == "admin")) if not is_disabled(db, u.id)]
