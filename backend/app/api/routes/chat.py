"""Conversations: two-way messages along the reporting chain (core/chat.py has the rules)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runtime
from app.core import chat
from app.db.models import User

router = APIRouter(prefix="/api/chat", tags=["chat"])


class SendIn(BaseModel):
    """Request body: the chat message text."""
    body: str = Field(min_length=1, max_length=chat.BODY_MAX)


@router.get("/contacts")
def contacts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the people the signed-in user may chat with (directly above or below them)."""
    return chat.contacts(db, user)


@router.get("/conversations")
def conversations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the signed-in user's chats with their latest message and unread count."""
    return chat.conversations(db, user)


@router.get("/{user_id}")
def thread(user_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the chat with one person and mark it read."""
    out = chat.thread(db, user, user_id)
    db.commit()
    return out


@router.post("/{user_id}", status_code=201)
def send(user_id: int, body: SendIn, user: User = Depends(current_user), db: Session = Depends(get_db),
         rt: AgentRuntime = Depends(get_runtime)):
    """Send a chat message to one person; they get a notification naming the sender."""
    message, other = chat.send(db, user, user_id, body.body)
    db.commit()
    # the recipient's bell and toast: who wrote, never the text
    rt.publish("chat.message", {"from_id": user.id, "from_name": user.name}, user_id=other.id, source="chat")
    return message
