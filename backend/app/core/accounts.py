"""Accounts for a real deployment (no demo data).

Access is given, not taken:
- a Virtusa administrator adds colleges and invites managers, mentors, associates (and other admins);
- a manager invites mentors for the colleges granted to them;
- a mentor invites the students of their own college.
An invite is a one-time link; the invited person sets their name and password and accepts the privacy
notice. Password reset is a one-time link too: emailed when email is configured, and an admin (any user)
or a mentor (their students) can also create one to hand over. Only SHA-256 hashes of link tokens are stored."""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.security import hash_password
from app.config import settings
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.core import activity, validation
from app.db.models import (AccountStatus, College, ConsentRecord, Invite, ManagerCollegeGrant, PasswordReset, User,
                           utcnow)

PRIVACY_VERSION = "2026-12-15.3"
ADMIN_INVITES = {"admin", "manager", "associate", "mentor", "student", "tester"}
MANAGER_INVITES = {"associate", "mentor"}


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _new_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, _hash(raw)


def invite_link(raw: str) -> str:
    """Build the public invite URL for a raw (unhashed) invite token."""
    return f"{settings.public_url}/invite/{raw}"


def reset_link(raw: str) -> str:
    """Build the public password-reset URL for a raw (unhashed) reset token."""
    return f"{settings.public_url}/reset/{raw}"


# ---------- account status ----------

def is_disabled(db: Session, user_id: int) -> bool:
    """Return True if the account's access has been removed."""
    return db.get(AccountStatus, user_id) is not None


def _granted(db: Session, manager: User) -> set[int]:
    return set(db.scalars(select(ManagerCollegeGrant.college_id).where(ManagerCollegeGrant.manager_id == manager.id)))


def can_manage(db: Session, viewer: User, target: User) -> bool:
    """Admins manage every account but their own; managers manage associates and the mentors of their granted
    colleges; mentors manage the students of their college."""
    if viewer.id == target.id:
        return False
    if viewer.role == "admin":
        return True
    from app.core import testing
    if not testing.same_world(db, viewer, target):
        return False  # a tester's test accounts and real people never manage each other
    if viewer.role == "manager":
        return target.role == "associate" or (target.role == "mentor" and target.college_id in _granted(db, viewer))
    return viewer.role == "mentor" and target.role == "student" and target.college_id == viewer.college_id


def _require_manage(db: Session, viewer: User, target: User) -> None:
    if not can_manage(db, viewer, target):
        raise Forbidden("You cannot manage this account", code="user_out_of_scope")


def invite_scope(db: Session, viewer: User) -> dict:
    """Which roles the viewer may invite, and into which colleges (for the invite form)."""
    if viewer.role == "admin":
        roles = ["manager", "associate", "mentor", "student", "admin", "tester"]
        colleges = list(db.scalars(select(College).order_by(College.name)))
    elif viewer.role == "manager":
        ids = _granted(db, viewer)
        roles = ["associate", "mentor"]
        colleges = list(db.scalars(select(College).where(College.id.in_(ids or {-1})).order_by(College.name)))
    elif viewer.role == "mentor":
        roles = ["student"]
        colleges = [c for c in [db.get(College, viewer.college_id)] if c] if viewer.college_id else []
    else:
        raise Forbidden("Only administrators, managers and mentors invite people", code="capability_denied")
    return {"roles": roles, "colleges": [{"id": c.id, "name": c.name, "city": c.city} for c in colleges]}


def set_disabled(db: Session, viewer: User, target: User, disabled: bool) -> None:
    """Remove or give back a person's access, if the viewer is allowed to manage them."""
    _require_manage(db, viewer, target)
    row = db.get(AccountStatus, target.id)
    if disabled and row is None:
        db.add(AccountStatus(user_id=target.id, disabled_by=viewer.id))
    elif not disabled and row is not None:
        db.delete(row)
    db.flush()


# ---------- colleges ----------

def _require_admin(user: User) -> None:
    if user.role != "admin":
        raise Forbidden("Only an administrator can do this", code="capability_denied")


def add_college(db: Session, user: User, name: str, city: str = "") -> College:
    """Administrators add colleges; a manager can too (while inviting a mentor), and the new college is then
    granted to that manager, so they can invite and manage its mentors."""
    if user.role not in ("admin", "manager"):
        raise Forbidden("Only an administrator or a manager can add a college", code="capability_denied")
    name = " ".join(name.split())
    if not name:
        raise Invalid("College name is required")
    if db.scalar(select(College).where(func.lower(College.name) == name.lower())):
        raise Conflict("A college with this name already exists. Choose it from the list.")
    c = College(name=name, city=city.strip(), is_synthetic=False)
    db.add(c)
    db.flush()
    if user.role == "manager":
        db.add(ManagerCollegeGrant(manager_id=user.id, college_id=c.id))
        db.flush()
    return c


