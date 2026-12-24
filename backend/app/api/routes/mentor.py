"""College monitoring mode (mentors: own college; managers: authorized colleges)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.core import access, analytics, catalog, profiling
from app.core.errors import NotFound
from app.core.validation import text
from app.db.models import Escalation, User

router = APIRouter(prefix="/api/college", tags=["college monitoring"])


@router.get("/students")
def students(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the students of the mentor's college (or the manager's granted colleges) with their progress."""
    return [analytics.student_summary(db, s) for s in db.scalars(access.visible_students(db, user).order_by(User.name))]


@router.get("/students/{student_id}")
def student(student_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return one student's activity, stage, mistakes and improvement."""
    access.require(user, "college.monitor")
    s = db.get(User, student_id)
    if s is None or s.role != "student":
        raise NotFound("Student not found")
    access.require_view_user(db, user, s)
    return {"summary": analytics.student_summary(db, s), "profile": profiling.skill_profile(db, s),
            "analytics": analytics.personal(db, s)}


@router.get("/analytics/{college_id}")
def college_analytics(college_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return analytics for one college the user may see."""
    return analytics.college(db, user, college_id)


@router.get("/escalations")
def escalations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List escalations of students who are still stuck, for the user's colleges."""
    access.require(user, "college.monitor")
    colleges = access.granted_college_ids(db, user)
    rows = db.scalars(select(Escalation).where(Escalation.college_id.in_(colleges or {-1}))
                      .order_by(Escalation.created_at.desc()))
    out = []
    for e in rows:
        s = db.get(User, e.student_id)
        out.append({"id": e.id, "student_id": s.id, "student": s.name, "concept_id": e.concept_id,
                    "concept": catalog.get_concept(db, e.concept_id).name, "reason": e.reason,
                    "evidence_count": len(e.evidence_ids), "status": e.status, "feedback": e.mentor_feedback,
                    "created_at": e.created_at.isoformat()})
    return out


class FeedbackIn(BaseModel):
    """Request body: the mentor's feedback and whether to resolve the escalation."""
    feedback: text(4000)
    resolve: bool = True


@router.post("/escalations/{eid}/feedback")
def feedback(eid: int, body: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Give feedback on an escalation and optionally resolve it."""
    access.require(user, "escalation.receive") if user.role == "mentor" else access.require(user, "college.monitor")
    e = db.get(Escalation, eid)
    if e is None:
        raise NotFound("Escalation not found")
    access.require_college(db, user, e.college_id)
    e.mentor_feedback = body.feedback
    if body.resolve:
        e.status = "resolved"
    return {"id": e.id, "status": e.status, "feedback": e.mentor_feedback}
