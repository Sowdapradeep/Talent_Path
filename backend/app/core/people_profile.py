"""Profile of one person, for the administrator, manager or mentor who manages them (opened from a people list).

Who can open whose profile is the same rule as managing the account (accounts.can_manage): administrators open
anyone, managers associates and the mentors of their granted colleges, mentors the students of their college. An administrator
can also open their own profile."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import accounts, activity, analytics, learner_progress, profiling
from app.core.errors import Forbidden
from app.db.models import (College, ConsentRecord, Escalation, Evidence, Invite, LearningGoal, ManagerCollegeGrant,
                           SupportMessage, SupportQuery, User, utcnow)

LEARNING_ROLES = {"student", "associate", "mentor", "manager"}
ROLE_TITLES = {"admin": "Administrator", "manager": "Manager", "mentor": "Mentor", "associate": "Associate",
               "student": "Student"}


def _when(dt) -> str | None:
    return dt.isoformat(timespec="seconds") if dt else None


def profile(db: Session, viewer: User, target: User) -> dict:
    """Return a person's profile page data (college, who invited them, consent, activity), for themselves or for someone
    the viewer manages.
    """
    # everyone may open their own profile; others only for the people they manage
    if not (viewer.id == target.id or accounts.can_manage(db, viewer, target)):
        raise Forbidden("You can open the profiles of the people you manage only", code="out_of_scope")
    college = db.get(College, target.college_id) if target.college_id else None
    invite = db.scalar(select(Invite).where(Invite.accepted_user_id == target.id).order_by(Invite.id.desc()))
    inviter = db.get(User, invite.invited_by) if invite and invite.invited_by else None
    consent = db.scalar(select(ConsentRecord).where(ConsentRecord.user_id == target.id)
                        .order_by(ConsentRecord.accepted_at.desc()))
    # last activity: learning evidence, queries and replies, and invites sent (admins and managers do not learn)
    times = [db.scalar(select(func.max(Evidence.created_at)).where(Evidence.user_id == target.id)),
             db.scalar(select(func.max(SupportMessage.created_at)).where(SupportMessage.author_id == target.id)),
             db.scalar(select(func.max(Invite.created_at)).where(Invite.invited_by == target.id)),
             consent.accepted_at if consent else None]
    last_active = max((t for t in times if t), default=None)
    about = {k: v for k, v in {
        "daily_learning_hours": target.daily_learning_hours, "department": target.department, "year_of_study": target.year_of_study, "employee_id": target.employee_id,
        "experience_years": target.experience_years, "skill_cluster": target.skill_cluster,
        "current_project": target.current_project, "current_location": target.current_location,
        "permanent_location": target.permanent_location, "career_goal": target.career_goal,
        "interests": target.interests or None, "certifications": target.certifications or None,
    }.items() if v not in (None, "", [])}
    if target.role == "admin":  # administrators do not learn: only where they are
        about = {k: v for k, v in about.items() if k in {"current_location", "permanent_location", "employee_id"}}
    out = {
        "person": accounts.person_out(db, target) | {"role_title": ROLE_TITLES.get(target.role, target.role),
                                                    "college": college.name if college else None,
                                                    "avatar": activity.avatar_url(db, target.id)},
        "about": about,
        "account": {
            "joined": _when(invite.accepted_at if invite and invite.accepted_at else target.created_at),
            "invited_as": ROLE_TITLES.get(invite.role) if invite else None,
            "invited_by_role": ROLE_TITLES.get(inviter.role) if inviter else None,
            "privacy_accepted": _when(consent.accepted_at) if consent else None,
            "privacy_version": consent.version if consent else None,
            "last_active": _when(last_active),
            "open_queries": db.scalar(select(func.count(SupportQuery.id)).where(
                SupportQuery.user_id == target.id, SupportQuery.status != "resolved")) or 0,
        },
    }
    if target.role in LEARNING_ROLES:
        goals = list(db.scalars(select(LearningGoal).where(LearningGoal.user_id == target.id)
                                .order_by(LearningGoal.created_at.desc())))
        summary = analytics.student_summary(db, target)
        skills = profiling.skill_profile(db, target)
        out["learning"] = {
            "goals": [{"label": profiling.goal_label(db, g), "status": g.status, "started": _when(g.created_at)}
                      for g in goals],
            "roadmap_progress": summary["roadmap_progress"],
            "avg_mastery": summary["avg_mastery"],
            "mastered_concepts": summary["mastered_concepts"],
            "weak_concepts": summary["weak_concepts"],
            "open_escalations": summary["open_escalations"],
            "claimed": skills["claimed"],
            "verified": [{"technology": v["technology"], "level": v["level"], "met": v["met"],
                          "score": v["score"], "when": v["last_verified"]} for v in skills["verified"]],
            "weak_topics": analytics.personal(db, target)["weak_concepts"][:8],
        }
    if target.role in ("student", "associate"):
        # activity, stage, mistakes and improvement: what a mentor follows up on
        out["progress"] = learner_progress.for_mentor(db, target)
    if target.role == "mentor":
        students = db.scalar(select(func.count(User.id)).where(User.role == "student",
                                                              User.college_id == (target.college_id or -1))) or 0
        out["mentor"] = {"students": students, "open_escalations": db.scalar(select(func.count(Escalation.id)).where(
            Escalation.college_id == (target.college_id or -1), Escalation.status == "open")) or 0}
    if target.role == "manager":
        ids = list(db.scalars(select(ManagerCollegeGrant.college_id).where(ManagerCollegeGrant.manager_id == target.id)))
        out["manager"] = {"colleges": [c.name for c in db.scalars(select(College).where(College.id.in_(ids or [-1])))],
                          "mentors": db.scalar(select(func.count(User.id)).where(
                              User.role == "mentor", User.college_id.in_(ids or [-1]))) or 0}
    if target.role == "admin":
        by_role = dict(db.execute(select(User.role, func.count(User.id)).group_by(User.role)).all())
        out["admin"] = {
            "people": {r: by_role.get(r, 0) for r in ("manager", "associate", "mentor", "student", "admin")},
            "colleges": db.scalar(select(func.count(College.id))) or 0,
            "open_invites": db.scalar(select(func.count(Invite.id)).where(
                Invite.accepted_at.is_(None), Invite.revoked_at.is_(None), Invite.expires_at > utcnow())) or 0,
            "invites_sent": db.scalar(select(func.count(Invite.id)).where(Invite.invited_by == target.id)) or 0,
            "open_queries": db.scalar(select(func.count(SupportQuery.id)).where(SupportQuery.status != "resolved")) or 0,
        }
    return out
