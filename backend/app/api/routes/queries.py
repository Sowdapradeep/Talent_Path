"""Help desk endpoints: users raise queries and follow the conversation; administrators answer them."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.config import settings
from app.core import mailer, queries
from app.db.models import User

router = APIRouter(prefix="/api/queries", tags=["help desk"])


class QueryIn(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=3, max_length=5000)
    category: str = "other"


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class StatusIn(BaseModel):
    status: str


def _mail_all(to: list[str], subject: str, text: str) -> None:
    for addr in to:
        mailer.send(addr, subject, text)


@router.post("", status_code=201)
def create(body: QueryIn, background: BackgroundTasks, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = queries.create(db, user, body.subject, body.body, body.category)
    db.commit()
    background.add_task(_mail_all, queries.admin_emails(db), f"New TalentPath query: {q.subject}",
                        f"{user.name} ({user.role}, {user.email}) asked:\n\n{body.body}\n\n"
                        f"Answer it in TalentPath: {settings.public_url}/queries/{q.id}\n")
    return queries.detail(db, q)


@router.get("")
def list_queries(status: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [queries.summary(db, q) for q in queries.list_for(db, user, status)]


@router.get("/{query_id}")
def get_query(query_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return queries.detail(db, queries.get(db, user, query_id))


@router.post("/{query_id}/messages")
def add_message(query_id: int, body: MessageIn, background: BackgroundTasks, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    q = queries.reply(db, user, query_id, body.body)
    db.commit()
    link = f"{settings.public_url}/queries/{q.id}"
    if user.role == "admin":
        owner = db.get(User, q.user_id)
        if owner is not None:
            background.add_task(_mail_all, [owner.email], f"Reply to your TalentPath query: {q.subject}",
                                f"Hello {owner.name},\n\n{user.name} replied:\n\n{body.body}\n\nSee the conversation: {link}\n")
    else:
        background.add_task(_mail_all, queries.admin_emails(db), f"New reply on query: {q.subject}",
                            f"{user.name} wrote:\n\n{body.body}\n\nOpen it: {link}\n")
    return queries.detail(db, q)


@router.put("/{query_id}/status")
def set_status(query_id: int, body: StatusIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return queries.detail(db, queries.set_status(db, user, query_id, body.status))
