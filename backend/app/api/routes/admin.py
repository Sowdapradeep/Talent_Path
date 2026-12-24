"""Access management: colleges, invites, people, password reset links (admins; managers for the mentors of their
colleges; mentors for their students),
and the public invite acceptance."""
from __future__ import annotations

from app.core import sessions
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.api.ratelimit import RateLimiter, client_ip, get_limiter
from app.api.routes.auth import _email_fits, user_out
from app.api.security import create_token
from app.config import settings
from app.core import accounts, activity, emails, mailer, people_profile, skill_grants
from app.core.errors import NotFound
from app.core.validation import CollegeName, EmployeeId, NewPassword, PersonName, place
from app.db.models import College, User

router = APIRouter(prefix="/api", tags=["access management"])


class CollegeIn(BaseModel):
    """Request body: a new college's name and city."""
    name: CollegeName
    city: place(100) = ""


@router.post("/admin/colleges", status_code=201)
@router.post("/colleges", status_code=201)
def add_college(body: CollegeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Add a partner college (administrators, and managers for colleges they then manage)."""
    c = accounts.add_college(db, user, body.name, body.city)
    return {"id": c.id, "name": c.name, "city": c.city, "is_synthetic": c.is_synthetic}


class InviteIn(BaseModel):
    """Request body for one invite: email, role, college, and the colleges a new manager may see."""
    email: EmailStr
    role: str = Field(pattern="^(admin|manager|mentor|associate|student|tester)$")
    college_id: int | None = None
    manager_college_ids: list[int] = Field(default_factory=list, max_length=50)

    _email_len = field_validator("email")(_email_fits)


@router.post("/invites", status_code=201)
def create_invite(body: InviteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Invite one person: create the one-time invite (within the inviter's rights), email the link, and return the
    invite with its link and whether it was emailed or re-invites a removed account.
    """
    inv, raw = accounts.create_invite(db, user, body.email, body.role, body.college_id, body.manager_college_ids)
    reinvite = accounts.is_reinvite(db, inv.email)
    db.commit()
    link = accounts.invite_link(raw)
    college = db.get(College, inv.college_id) if inv.college_id else None
    emailed = mailer.send(inv.email, *emails.invite(inv.role, college.name if college else None, link))
    return {**accounts.invite_out(inv), "link": link, "emailed": emailed, "reinvite": reinvite}


class BulkInviteIn(BaseModel):
    """Request body for inviting many people at once: the pasted emails, one role and one college."""
    emails: str = Field(max_length=20000, description="Pasted emails or the text of a CSV file")
    role: str = Field(pattern="^(admin|manager|mentor|associate|student|tester)$")
    college_id: int | None = None
    manager_college_ids: list[int] = Field(default_factory=list, max_length=50)


def _send_invite_emails(items: list[tuple[str, str, str | None, str]]) -> None:
    for to, role, college, link in items:
        mailer.send(to, *emails.invite(role, college, link))


@router.post("/invites/bulk", status_code=201)
def create_invites_bulk(body: BulkInviteIn, background: BackgroundTasks, user: User = Depends(current_user),
                        db: Session = Depends(get_db)):
    """Invite many people at once (for example a whole class). Each gets their own email and link."""
    found, bad = accounts.split_emails(body.emails)
    results = accounts.create_invites_bulk(db, user, found, body.role, body.college_id, body.manager_college_ids)
    db.commit()
    out, mails = [], []
    for r in results:
        if r["status"] == "invited":
            inv = r["invite"]
            link = accounts.invite_link(r["raw"])
            college = db.get(College, inv.college_id) if inv.college_id else None
            mails.append((inv.email, inv.role, college.name if college else None, link))
            out.append({"email": inv.email, "status": "invited", "link": link})
        else:
            out.append({"email": r["email"], "status": "skipped", "reason": r["reason"]})
    if mails and settings.email_enabled:
        background.add_task(_send_invite_emails, mails)  # sent after the reply, so a big class does not wait
    return {"results": out, "invalid": bad, "invited": len(mails), "skipped": len(out) - len(mails),
            "emailing": bool(mails) and settings.email_enabled}


@router.get("/invites/scope")
def invite_scope(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The roles and colleges this user may invite into."""
    return accounts.invite_scope(db, user)


@router.get("/invites")
def list_invites(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the invites the signed-in person may see."""
    return [accounts.invite_out(i) for i in accounts.invites_for(db, user)]


@router.delete("/invites/{invite_id}")
def revoke_invite(invite_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Revoke an open invite."""
    return accounts.invite_out(accounts.revoke_invite(db, user, invite_id))


@router.get("/invites/token/{token}")
def invite_details(token: str, request: Request, db: Session = Depends(get_db),
                   limiter: RateLimiter = Depends(get_limiter)):
    """Show what an invite link is for (email, role, college, expiry), rate-limited per IP address."""
    key = f"invite:ip:{client_ip(request)}"
    limiter.check(key, 20)
    try:
        return accounts.invite_details(db, token)
    except NotFound:
        limiter.hit(key)
        raise


class AcceptIn(BaseModel):
    """Request body for accepting an invite: name, password, privacy consent and the details the role needs."""
    name: PersonName
    password: NewPassword
    consent: bool
    department: place(100) | None = None
    year_of_study: int | None = Field(default=None, ge=1, le=6)
    employee_id: EmployeeId | None = None


@router.post("/invites/token/{token}/accept", status_code=201)
def accept_invite(token: str, body: AcceptIn, request: Request, db: Session = Depends(get_db),
                  limiter: RateLimiter = Depends(get_limiter)):
    """Accept an invite: create the account and sign the person in. Rate-limited per IP address."""
    key = f"invite:ip:{client_ip(request)}"
    limiter.check(key, 20)
    try:
        u = accounts.accept_invite(db, token, body.name, body.password, body.consent, body.department,
                                   body.year_of_study, body.employee_id)
    except NotFound:
        limiter.hit(key)
        raise
    activity.record_login(db, u)
    return {"token": sessions.issue(db, u), "user": user_out(u, db)}


@router.get("/people")
def people(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the people the signed-in person manages."""
    return [accounts.person_out(db, p) for p in accounts.people_for(db, user)]


@router.get("/people/{person_id}")
def person_profile(person_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The profile of someone the caller manages (opened from People, Mentors or My students)."""
    return people_profile.profile(db, user, _target(db, person_id))


def _target(db: Session, user_id: int) -> User:
    t = db.get(User, user_id)
    if t is None:
        raise NotFound("User not found")
    return t


@router.post("/people/{user_id}/reset-link")
def reset_link(user_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """A one-time reset link to hand to the person (valid for TALENTPATH_RESET_MINUTES)."""
    raw = accounts.reset_for(db, user, _target(db, user_id))
    return {"link": accounts.reset_link(raw), "minutes": settings.reset_minutes}


class AccessIn(BaseModel):
    """Request body: whether to remove (true) or give back (false) a person's access."""
    disabled: bool


@router.put("/people/{user_id}/access")
def set_access(user_id: int, body: AccessIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Remove or give back a person's access."""
    t = _target(db, user_id)
    accounts.set_disabled(db, user, t, body.disabled)
    return accounts.person_out(db, t)


class RoleIn(BaseModel):
    """Request body for changing a person's role, college and manager colleges."""
    role: str = Field(pattern="^(admin|manager|mentor|associate|student|tester)$")
    college_id: int | None = None
    manager_college_ids: list[int] = Field(default_factory=list, max_length=50)


@router.put("/people/{user_id}/role")
def change_role(user_id: int, body: RoleIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Administrators only: give someone a different role (their learning history is kept)."""
    t = _target(db, user_id)
    accounts.change_role(db, user, t, body.role, body.college_id, body.manager_college_ids)
    db.commit()
    return accounts.person_out(db, t)


class GrantsIn(BaseModel):
    """Request body: the colleges a manager may see (at most 50)."""
    college_ids: list[int] = Field(max_length=50)


@router.put("/people/{user_id}/colleges")
def set_manager_colleges(user_id: int, body: GrantsIn, user: User = Depends(current_user),
                         db: Session = Depends(get_db)):
    """Replace the colleges a manager may see (administrators only)."""
    t = _target(db, user_id)
    accounts.set_manager_colleges(db, user, t, body.college_ids)
    return accounts.person_out(db, t)


class SkillGrantIn(BaseModel):
    """Request body for granting a skill by hand: the technology, the level (1 to 4) and the reason."""
    technology_id: str = Field(min_length=1, max_length=60)
    level: int = Field(ge=1, le=4)
    reason: str = Field(min_length=3, max_length=300)


@router.post("/people/{user_id}/grants", status_code=201)
def grant_skill(user_id: int, body: SkillGrantIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Grant a learner a skill level by hand (administrators only). It is shown as granted, never as verified."""
    return skill_grants.grant(db, user, user_id, body.technology_id, body.level, body.reason)


@router.delete("/people/{user_id}/grants/{grant_id}", status_code=204)
def revoke_skill_grant(user_id: int, grant_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Revoke a skill grant (administrators only)."""
    skill_grants.revoke(db, user, user_id, grant_id)
