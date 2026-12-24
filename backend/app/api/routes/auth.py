"""Registration, login and profile."""
from __future__ import annotations

from datetime import date

from app.core import sessions
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runtime
from app.api.ratelimit import RateLimiter, client_ip, get_limiter
from app.api.security import Unauthorized, create_token, hash_password, verify_password
from app.config import settings
from app.core import accounts, activity, emails, mailer, profiling
from app.core.validation import Certification, EmployeeId, Interest, NamePart, Location, NewPassword, PersonName, Place, password_not_email, place
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.db.models import College, SkillClaim, User

router = APIRouter(prefix="/api", tags=["auth & profile"])


EMAIL_MAX = 200  # users.email and invites.email are String(200)


def _email_fits(v: str) -> str:
    if len(v) > EMAIL_MAX:
        raise ValueError(f"Email addresses are limited to {EMAIL_MAX} characters")
    return v


class RegisterIn(BaseModel):
    """Request body for open sign-up (only when open sign-up is switched on; TalentPath is invite-only)."""
    email: EmailStr
    name: PersonName
    password: NewPassword
    role: str = Field(pattern="^(student|associate)$", description="Mentor and manager accounts are provisioned")
    college_id: int | None = None
    department: place(100) | None = None
    year_of_study: int | None = Field(default=None, ge=1, le=6)
    employee_id: EmployeeId | None = None

    _email_len = field_validator("email")(_email_fits)


class LoginIn(BaseModel):
    """Request body for signing in: email, password, and the two-factor or recovery code when it is on."""
    otp: str = Field(default='', pattern=r'^(?:[0-9]{0,6}|[a-fA-F0-9]{16})$')
    email: EmailStr
    password: str = Field(max_length=128)


class ProfileIn(BaseModel):
    """Request body for editing one's own profile; fields not allowed for the role are refused."""
    name: PersonName | None = None
    first_name: NamePart | None = None  # first, middle and last are joined into the name shown everywhere
    middle_name: NamePart | None = None
    last_name: NamePart | None = None
    department: place(100) | None = None
    year_of_study: int | None = Field(default=None, ge=1, le=6)
    interests: list[Interest] | None = Field(default=None, max_length=20)
    career_goal: place(300) | None = None
    daily_learning_hours: float | None = Field(default=None, ge=1, le=24)
    experience_years: float | None = Field(default=None, ge=0, le=60)
    skill_cluster: Place | None = None
    bench_days: int | None = Field(default=None, ge=0, le=365)
    current_project: Place | None = None
    project_start_date: date | None = None
    project_end_date: date | None = None
    permanent_location: Location | None = None
    current_location: Location | None = None
    certifications: list[Certification] | None = Field(default=None, max_length=30)


class ClaimIn(BaseModel):
    """Request body for one claimed skill: the technology, the level (0–4), the source and the certificate."""
    technology_id: str
    level: int = Field(ge=0, le=4)
    source: str = Field(default="self", pattern="^(self|certificate|experience)$")
    certificate_id: int | None = None


def user_out(u: User, db: Session | None = None) -> dict:
    """Serialise the signed-in user for the website: account and profile fields and the profile picture."""
    fields = ["id", "email", "name", "role", "college_id", "department", "year_of_study", "employee_id",
              "experience_years", "skill_cluster", "current_project", "bench_days", "permanent_location",
              "current_location", "certifications", "interests", "career_goal", "daily_learning_hours", "is_synthetic"]
    out = {f: getattr(u, f) for f in fields}
    for f in ("project_start_date", "project_end_date"):
        v = getattr(u, f)
        out[f] = v.isoformat() if v else None
    if db is not None:
        out["avatar"] = activity.avatar_url(db, u.id)
        from app.db.models import Passport
        record = db.get(Passport, u.id)
        if record:
            prefs = record.sections.get("Preferences", [{}])[0]
            out["learning_alerts"] = prefs.get("Learning reminders") != "Off"
            out["message_alerts"] = prefs.get("Message notifications") != "Off"
    return out


@router.get("/colleges")
def colleges(db: Session = Depends(get_db)):
    """List all colleges (for sign-up and invite forms)."""
    return [{"id": c.id, "name": c.name, "city": c.city, "is_synthetic": c.is_synthetic}
            for c in db.scalars(select(College).order_by(College.name))]


