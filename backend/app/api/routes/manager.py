"""Manager modes: academic analysis, associate analysis, project talent selection."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runtime
from app.core import access, analytics, profiling, talent_selection
from app.core.errors import Invalid, NotFound
from app.core.validation import line, place
from app.core.validation import location as location_text_field
from app.db.models import CareerRole, College, Project, User

router = APIRouter(prefix="/api/manager", tags=["manager"])


@router.get("/colleges")
def colleges(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the colleges this manager is granted."""
    access.require(user, "college.compare")
    ids = access.granted_college_ids(db, user)
    return [{"id": c.id, "name": c.name, "city": c.city} for c in db.scalars(select(College).where(College.id.in_(ids or {-1})))]


@router.get("/colleges/compare")
def compare(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Compare the manager's granted colleges."""
    return analytics.compare_colleges(db, user)


@router.get("/associates")
def associates(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the manager's associates with their progress."""
    return analytics.associate_summaries(db, user)


@router.get("/associates/{uid}")
def associate(uid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return one associate's details and progress."""
    access.require(user, "associates.monitor")
    a = db.get(User, uid)
    if a is None or a.role != "associate":
        raise NotFound("Associate not found")
    return {"summary": analytics.student_summary(db, a), "profile": profiling.skill_profile(db, a),
            "analytics": analytics.personal(db, a)}


@router.get("/workforce")
def workforce(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return workforce figures: skills across associates and demand from the manager's projects."""
    return analytics.workforce(db, user)


class RequirementIn(BaseModel):
    """Request body: a technology a project needs and the level required (1–4)."""
    technology_id: str
    required_level: int = Field(ge=1, le=4)


class ProjectIn(BaseModel):
    """Request body for a new project: name, role, start date, duration, location, headcount and requirements."""
    name: line(200, 2)
    role_id: str | None = None
    start_date: date
    duration_weeks: int = Field(ge=1, le=260)
    location: location_text_field(100)
    headcount: int = Field(ge=1, le=100)
    requirements: list[RequirementIn] = Field(max_length=20)

    @field_validator("start_date")
    @classmethod
    def _not_long_ago(cls, v: date) -> date:
        if v < date.today() - timedelta(days=30):
            raise ValueError("The start date can't be more than 30 days in the past")
        return v

    @field_validator("location")
    @classmethod
    def _location_given(cls, v: str) -> str:
        if not v:
            raise ValueError("Enter the project location")
        return v


def project_out(db: Session, p: Project) -> dict:
    """Serialise a project with its requirements and the people selected."""
    return {"id": p.id, "name": p.name, "role_id": p.role_id, "start_date": p.start_date.isoformat(),
            "duration_weeks": p.duration_weeks, "location": p.location, "headcount": p.headcount,
            "selected_user_ids": p.selected_user_ids,
            "requirements": [{"technology_id": r.technology_id, "required_level": r.required_level}
                             for r in talent_selection.requirements(db, p)]}


@router.get("/projects")
def projects(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the manager's own projects."""
    access.require(user, "project.create")
    return [project_out(db, p) for p in db.scalars(select(Project).where(Project.manager_id == user.id)
                                                   .order_by(Project.start_date))]


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, user: User = Depends(current_user), db: Session = Depends(get_db),
                   rt: AgentRuntime = Depends(get_runtime)):
    """Create a project; publishes project.created so candidates are ranked."""
    if body.role_id is not None and db.get(CareerRole, body.role_id) is None:
        raise NotFound(f"Unknown role {body.role_id}")
    if len({r.technology_id for r in body.requirements}) != len(body.requirements):
        raise Invalid("Each technology can be required once")
    p = talent_selection.create_project(db, user, name=body.name, role_id=body.role_id, start_date=body.start_date,
                                        duration_weeks=body.duration_weeks, location=body.location,
                                        headcount=body.headcount,
                                        requirements=[r.model_dump() for r in body.requirements])
    db.commit()
    rt.publish("project.created", {"project_id": p.id}, user_id=user.id)
    return project_out(db, p)


def _project(db: Session, user: User, pid: int) -> Project:
    p = db.get(Project, pid)
    if p is None or p.manager_id != user.id:
        raise NotFound("Project not found")
    return p


@router.get("/projects/{pid}/candidates")
def candidates(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Rank candidates for a project on verified skills only, with the reasons shown."""
    p = _project(db, user, pid)
    return {"project": project_out(db, p), "candidates": talent_selection.rank_candidates(db, user, p),
            "note": "Ranked by verified competencies, availability and location. The final decision is yours."}


class SelectIn(BaseModel):
    """Request body: the people chosen for a project (at most 100)."""
    user_ids: list[int] = Field(max_length=100)


@router.post("/projects/{pid}/select")
def select_candidates(pid: int, body: SelectIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Record the manager's choice of people for a project."""
    p = talent_selection.select_candidates(db, user, _project(db, user, pid), body.user_ids)
    return project_out(db, p)
