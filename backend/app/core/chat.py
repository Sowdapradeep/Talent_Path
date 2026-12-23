"""Conversations: two-way messages between people directly above or below each other.

Who may start a conversation with whom (the reporting chain, both ways):
- a student with the mentors of their college, and back;
- an associate with the managers, and back;
- a mentor with the managers granted their college, and back;
- a manager with the administrators, and back; administrators with everyone.
Nobody writes sideways (student to student). Whoever received a message may always reply to it.
A tester's test accounts and real people never reach each other."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core import accounts, testing
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.db.models import ChatMessage, College, User, utcnow

BODY_MAX = 2000
MAX_PER_DAY = 300        # chat messages a person may send in 24 hours
THREAD_LIMIT = 200       # newest messages returned for one conversation
ROLE_NAMES = {"admin": "Administrator", "manager": "Manager", "mentor": "Mentor", "associate": "Associate",
              "student": "Student", "tester": "Tester"}


def _iso(t) -> str:
    return t.isoformat() + "Z"


def _in_chain(db: Session, a: User, b: User) -> bool:
    """a may start a conversation with b."""
    if a.id == b.id or accounts.is_disabled(db, b.id):
        return False
    if accounts.can_manage(db, a, b):       # downwards: admin, manager, mentor to the people they manage
        return True
    if b.role == "admin":                   # upwards to administrators: managers only
        return a.role == "manager" and testing.same_world(db, a, b)
    return accounts.can_manage(db, b, a)    # upwards: to the manager or mentor who manages a


def _has_written(db: Session, sender_id: int, recipient_id: int) -> bool:
    return db.scalar(select(ChatMessage.id).where(ChatMessage.sender_id == sender_id,
                                                  ChatMessage.recipient_id == recipient_id).limit(1)) is not None


def can_write(db: Session, user: User, other: User) -> bool:
    """Return True if the user may write to the other person: down to the people they manage, up to the manager or
    mentor who manages them (managers also to administrators), or back to anyone active who wrote to them first.
    """
    if user.id == other.id:
        return False
    return _in_chain(db, user, other) or (_has_written(db, other.id, user.id) and not accounts.is_disabled(db, other.id))


def _person(u: User) -> dict:
    return {"id": u.id, "name": u.name, "role": u.role, "role_name": ROLE_NAMES.get(u.role, "TalentPath")}


def contacts(db: Session, user: User) -> list[dict]:
    """The people this user may start a conversation with."""
    q = select(User).where(User.id != user.id, testing.scope(db, user, User.id)).order_by(User.name)
    people = [u for u in db.scalars(q) if _in_chain(db, user, u)]
    ids = {u.college_id for u in people if u.college_id}
    names = dict(db.execute(select(College.id, College.name).where(College.id.in_(ids))).all()) if ids else {}
    # The college lets an administrator narrow a long list (role and college chips on the chat screen).
    return [{**_person(u), "college": names.get(u.college_id)} for u in people]


def _other(db: Session, other_id: int) -> User:
    other = db.get(User, other_id)
    if other is None:
        raise NotFound("Person not found")
    return other


def _out(m: ChatMessage, user: User) -> dict:
    return {"id": m.id, "mine": m.sender_id == user.id, "body": m.body, "sent_at": _iso(m.created_at),
            "read": m.read_at is not None}


def conversations(db: Session, user: User) -> list[dict]:
    """One row per person this user has talked with, newest first, with the last message and the unread count."""
    rows = db.scalars(select(ChatMessage).where(or_(ChatMessage.sender_id == user.id, ChatMessage.recipient_id == user.id))
                      .order_by(ChatMessage.id.desc()).limit(5000))
    last: dict[int, ChatMessage] = {}
    unread: dict[int, int] = {}
    for m in rows:
        other_id = m.recipient_id if m.sender_id == user.id else m.sender_id
        last.setdefault(other_id, m)
        if m.recipient_id == user.id and m.read_at is None:
            unread[other_id] = unread.get(other_id, 0) + 1
    people = {u.id: u for u in db.scalars(select(User).where(User.id.in_(last.keys())))} if last else {}
    out = []
    for other_id, m in last.items():
        other = people.get(other_id)
        if other is None:
            continue
        out.append({"person": _person(other), "last": _out(m, user), "unread": unread.get(other_id, 0),
                    "can_reply": can_write(db, user, other)})
    return out


def thread(db: Session, user: User, other_id: int) -> dict:
    """The conversation with one person (newest THREAD_LIMIT messages, oldest first). Opening it marks it read."""
    other = _other(db, other_id)
    mine = or_((ChatMessage.sender_id == user.id) & (ChatMessage.recipient_id == other.id),
               (ChatMessage.sender_id == other.id) & (ChatMessage.recipient_id == user.id))
    msgs = list(db.scalars(select(ChatMessage).where(mine).order_by(ChatMessage.id.desc()).limit(THREAD_LIMIT)))
    allowed = can_write(db, user, other)
    if not msgs and not allowed:
        raise Forbidden("You can talk only with your mentor, manager or the people you manage", code="user_out_of_scope")
    now = utcnow()
    for m in msgs:
        if m.recipient_id == user.id and m.read_at is None:
            m.read_at = now
    db.flush()
    return {"person": _person(other), "can_reply": allowed, "messages": [_out(m, user) for m in reversed(msgs)]}


def send(db: Session, user: User, other_id: int, body: str) -> tuple[dict, User]:
    """Send a chat message after checking its length, who may be written to and the daily limit; returns the message and
    the recipient.
    """
    body = (body or "").strip()
    if not body or len(body) > BODY_MAX:
        raise Invalid(f"Write a message of 1 to {BODY_MAX} characters", code="bad_body")
    other = _other(db, other_id)
    if not can_write(db, user, other):
        raise Forbidden("You can talk only with your mentor, manager or the people you manage", code="user_out_of_scope")
    sent_today = db.scalar(select(func.count(ChatMessage.id)).where(
        ChatMessage.sender_id == user.id, ChatMessage.created_at >= utcnow() - timedelta(days=1))) or 0
    if sent_today >= MAX_PER_DAY:
        raise Conflict(f"You can send up to {MAX_PER_DAY} chat messages a day. Try again tomorrow.", code="daily_limit")
    m = ChatMessage(sender_id=user.id, recipient_id=other.id, body=body)
    db.add(m)
    db.flush()
    return _out(m, user), other


def unread_count(db: Session, user: User) -> int:
    """Return how many chat messages sent to the user are still unread."""
    return db.scalar(select(func.count(ChatMessage.id)).where(
        ChatMessage.recipient_id == user.id, ChatMessage.read_at.is_(None))) or 0