@router.get("/public-config")
def public_config():
    """What the sign-in screen may offer: demo accounts, open sign-up, email password reset."""
    return {"demo_accounts": settings.seed_demo, "open_signup": settings.open_signup,
            "email_enabled": settings.email_enabled, "privacy_version": accounts.PRIVACY_VERSION}


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    """Open sign-up for a student or associate. Refused unless open sign-up is switched on, because TalentPath is
    invite-only.
    """
    if not settings.open_signup:
        raise Forbidden("TalentPath is invite-only. Ask your mentor or administrator for an invite.",
                        code="invite_only")
    email = body.email.strip().lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise Conflict("Email already registered")
    try:
        password_not_email(body.password, email)
    except ValueError as e:
        raise Invalid(str(e)) from None
    if body.role == "student":
        if not body.college_id or db.get(College, body.college_id) is None:
            raise Invalid("Students must choose their college")
    if body.employee_id and db.scalar(select(User.id).where(func.lower(User.employee_id) == body.employee_id.lower())):
        raise Conflict("Employee ID already assigned")
    u = User(email=email, name=body.name, password_hash=hash_password(body.password), role=body.role,
             college_id=body.college_id if body.role == "student" else None, department=body.department,
             year_of_study=body.year_of_study, employee_id=body.employee_id)
    db.add(u)
    db.flush()
    if u.employee_id:
        from app.db.models import Passport
        db.add(Passport(user_id=u.id, employee=u.employee_id.lower()))
    activity.record_login(db, u)
    return {"token": sessions.issue(db, u), "user": user_out(u, db)}


_DUMMY_HASH = hash_password("timing-equaliser-not-a-password")