def set_manager_colleges(db: Session, admin: User, manager: User, college_ids: list[int]) -> list[int]:
    """Replace a manager's college grants with the given colleges (administrators only); returns the granted ids."""
    _require_admin(admin)
    if manager.role != "manager":
        raise Invalid("Colleges can only be granted to a manager")
    ids = sorted(set(college_ids))
    for cid in ids:
        if db.get(College, cid) is None:
            raise NotFound(f"College {cid} not found")
    for g in db.scalars(select(ManagerCollegeGrant).where(ManagerCollegeGrant.manager_id == manager.id)):
        db.delete(g)
    db.flush()
    for cid in ids:
        db.add(ManagerCollegeGrant(manager_id=manager.id, college_id=cid))
    db.flush()
    return ids


# ---------- invites ----------

def _invite_state(inv: Invite) -> str:
    if inv.accepted_at:
        return "accepted"
    if inv.revoked_at:
        return "revoked"
    if inv.expires_at < utcnow():
        return "expired"
    return "open"


def create_invite(db: Session, inviter: User, email: str, role: str, college_id: int | None = None,
                  manager_college_ids: list[int] | None = None) -> tuple[Invite, str]:
    """Create a one-time invite for an email and role, enforcing who may invite whom (admin: any role; manager:
    associates and mentors of granted colleges; mentor: own students). Returns the invite and its raw token, which is
    shown or emailed once and stored only as a hash.
    """
    email = email.strip().lower()
    if inviter.role == "admin":
        if role not in ADMIN_INVITES:
            raise Invalid("Choose a role: manager, associate, mentor, student, administrator or tester")
    elif inviter.role == "manager":
        if role not in MANAGER_INVITES:
            raise Forbidden("Managers invite associates and mentors", code="capability_denied")
        if role == "mentor" and (not college_id or college_id not in _granted(db, inviter)):
            raise Forbidden("Choose one of the colleges you are responsible for", code="college_out_of_scope")
    elif inviter.role == "mentor":
        if role != "student":
            raise Forbidden("Mentors can only invite students", code="capability_denied")
        college_id = inviter.college_id
    else:
        raise Forbidden("Only administrators, managers and mentors can invite people", code="capability_denied")
    if role in ("student", "mentor"):
        if not college_id or db.get(College, college_id) is None:
            raise Invalid("Choose the college for this " + role)
    else:
        college_id = None
    grants = sorted(set(manager_college_ids or [])) if role == "manager" else []
    if role == "manager" and not grants:
        raise Invalid("Choose at least one college this manager can see", code="manager_needs_college")
    for cid in grants:
        if db.get(College, cid) is None:
            raise NotFound(f"College {cid} not found")
    existing = db.scalar(select(User).where(func.lower(User.email) == email))
    if existing is not None:
        _check_reinvite(db, inviter, existing)
    for old in db.scalars(select(Invite).where(Invite.email == email, Invite.accepted_at.is_(None),
                                               Invite.revoked_at.is_(None))):
        old.revoked_at = utcnow()  # a new invite replaces any open one
    raw, h = _new_token()
    inv = Invite(token_hash=h, email=email, role=role, college_id=college_id, manager_college_ids=grants,
                 invited_by=inviter.id, expires_at=utcnow() + timedelta(days=settings.invite_days))
    db.add(inv)
    db.flush()
    return inv, raw


def _check_reinvite(db: Session, inviter: User, existing: User) -> None:
    """An email that already has an account can be invited again only by an administrator, and only when that
    account's access was removed: accepting the invite then restores the account with the new role."""
    from app.core import testing
    if not is_disabled(db, existing.id):
        if inviter.role == "admin":
            raise Conflict("This email already has an account. To give them a different role, use Change role "
                           "on People.", code="account_exists")
        raise Conflict("This email already has an account", code="account_exists")
    if inviter.role != "admin":
        raise Conflict("This person's access was removed. Use Give back on People, or ask an administrator "
                       "to invite them again.", code="account_removed")
    if testing.tester_of(db, existing) is not None and existing.role != "tester":
        raise Conflict("This is a tester's test account and cannot be invited", code="account_exists")


