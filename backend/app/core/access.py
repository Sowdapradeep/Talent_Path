"""C03 Access policy: role capability matrix (Section 16 of the brief) plus data scope.

- Mentors see only students of their own college.
- Managers see students only from colleges granted to them, and all associates.
- Everyone else sees only themselves.
- While an independent assessment is open, AI learning aids are locked (Assessment Mode)."""
from __future__ import annotations

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.errors import Forbidden
from app.db.models import AssessmentSession, ManagerCollegeGrant, User

LEARNING = {
    "learn.select_role", "learn.select_technology", "learn.recommendations", "learn.diagnostic",
    "learn.roadmap", "learn.tutor", "learn.workspace", "learn.weakness", "learn.adaptive",
    "learn.assessment", "learn.viva", "analytics.personal", "learn.create_catalog",
}

CAPABILITIES: dict[str, set[str]] = {
    "student": set(LEARNING),
    "associate": set(LEARNING),
    "mentor": LEARNING | {"college.monitor", "college.analytics", "escalation.receive", "students.invite",
                          "people.message"},
    "manager": LEARNING | {"college.monitor", "college.analytics", "college.compare", "associates.monitor",
                           "workforce.analytics", "project.create", "project.compare", "project.select", "people.invite",
                           "people.message"},
    # Virtusa administrators give access: colleges, managers, mentors, associates. They do not learn here.
    "admin": {"admin.manage", "catalog.review", "people.message", "skill.grant"},
    # Testers switch into test accounts ("View as") and report issues; their own account does nothing else.
    "tester": {"test.report"},
}


def can(user: User, capability: str) -> bool:
    """Return True if the user's role has the given capability in the role capability matrix."""
    return capability in CAPABILITIES.get(user.role, set())


def require(user: User, capability: str) -> None:
    """Raise Forbidden unless the user's role has the given capability."""
    if not can(user, capability):
        raise Forbidden("You don't have access to this. If you think you should, ask your mentor or administrator.",
                        code="capability_denied")


def granted_college_ids(db: Session, user: User) -> set[int]:
    """Return the colleges whose students this user may see: a mentor's own college, a manager's granted colleges,
    otherwise none.
    """
    if user.role == "mentor":
        return {user.college_id} if user.college_id else set()
    if user.role == "manager":
        return set(db.scalars(select(ManagerCollegeGrant.college_id).where(ManagerCollegeGrant.manager_id == user.id)))
    return set()


def require_college(db: Session, user: User, college_id: int) -> None:
    """Raise Forbidden unless the user may run college analytics and the college is in their granted scope."""
    require(user, "college.analytics")
    if college_id not in granted_college_ids(db, user):
        raise Forbidden("College is outside your authorized scope", code="college_out_of_scope")


def visible_students(db: Session, viewer: User) -> Select:
    """Return a query of the students this mentor or manager may monitor (students of their granted colleges)."""
    require(viewer, "college.monitor")
    colleges = granted_college_ids(db, viewer)
    return select(User).where(User.role == "student", User.college_id.in_(colleges or {-1}))


def associates(db: Session, viewer: User) -> Select:
    """Associates the viewer may see: real ones for real people, the tester's sample ones for a test account."""
    from app.core import testing
    return select(User).where(User.role == "associate", testing.scope(db, viewer, User.id))


def can_view_user(db: Session, viewer: User, target: User) -> bool:
    """Return True if the viewer may open the target's profile: themselves, a student of a granted college, or any
    associate for a manager; test accounts and real people never see each other.
    """
    if viewer.id == target.id:
        return True
    from app.core import testing
    if not testing.same_world(db, viewer, target):
        return False
    if target.role == "student" and can(viewer, "college.monitor"):
        return target.college_id in granted_college_ids(db, viewer)
    if target.role == "associate" and can(viewer, "associates.monitor"):
        return True
    return False


def require_view_user(db: Session, viewer: User, target: User) -> None:
    """Raise Forbidden unless the viewer may view the target user (see can_view_user)."""
    if not can_view_user(db, viewer, target):
        raise Forbidden("You are not allowed to view this user", code="user_out_of_scope")


def open_assessment(db: Session, user_id: int) -> AssessmentSession | None:
    """Return the user's open independent assessment, if any. While one is open the tutor and hints are locked."""
    return db.scalar(select(AssessmentSession).where(AssessmentSession.user_id == user_id,
                                                     AssessmentSession.kind == "independent",
                                                     AssessmentSession.status == "open"))


def require_learning_mode(db: Session, user: User) -> None:
    """Server-side Assessment Mode lock for tutor, hints and exercise generation."""
    if open_assessment(db, user.id) is not None:
        raise Forbidden("AI assistance is disabled while an independent assessment is in progress",
                        code="assessment_mode_active")
    from app.core.topic_check import open_check
    if open_check(db, user.id) is not None:
        raise Forbidden("The Studio tutor is paused during a topic check. Ask the chatbot in the check instead: "
                        "your doubts are analysed and re-taught, and you retake the check on your own.",
                        code="topic_check_active")