@router.post("/auth/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db), limiter: RateLimiter = Depends(get_limiter)):
    """Sign in with email and password (and the two-factor code when it is on). Limited to 20 tries per IP address and 5
    per email; an unknown email takes as long as a wrong password, so accounts cannot be discovered. Returns the
    sign-in token and the user.
    """
    email = body.email.strip().lower()
    keys = (f"login:ip:{client_ip(request)}", f"login:email:{email}")
    limiter.check(keys[0], 20)
    limiter.check(keys[1], 5)
    u = db.scalar(select(User).where(User.email == body.email)) \
        or db.scalar(select(User).where(func.lower(User.email) == email).order_by(User.id))
    # an unknown email costs the same bcrypt check as a wrong password, so timing does not reveal accounts
    if not verify_password(body.password, u.password_hash if u else _DUMMY_HASH) or u is None:
        for k in keys:
            limiter.hit(k)
        raise Unauthorized("Wrong email or password")
    sessions.check_factor(db, u, body.otp, limiter)
    if accounts.is_disabled(db, u.id):
        raise Unauthorized("This account's access has been removed. Contact your mentor or administrator.")
    activity.record_login(db, u)
    return {"token": sessions.issue(db, u), "user": user_out(u, db)}


class ForgotIn(BaseModel):
    """Request body: the email to send a password-reset link to."""
    email: EmailStr


@router.post("/auth/forgot", status_code=202)
def forgot(body: ForgotIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
           limiter: RateLimiter = Depends(get_limiter)):
    """Emails a reset link. An address with no account is told so, so the user can try the one they registered with
    (a product decision: it lets anyone check whether an email is registered; the rate limit slows that down)."""
    key = f"forgot:ip:{client_ip(request)}"
    limiter.check(key, 5)
    limiter.hit(key)
    email = body.email.strip().lower()
    u = db.scalar(select(User).where(func.lower(User.email) == email).order_by(User.id))
    if u is None:
        raise NotFound("No TalentPath account uses this email. Enter the email address you registered with.",
                       code="email_not_registered")
    if accounts.is_disabled(db, u.id):
        raise Forbidden("This account's access has been removed. Contact your mentor or administrator.",
                        code="account_disabled")
    if settings.email_enabled:
        raw = accounts.create_reset(db, u)
        db.commit()
        background.add_task(mailer.send, u.email, *emails.password_reset(accounts.reset_link(raw)))
    return {"email_enabled": settings.email_enabled}


class ResetIn(BaseModel):
    """Request body for setting a new password from a reset link."""
    otp: str = Field(default='', pattern=r'^(?:[0-9]{0,6}|[a-fA-F0-9]{16})$')
    token: str = Field(min_length=20, max_length=200)
    password: NewPassword


@router.post("/auth/reset")
def reset(body: ResetIn, request: Request, db: Session = Depends(get_db), limiter: RateLimiter = Depends(get_limiter)):
    """Set a new password from a one-time reset link (and the two-factor code when it is on). Rate-limited per IP
    address.
    """
    key = f"reset:ip:{client_ip(request)}"
    limiter.check(key, 10)
    try:
        u = accounts.reset_password(db, body.token, body.password)
    except Exception:
        limiter.hit(key)
        raise
    sessions.check_factor(db, u, body.otp, limiter)
    sessions.revoke(db, u)
    activity.record_login(db, u)
    return {"token": sessions.issue(db, u), "user": user_out(u, db)}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the signed-in user."""
    return user_out(user, db)


class AvatarIn(BaseModel):
    """Request body: the new profile picture as an image data URL."""
    image: str = Field(max_length=800_000, description="A data URL: data:image/png|jpeg|webp;base64,...")


@router.put("/me/avatar")
def set_avatar(body: AvatarIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Your profile picture: a PNG, JPEG or WebP image of at most 512 KB (the website shrinks it first)."""
    sessions.audit(db, user, "Updated profile photo")
    return {"avatar": activity.set_avatar(db, user, body.image)}


@router.delete("/me/avatar")
def remove_avatar(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Remove the signed-in user's profile picture."""
    sessions.audit(db, user, "Removed profile photo")
    activity.remove_avatar(db, user)
    return {"avatar": None}


@router.put("/me/profile")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db),
                   rt: AgentRuntime = Depends(get_runtime)):
    """Update the signed-in user's own profile; publishes profile.updated."""
    data = body.model_dump(exclude_none=True)
    associate_only = {"experience_years", "skill_cluster", "bench_days", "current_project", "project_start_date",
                      "project_end_date"}
    if user.role not in {"associate", "manager"} and associate_only & set(data):
        raise Invalid("Employee fields are only for associates and managers")
    if {"current_project", "project_start_date", "project_end_date", "bench_days"} & data.keys():
        raise Forbidden("Project assignments and bench time are managed by your organization")
    from app.db.models import Passport
    passport = db.get(Passport, user.id)
    if passport and "experience_years" in data:
        relevant = passport.sections.get("Career", [{}])[0].get("Relevant experience (years)")
        if relevant and float(relevant) > data["experience_years"]:
            raise Invalid("Total experience must cover your relevant experience")
    sessions.audit(db, user, "Updated personal details")
    if user.role in {"manager","associate"} and "department" in data:
        raise Forbidden("Your department is managed by your organization")
    if user.role == "admin" and {"interests", "career_goal", "certifications", "daily_learning_hours"} & data.keys():
        raise Invalid("Learning details are not used for administrator accounts")
    if user.role != "student" and "year_of_study" in data:
        raise Invalid("Year of study is only available to students")
    if passport and {"year_of_study", "department", "name"} & data.keys():
        passport.sections = {k:v for k,v in passport.sections.items() if k != "Education review"}
    parts = [data.pop(k, None) for k in ("first_name", "middle_name", "last_name")]
    if any(p is not None for p in parts):
        if not parts[0]:
            raise Invalid("Enter your first name (at least 2 letters)")
        data["name"] = " ".join(p for p in parts if p)
    if "name" in data:
        data["name"] = " ".join(data["name"].split())
        if len(data["name"]) < 2:
            raise Invalid("Enter your name")
    for key in ("interests", "certifications"):
        if key in data:  # trimmed, no empty or repeated entries
            data[key] = list(dict.fromkeys(x.strip()[:160] for x in data[key] if x.strip()))
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    rt.publish("profile.updated", {"fields": sorted(data)}, user_id=user.id)
    return user_out(user)


@router.get("/me/claims")
def get_claims(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The user's own self-reported skills (each with its level and where it comes from)."""
    return profiling.claims_out(db, user)


@router.put("/me/claims")
def set_claims(body: list[ClaimIn], user: User = Depends(current_user), db: Session = Depends(get_db),
               rt: AgentRuntime = Depends(get_runtime)):
    """Replace the signed-in user's claimed skills (one per technology and source); publishes profile.updated. Claims
    never count as verified.
    """
    if len({(c.technology_id, c.source) for c in body}) != len(body):
        raise Invalid("Each technology can be claimed once per source")
    sessions.audit(db, user, "Updated self-assessment")
    rows = profiling.set_claims(db, user, [c.model_dump() for c in body])
    db.commit()
    rt.publish("profile.updated", {"claims": len(rows)}, user_id=user.id)
    return profiling.claims_out(db, user)


@router.get("/me/skill-profile")
def skill_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the signed-in user's claimed, assessed and verified skills."""
    return profiling.skill_profile(db, user)