def is_reinvite(db: Session, email: str) -> bool:
    """True when this invite goes to an account whose access was removed (accepting it restores the account)."""
    u = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    return u is not None and is_disabled(db, u.id)


BULK_MAX = 100
_EMAIL = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")


def split_emails(text: str) -> tuple[list[str], list[str]]:
    """Emails from pasted text or a CSV file (commas, semicolons, spaces or new lines between them).
    Returns (unique emails in order, pieces that are not emails). A CSV header such as "email" is ignored."""
    found: list[str] = []
    bad: list[str] = []
    for piece in re.split(r"[\s,;]+", text or ""):
        piece = piece.strip().strip('"<>').strip()
        if not piece or piece.lower() in ("email", "e-mail", "emails", "mail"):
            continue
        if _EMAIL.fullmatch(piece):
            e = piece.lower()
            if e not in found:
                found.append(e)
        else:
            bad.append(piece)
    return found, bad


def create_invites_bulk(db: Session, inviter: User, emails: list[str], role: str, college_id: int | None = None,
                        manager_college_ids: list[int] | None = None) -> list[dict]:
    """One invite per email, same role and college. The role and college are checked once (an error there
    stops everything); an email that already has an account is skipped and reported, the rest are invited."""
    if not emails:
        raise Invalid("Add at least one email")
    if len(emails) > BULK_MAX:
        raise Invalid(f"Up to {BULK_MAX} emails at a time")
    results: list[dict] = []
    for email in emails:
        try:
            with db.begin_nested():
                inv, raw = create_invite(db, inviter, email, role, college_id, manager_college_ids)
            results.append({"email": inv.email, "status": "invited", "invite": inv, "raw": raw})
        except Conflict as e:
            results.append({"email": email, "status": "skipped", "reason": str(e)})
    return results


def _open_invite(db: Session, raw: str) -> Invite:
    inv = db.scalar(select(Invite).where(Invite.token_hash == _hash(raw)))
    if inv is None or _invite_state(inv) != "open":
        raise NotFound("This invite link is not valid. It may have expired, been used or been withdrawn.",
                       code="invite_invalid")
    return inv


def invite_details(db: Session, raw: str) -> dict:
    """Return what the invite page shows for a raw token: email, role, college, expiry and the privacy notice version.
    """
    inv = _open_invite(db, raw)
    college = db.get(College, inv.college_id) if inv.college_id else None
    return {"email": inv.email, "role": inv.role, "college": college.name if college else None,
            "expires_at": inv.expires_at.isoformat(), "privacy_version": PRIVACY_VERSION}


def accept_invite(db: Session, raw: str, name: str, password: str, consent: bool, department: str | None = None,
                  year_of_study: int | None = None, employee_id: str | None = None) -> User:
    """Accept an invite: check consent, create the account (or restore a removed account re-invited by an
    administrator), record the privacy consent and return the user.
    """
    if not consent:
        raise Invalid("Please read and accept the privacy notice to continue", code="consent_required")
    inv = _open_invite(db, raw)
    existing = db.scalar(select(User).where(func.lower(User.email) == inv.email.lower()))
    if existing is not None:
        inviter = db.get(User, inv.invited_by) if inv.invited_by else None
        if not (is_disabled(db, existing.id) and inviter is not None and inviter.role == "admin"):
            raise Conflict("This email already has an account")
        return _restore(db, inv, existing, name, password, department, year_of_study, employee_id)
    if employee_id and db.scalar(select(User.id).where(func.lower(User.employee_id) == employee_id.lower())):
        raise Conflict("Employee ID already assigned")
    _not_email(password, inv.email)
    u = User(email=inv.email, name=" ".join(name.split()), password_hash=hash_password(password), role=inv.role,
             college_id=inv.college_id, department=department if inv.role in ("student", "mentor") else None,
             year_of_study=year_of_study if inv.role == "student" else None,
             employee_id=employee_id if inv.role in ("associate", "manager") else None, is_synthetic=False)
    db.add(u)
    db.flush()
    if u.employee_id:
        from app.db.models import Passport
        db.add(Passport(user_id=u.id, employee=u.employee_id.lower()))
    for cid in inv.manager_college_ids or []:
        db.add(ManagerCollegeGrant(manager_id=u.id, college_id=cid))
    db.add(ConsentRecord(user_id=u.id, version=PRIVACY_VERSION))
    inv.accepted_at, inv.accepted_user_id = utcnow(), u.id
    db.flush()
    return u


