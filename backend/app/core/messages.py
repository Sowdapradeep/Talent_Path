"""Messages: reminders and announcements from administrators, managers and mentors to the people they manage,
and the follow-up list of learners who have stalled (with a one-click nudge).

Scope is the same as for managing accounts (accounts.can_manage): administrators reach everyone, managers their
associates and the mentors of their granted colleges, mentors the students of their college."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import access, accounts
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.db.models import (AssessmentSession, ConsentRecord, Evidence, Message, MessageRecipient, User,
                           VerifiedSkill, utcnow)

SUBJECT_MAX = 150
BODY_MAX = 5000
MAX_RECIPIENTS = 500
MAX_PER_DAY = 20          # messages a sender may send in 24 hours (nudges not counted)
NUDGE_GAP = timedelta(hours=24)
INACTIVE_DAYS = 7
CHECK_WINDOW_DAYS = 30
LEARNER_ROLES = {"student", "associate"}


def audience(db: Session, sender: User) -> list[User]:
    """Active people the sender may message."""
    access.require(sender, "people.message")
    return [u for u in accounts.people_for(db, sender) if u.id != sender.id and not accounts.is_disabled(db, u.id)]


def _deliver(db: Session, sender: User, kind: str, subject: str, body: str, recipients: list[User],
             email: bool) -> Message:
    m = Message(sender_id=sender.id, kind=kind, subject=subject, body=body, emailed=email)
    db.add(m)
    db.flush()
    for u in recipients:
        db.add(MessageRecipient(message_id=m.id, user_id=u.id))
    db.flush()
    return m


def send(db: Session, sender: User, subject: str, body: str, user_ids: list[int] | None, email: bool) -> tuple[Message, list[User]]:
    """user_ids None means everyone the sender manages."""
    subject, body = (subject or "").strip(), (body or "").strip()
    if not subject or len(subject) > SUBJECT_MAX:
        raise Invalid(f"Write a subject of 1 to {SUBJECT_MAX} characters", code="bad_subject")
    if not body or len(body) > BODY_MAX:
        raise Invalid(f"Write a message of 1 to {BODY_MAX} characters", code="bad_body")
    allowed = {u.id: u for u in audience(db, sender)}
    if user_ids is None:
        recipients = list(allowed.values())
    else:
        unknown = [i for i in set(user_ids) if i not in allowed]
        if unknown:
            raise Forbidden("You can message only the people you manage", code="user_out_of_scope")
        recipients = [allowed[i] for i in dict.fromkeys(user_ids)]
    if not recipients:
        raise Invalid("Choose at least one person", code="no_recipients")
    if len(recipients) > MAX_RECIPIENTS:
        raise Invalid(f"A message can go to at most {MAX_RECIPIENTS} people", code="too_many_recipients")
    sent_today = db.scalar(select(func.count(Message.id)).where(
        Message.sender_id == sender.id, Message.kind == "message", Message.created_at >= utcnow() - timedelta(days=1))) or 0
    if sent_today >= MAX_PER_DAY:
        raise Conflict(f"You can send up to {MAX_PER_DAY} messages a day. Try again tomorrow.", code="daily_limit")
    return _deliver(db, sender, "message", subject, body, recipients, email), recipients


def _sender_out(db: Session, sender_id: int) -> dict:
    u = db.get(User, sender_id)
    return {"id": u.id, "name": u.name, "role": u.role} if u else {"id": sender_id, "name": "TalentPath", "role": ""}


def inbox(db: Session, user: User) -> list[dict]:
    """Return the announcements and reminders sent to the user, newest first (at most 200)."""
    rows = db.execute(select(Message, MessageRecipient).join(MessageRecipient, MessageRecipient.message_id == Message.id)
                      .where(MessageRecipient.user_id == user.id).order_by(Message.created_at.desc()).limit(200)).all()
    return [{"id": m.id, "kind": m.kind, "subject": m.subject, "body": m.body, "sent_at": m.created_at.isoformat() + "Z",
             "read": r.read_at is not None, "from": _sender_out(db, m.sender_id)} for m, r in rows]


def unread_count(db: Session, user: User) -> int:
    """Unread announcements plus unread chat messages: the badge on Messages."""
    from app.core import chat
    return (db.scalar(select(func.count(MessageRecipient.id)).where(
        MessageRecipient.user_id == user.id, MessageRecipient.read_at.is_(None))) or 0) + chat.unread_count(db, user)


def mark_read(db: Session, user: User, message_id: int) -> None:
    """Mark a message read for this recipient."""
    r = db.scalar(select(MessageRecipient).where(MessageRecipient.message_id == message_id,
                                                 MessageRecipient.user_id == user.id))
    if r is None:
        raise NotFound("Message not found")
    if r.read_at is None:
        r.read_at = utcnow()


def sent(db: Session, sender: User) -> list[dict]:
    """Return the messages this person sent, with recipient and read counts (at most 200)."""
    access.require(sender, "people.message")
    msgs = list(db.scalars(select(Message).where(Message.sender_id == sender.id)
                           .order_by(Message.created_at.desc()).limit(200)))
    out = []
    for m in msgs:
        rec = list(db.scalars(select(MessageRecipient).where(MessageRecipient.message_id == m.id)))
        names = [db.get(User, r.user_id) for r in rec]
        out.append({"id": m.id, "kind": m.kind, "subject": m.subject, "body": m.body, "emailed": m.emailed,
                    "sent_at": m.created_at.isoformat() + "Z", "recipients": len(rec),
                    "read": sum(r.read_at is not None for r in rec),
                    "to": [u.name for u in names if u][:5]})
    return out


# ---------- follow-up: who has stalled ----------

def _last_activity(db: Session, u: User):
    return db.scalar(select(func.max(Evidence.created_at)).where(Evidence.user_id == u.id))


def _joined(db: Session, u: User):
    return db.scalar(select(func.min(ConsentRecord.accepted_at)).where(ConsentRecord.user_id == u.id))


def _failed_check(db: Session, u: User) -> dict | None:
    """The latest topic check or checkpoint, if it failed within the window."""
    s = db.scalar(select(AssessmentSession).where(AssessmentSession.user_id == u.id,
                                                  AssessmentSession.kind == "topic_check",
                                                  AssessmentSession.status == "completed")
                  .order_by(AssessmentSession.completed_at.desc()))
    if s is None or (s.result or {}).get("passed") or s.completed_at is None:
        return None
    if s.completed_at < utcnow() - timedelta(days=CHECK_WINDOW_DAYS):
        return None
    return {"title": (s.state or {}).get("title") or "a topic check", "score": (s.result or {}).get("score"),
            "when": s.completed_at.isoformat() + "Z"}


def _viva_failures(db: Session, u: User) -> list[dict]:
    """Technologies with two or more failed vivas since the last pass."""
    out = []
    rows = list(db.scalars(select(VerifiedSkill).where(VerifiedSkill.user_id == u.id).order_by(VerifiedSkill.id)))
    streak: dict[str, int] = {}
    for v in rows:
        streak[v.technology_id] = 0 if v.met else streak.get(v.technology_id, 0) + 1
    for tech, n in streak.items():
        if n >= 2:
            out.append({"technology_id": tech, "failures": n})
    return out


def _last_nudge(db: Session, sender: User, u: User):
    return db.scalar(select(func.max(Message.created_at)).join(MessageRecipient, MessageRecipient.message_id == Message.id)
                     .where(Message.sender_id == sender.id, Message.kind == "nudge", MessageRecipient.user_id == u.id))


LEAD_SCOPES = {"managers": "manager", "mentors": "mentor"}  # people who themselves look after others
FOLLOW_UP_SCOPES = ("learners", *LEAD_SCOPES)


def default_scope(sender: User) -> str:
    """Administrators follow up their managers first; everyone else their learners."""
    return "managers" if sender.role == "admin" else "learners"


def follow_up(db: Session, sender: User, scope: str | None = None) -> list[dict]:
    """People the sender manages who need attention, most reasons first. `scope` picks whom: "learners" (students
    and associates), or "managers" / "mentors", who need attention when they haven't signed in for a week or
    people in their own team need attention."""
    access.require(sender, "people.message")
    scope = scope or default_scope(sender)
    if scope not in FOLLOW_UP_SCOPES:
        raise Invalid(f"Unknown follow-up group {scope}", code="bad_scope")
    if scope in LEAD_SCOPES:
        return _leads_follow_up(db, sender, LEAD_SCOPES[scope])
    now, out = utcnow(), []
    for u in audience(db, sender):
        if u.role not in LEARNER_ROLES:
            continue
        reasons = []
        last = _last_activity(db, u)
        if last is None:
            joined = _joined(db, u)
            if joined is None or joined < now - timedelta(days=INACTIVE_DAYS):
                reasons.append({"code": "not_started", "text": "Has not started learning yet"})
        elif last < now - timedelta(days=INACTIVE_DAYS):
            reasons.append({"code": "inactive", "text": f"No learning activity for {(now - last).days} days"})
        failed = _failed_check(db, u)
        if failed:
            score = f" ({round((failed['score'] or 0) * 100)}%)" if failed.get("score") is not None else ""
            reasons.append({"code": "failed_check", "text": f"Did not pass {failed['title']}{score}"})
        for f in _viva_failures(db, u):
            reasons.append({"code": "viva_failures", "text": f"{f['failures']} failed vivas in a row for {f['technology_id']}"})
        if not reasons:
            continue
        nudged = _last_nudge(db, sender, u)
        out.append({"user": {"id": u.id, "name": u.name, "role": u.role, "email": u.email},
                    "last_active": last.isoformat() + "Z" if last else None, "reasons": reasons,
                    "last_nudged": nudged.isoformat() + "Z" if nudged else None,
                    "can_nudge": nudged is None or nudged < now - NUDGE_GAP})
    return sorted(out, key=lambda r: (-len(r["reasons"]), r["last_active"] or ""))


def _leads_follow_up(db: Session, sender: User, role: str) -> list[dict]:
    from app.core import activity
    now, out = utcnow(), []
    for u in audience(db, sender):
        if u.role != role:
            continue
        reasons = []
        last_login = activity.times(db, u.id)[0]
        if last_login is None:
            reasons.append({"code": "lead_never_signed_in", "text": "Has not signed in yet"})
        elif last_login < now - timedelta(days=INACTIVE_DAYS):
            reasons.append({"code": "lead_inactive", "text": f"Has not signed in for {(now - last_login).days} days"})
        team = len(follow_up(db, u, "learners"))
        if team:
            reasons.append({"code": "team_stalled",
                            "text": f"{team} {'person' if team == 1 else 'people'} in their team need{'s' if team == 1 else ''} attention"})
        if not reasons:
            continue
        nudged = _last_nudge(db, sender, u)
        out.append({"user": {"id": u.id, "name": u.name, "role": u.role, "email": u.email},
                    "last_active": last_login.isoformat() + "Z" if last_login else None, "reasons": reasons,
                    "last_nudged": nudged.isoformat() + "Z" if nudged else None,
                    "can_nudge": nudged is None or nudged < now - NUDGE_GAP})
    return sorted(out, key=lambda r: (-len(r["reasons"]), r["last_active"] or ""))


def nudge_text(reasons: list[dict]) -> tuple[str, str]:
    """Write a reminder (subject, body) from the follow-up reasons: for a lead about their team, or for a learner about
    their learning.
    """
    codes = {r["code"] for r in reasons}
    if codes & {"lead_never_signed_in", "lead_inactive", "team_stalled"}:
        lines = ["This is a reminder from TalentPath about the people you look after."]
        if codes & {"lead_never_signed_in", "lead_inactive"}:
            lines.append("You haven't signed in for a while. Open TalentPath to see how your team is doing.")
        team = next((r["text"] for r in reasons if r["code"] == "team_stalled"), None)
        if team:
            lines.append(f"{team.replace('in their team', 'in your team')}. Open Follow-up to see why and send them a reminder.")
        lines.append("If something is blocking you, reply through Help & queries in TalentPath.")
        return "Your team on TalentPath", "\n\n".join(lines)
    lines = ["This is a reminder to keep going with your learning on TalentPath."]
    if "not_started" in codes:
        lines.append("You have not started yet: open TalentPath, choose a goal, and the first steps of your roadmap are ready for you.")
    if "inactive" in codes:
        lines.append("It has been a while since your last session. Even 30 minutes today keeps your roadmap on schedule.")
    if "failed_check" in codes:
        lines.append("Your last check was not passed yet. Review the weak areas it showed, ask E.D.I.T.H., the AI tutor, about them, then retake it.")
    if "viva_failures" in codes:
        lines.append("Your viva needs another try. Go through the re-teach steps on your roadmap first; ask your mentor if you are stuck.")
    lines.append("If something is blocking you, reply through Help & queries in TalentPath.")
    return "Keep going with your learning", "\n\n".join(lines)


def nudge(db: Session, sender: User, user_id: int, email: bool = True) -> tuple[Message, User]:
    """Send a follow-up reminder to a person the sender manages, if they need one and were not reminded in the last 24
    hours.
    """
    target = db.get(User, user_id)
    if target is None:
        raise NotFound("User not found")
    if not accounts.can_manage(db, sender, target):
        raise Forbidden("You can nudge only the people you manage", code="user_out_of_scope")
    scope = next((k for k, v in LEAD_SCOPES.items() if v == target.role), "learners")
    row = next((r for r in follow_up(db, sender, scope) if r["user"]["id"] == user_id), None)
    if row is None:
        raise Conflict("This person is on track; there is nothing to nudge about", code="nothing_to_nudge")
    if not row["can_nudge"]:
        raise Conflict("You nudged this person in the last 24 hours", code="nudged_recently")
    subject, body = nudge_text(row["reasons"])
    return _deliver(db, sender, "nudge", subject, body, [target], email), target
