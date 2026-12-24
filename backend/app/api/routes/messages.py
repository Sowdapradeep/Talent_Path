"""Messages: administrators, managers and mentors message the people they manage; everyone reads their inbox.
Follow-up: the learners who have stalled, with a one-click nudge."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runtime
from app.config import settings
from app.core import accounts, emails, mailer, messages
from app.db.models import User

router = APIRouter(prefix="/api/messages", tags=["messages"])


class SendIn(BaseModel):
    """Request body for an announcement: subject, text, chosen people (or everyone in scope) and whether to email it."""
    subject: str = Field(min_length=1, max_length=messages.SUBJECT_MAX)
    body: str = Field(min_length=1, max_length=messages.BODY_MAX)
    user_ids: list[int] | None = Field(default=None, max_length=1000)  # None: everyone you manage
    email: bool = True


def _mail(to: list[str], message: tuple[str, str]) -> None:
    subject, text = message
    for addr in to:
        mailer.send(addr, subject, text)


def _link() -> str:
    return f"{settings.public_url}/messages"


@router.get("/audience")
def audience(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the people the user may send announcements to."""
    return [accounts.person_out(db, u) for u in messages.audience(db, user)]


@router.post("", status_code=201)
def send(body: SendIn, background: BackgroundTasks, user: User = Depends(current_user), db: Session = Depends(get_db),
         rt: AgentRuntime = Depends(get_runtime)):
    """Send an announcement to the people in scope; emails are sent after the reply."""
    m, recipients = messages.send(db, user, body.subject, body.body, body.user_ids, body.email)
    db.commit()
    for r in recipients:  # each recipient's Messages badge and bell update at once: who wrote, never the text
        rt.publish("message.received", {"from_id": user.id, "from_name": user.name}, user_id=r.id, source="messages")
    if body.email:
        background.add_task(_mail, [u.email for u in recipients], emails.message(user.role, m.subject, m.body, _link()))
    return {"id": m.id, "recipients": len(recipients), "emailed": body.email and settings.email_enabled}


@router.get("/inbox")
def inbox(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the announcements the user received."""
    return messages.inbox(db, user)


@router.get("/unread")
def unread(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the number of unread announcements."""
    return {"unread": messages.unread_count(db, user)}


@router.post("/{message_id}/read", status_code=204)
def read(message_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Mark an announcement read."""
    messages.mark_read(db, user, message_id)


@router.get("/sent")
def sent(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the announcements the user sent."""
    return messages.sent(db, user)


@router.get("/follow-up")
def follow_up(scope: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """`scope`: learners, managers or mentors; by default managers for an administrator, learners for others."""
    return messages.follow_up(db, user, scope)


@router.post("/follow-up/{user_id}/nudge", status_code=201)
def nudge(user_id: int, background: BackgroundTasks, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Send a stalled learner a reminder written from the follow-up reasons (at most once a day per person)."""
    m, target = messages.nudge(db, user, user_id)
    background.add_task(_mail, [target.email], emails.message(user.role, m.subject, m.body, _link()))
    return {"id": m.id, "emailed": settings.email_enabled}