def _apply_role(db: Session, u: User, role: str, college_id: int | None, grants: list[int]) -> None:
    """Set the role and the fields that go with it; the details of other roles are cleared."""
    from app.db.models import Passport
    record = db.get(Passport, u.id)
    if record and (role != u.role or college_id != u.college_id):
        record.sections = {k:v for k,v in record.sections.items() if k not in {
            "Education", "Education review", "Career", "Internship", "Allocation", "Assignment", "Employment", "Leadership", "Teaching"}}
        record.registration = None
        if role not in ("manager","associate"):
            record.employee = None
    u.role = role
    u.college_id = college_id if role in ("student", "mentor") else None
    if role not in ("student", "mentor"):
        u.department = None
    if role != "student":
        u.year_of_study = None
    if role not in ("associate", "manager"):
        u.employee_id = None
    for g in db.scalars(select(ManagerCollegeGrant).where(ManagerCollegeGrant.manager_id == u.id)):
        db.delete(g)
    db.flush()
    for cid in grants if role == "manager" else []:
        db.add(ManagerCollegeGrant(manager_id=u.id, college_id=cid))


def _restore(db: Session, inv: Invite, u: User, name: str, password: str, department: str | None,
             year_of_study: int | None, employee_id: str | None) -> User:
    """An administrator re-invited a removed account: the same account comes back with the invite's role, the new
    name and password, and access given back. Its learning history is kept. The new password ends old sessions."""
    _not_email(password, u.email)
    u.name = " ".join(name.split())
    u.password_hash = hash_password(password)
    _apply_role(db, u, inv.role, inv.college_id, list(inv.manager_college_ids or []))
    if inv.role in ("student", "mentor"):
        u.department = department
    if inv.role == "student":
        u.year_of_study = year_of_study
    if inv.role in ("associate", "manager"):
        if employee_id and db.scalar(select(User.id).where(User.id!=u.id, func.lower(User.employee_id)==employee_id.lower())):
            raise Conflict("Employee ID already assigned")
        u.employee_id = employee_id
        from app.core.passport import get_record
        record = get_record(db, u)
        record.employee = employee_id.lower() if employee_id else None
        record.sections = {k:v for k,v in record.sections.items() if k != "Employment"}
        db.add(record)
    row = db.get(AccountStatus, u.id)
    if row is not None:
        db.delete(row)
    db.add(ConsentRecord(user_id=u.id, version=PRIVACY_VERSION))
    inv.accepted_at, inv.accepted_user_id = utcnow(), u.id
    db.flush()
    return u


def change_role(db: Session, admin: User, target: User, role: str, college_id: int | None = None,
                manager_college_ids: list[int] | None = None) -> User:
    """An administrator changes someone's role (not their own). Student and mentor need a college; a manager needs
    at least one college to be responsible for. Learning history is kept."""
    from app.core import testing
    _require_admin(admin)
    if admin.id == target.id:
        raise Forbidden("You cannot change your own role", code="capability_denied")
    if role not in ADMIN_INVITES:
        raise Invalid("Choose a role: manager, associate, mentor, student, administrator or tester")
    if testing.tester_of(db, target) is not None and target.role != "tester":
        raise Invalid("This is a tester's test account; its role cannot be changed")
    if role in ("student", "mentor"):
        if not college_id or db.get(College, college_id) is None:
            raise Invalid("Choose the college for this " + role)
    grants = sorted(set(manager_college_ids or [])) if role == "manager" else []
    if role == "manager" and not grants:
        raise Invalid("Choose at least one college this manager can see", code="manager_needs_college")
    for cid in grants:
        if db.get(College, cid) is None:
            raise NotFound(f"College {cid} not found")
    _apply_role(db, target, role, college_id, grants)
    db.flush()
    return target


def invites_for(db: Session, viewer: User) -> list[Invite]:
    """Return the invites this person may see: all for administrators, their own for managers and mentors (newest first,
    at most 500).
    """
    if viewer.role == "admin":
        q = select(Invite)
    elif viewer.role in ("mentor", "manager"):
        q = select(Invite).where(Invite.invited_by == viewer.id)
    else:
        raise Forbidden("Only administrators, managers and mentors have invites", code="capability_denied")
    return list(db.scalars(q.order_by(Invite.id.desc()).limit(500)))


def invite_out(inv: Invite) -> dict:
    """Serialise an invite for the API, including its state (open, accepted, expired or revoked)."""
    return {"id": inv.id, "email": inv.email, "role": inv.role, "college_id": inv.college_id,
            "manager_college_ids": inv.manager_college_ids or [], "state": _invite_state(inv),
            "created_at": inv.created_at.isoformat(), "expires_at": inv.expires_at.isoformat()}


