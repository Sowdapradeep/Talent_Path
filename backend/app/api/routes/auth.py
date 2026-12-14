"""Registration, login and profile."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runtime
from app.api.security import Unauthorized, create_token, hash_password, verify_password
from app.core import profiling
from app.core.errors import Conflict, Invalid
from app.db.models import College, SkillClaim, User

router = APIRouter(prefix="/api", tags=["auth & profile"])


class RegisterIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(pattern="^(student|associate)$", description="Mentor and manager accounts are provisioned")
    college_id: int | None = None
    department: str | None = None
    year_of_study: int | None = None
    employee_id: str | None = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ProfileIn(BaseModel):
    name: str | None = None
    department: str | None = None
    year_of_study: int | None = None
    interests: list[str] | None = None
    career_goal: str | None = None
    daily_learning_hours: float | None = Field(default=None, ge=0.5, le=12)
    experience_years: float | None = None
    skill_cluster: str | None = None
    bench_days: int | None = Field(default=None, ge=0, le=365)
    current_project: str | None = None
    project_start_date: date | None = None
    project_end_date: date | None = None
    permanent_location: str | None = None
    current_location: str | None = None
    certifications: list[str] | None = None


class ClaimIn(BaseModel):
    technology_id: str
    level: int = Field(ge=0, le=4)
    source: str = Field(default="self", pattern="^(self|certificate|experience)$")


def user_out(u: User) -> dict:
    fields = ["id", "email", "name", "role", "college_id", "department", "year_of_study", "employee_id",
              "experience_years", "skill_cluster", "current_project", "bench_days", "permanent_location",
              "current_location", "certifications", "interests", "career_goal", "daily_learning_hours", "is_synthetic"]
    out = {f: getattr(u, f) for f in fields}
    for f in ("project_start_date", "project_end_date"):
        v = getattr(u, f)
        out[f] = v.isoformat() if v else None
    return out


@router.get("/colleges")
def colleges(db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name, "city": c.city, "is_synthetic": c.is_synthetic}
            for c in db.scalars(select(College).order_by(College.name))]


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == body.email)):
        raise Conflict("Email already registered")
    if body.role == "student":
        if not body.college_id or db.get(College, body.college_id) is None:
            raise Invalid("Students must choose their college")
    u = User(email=body.email, name=body.name, password_hash=hash_password(body.password), role=body.role,
             college_id=body.college_id if body.role == "student" else None, department=body.department,
             year_of_study=body.year_of_study, employee_id=body.employee_id)
    db.add(u)
    db.flush()
    return {"token": create_token(u.id, u.role, u.college_id), "user": user_out(u)}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email))
    if u is None or not verify_password(body.password, u.password_hash):
        raise Unauthorized("Wrong email or password")
    return {"token": create_token(u.id, u.role, u.college_id), "user": user_out(u)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.put("/me/profile")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db),
                   rt: AgentRuntime = Depends(get_runtime)):
    data = body.model_dump(exclude_none=True)
    associate_only = {"experience_years", "skill_cluster", "bench_days", "current_project", "project_start_date",
                      "project_end_date"}
    if user.role != "associate" and associate_only & set(data):
        raise Invalid("Employee fields are only for associates")
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    rt.publish("profile.updated", {"fields": sorted(data)}, user_id=user.id)
    return user_out(user)


@router.get("/me/claims")
def get_claims(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The user's own self-reported skills (each with its level and where it comes from)."""
    rows = db.scalars(select(SkillClaim).where(SkillClaim.user_id == user.id).order_by(SkillClaim.id))
    return [{"technology_id": r.technology_id, "level": r.claimed_level, "source": r.source} for r in rows]


@router.put("/me/claims")
def set_claims(body: list[ClaimIn], user: User = Depends(current_user), db: Session = Depends(get_db),
               rt: AgentRuntime = Depends(get_runtime)):
    rows = profiling.set_claims(db, user, [c.model_dump() for c in body])
    db.commit()
    rt.publish("profile.updated", {"claims": len(rows)}, user_id=user.id)
    return [{"technology_id": r.technology_id, "level": r.claimed_level, "source": r.source} for r in rows]


@router.get("/me/skill-profile")
def skill_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return profiling.skill_profile(db, user)