def revoke_invite(db: Session, viewer: User, invite_id: int) -> Invite:
    """Revoke an open invite created by the viewer (administrators may revoke any)."""
    inv = db.get(Invite, invite_id)
    if inv is None or not (viewer.role == "admin" or inv.invited_by == viewer.id):
        raise NotFound("Invite not found")
    if _invite_state(inv) == "open":
        inv.revoked_at = utcnow()
        db.flush()
    return inv


# ---------- people ----------

def people_for(db: Session, viewer: User) -> list[User]:
    """Return the accounts this person manages: everyone for administrators, associates and mentors of granted colleges
    for managers, their college's students for mentors.
    """
    from app.core import testing
    if viewer.role == "admin":
        q = select(User)
    elif viewer.role == "manager":
        q = select(User).where((User.role == "associate")
                               | ((User.role == "mentor") & User.college_id.in_(_granted(db, viewer) or {-1})))
    elif viewer.role == "mentor":
        q = select(User).where(User.role == "student", User.college_id == (viewer.college_id or -1))
    else:
        raise Forbidden("Only administrators, managers and mentors manage people", code="capability_denied")
    return list(db.scalars(q.where(testing.scope(db, viewer, User.id)).order_by(User.role, User.name)))


def person_out(db: Session, u: User) -> dict:
    """Serialise a person for the People list: role, college, manager grants, access state and last sign-in."""
    grants = sorted(db.scalars(select(ManagerCollegeGrant.college_id).where(ManagerCollegeGrant.manager_id == u.id))) \
        if u.role == "manager" else []
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role, "college_id": u.college_id,
            "manager_college_ids": grants, "disabled": is_disabled(db, u.id), "is_synthetic": u.is_synthetic,
            "last_login": _iso(activity.times(db, u.id)[0])}


def _iso(t) -> str | None:
    return t.isoformat() + "Z" if t else None


# ---------- password reset ----------

def create_reset(db: Session, user: User) -> str:
    """Create a one-time password-reset token for the user, invalidating earlier unused links; returns the raw token."""
    for old in db.scalars(select(PasswordReset).where(PasswordReset.user_id == user.id,
                                                      PasswordReset.used_at.is_(None))):
        old.used_at = utcnow()  # only the newest link works
    raw, h = _new_token()
    db.add(PasswordReset(user_id=user.id, token_hash=h,
                         expires_at=utcnow() + timedelta(minutes=settings.reset_minutes)))
    db.flush()
    return raw


def reset_for(db: Session, viewer: User, target: User) -> str:
    """A reset link an admin or mentor hands over (when email is off, or the email did not arrive)."""
    _require_manage(db, viewer, target)
    return create_reset(db, target)


def _not_email(password: str, email: str) -> None:
    try:
        validation.password_not_email(password, email)
    except ValueError as e:
        raise Invalid(str(e)) from None


def reset_password(db: Session, raw: str, password: str) -> User:
    """Set a new password from a valid, unused, unexpired reset token and mark the token used. Existing sessions end
    because the token fingerprint changes.
    """
    row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == _hash(raw)))
    if row is None or row.used_at is not None or row.expires_at < utcnow():
        raise NotFound("This reset link is not valid. It may have expired or been used already.",
                       code="reset_invalid")
    user = db.get(User, row.user_id)
    if user is None or is_disabled(db, user.id):
        raise NotFound("This reset link is not valid.", code="reset_invalid")
    _not_email(password, user.email)
    user.password_hash = hash_password(password)
    row.used_at = utcnow()
    db.flush()
    return user


def bootstrap_admin(db: Session, email: str) -> str:
    """First administrator, from the server command line: returns an invite link (no password in the shell)."""
    email = email.strip().lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise Conflict("This email already has an account")
    raw, h = _new_token()
    db.add(Invite(token_hash=h, email=email, role="admin", expires_at=utcnow() + timedelta(days=settings.invite_days)))
    db.flush()
    return raw


__all__ = ["PRIVACY_VERSION", "accept_invite", "add_college", "bootstrap_admin", "can_manage", "create_invite", "invite_scope",
           "create_reset", "invite_details", "invite_link", "invite_out", "invites_for", "is_disabled", "people_for",
           "person_out", "reset_for", "reset_link", "reset_password", "revoke_invite", "set_disabled",
           "set_manager_colleges"]
