"""Issue and track signed-in sessions. Only opaque session IDs are stored."""
import secrets
import hashlib
from datetime import timedelta

import pyotp
from sqlalchemy import update
from sqlalchemy.orm.exc import StaleDataError

from app.api.security import create_token
from app.config import settings
from app.core.errors import Invalid
from app.db.models import Passport, ProfileEvent, utcnow


def audit(db, user, action, actor=None):
    """Record a profile event (for example a password change) with who did it."""
    db.add(ProfileEvent(user_id=user.id, actor_id=(actor or user).id, action=action))


def revoke(db, user):
    """End all of a user's active sessions now."""
    db.execute(update(ProfileEvent).where(ProfileEvent.user_id == user.id,
                                        ProfileEvent.expires > utcnow()).values(expires=utcnow()))


def issue(db, user):
    """Start a new session for the user and return its sign-in token."""
    sid = secrets.token_hex(24)
    db.add(ProfileEvent(user_id=user.id, actor_id=user.id, action="Signed in", session_id=sid,
                        expires=utcnow() + timedelta(minutes=settings.jwt_minutes)))
    return create_token(user.id, user.role, user.college_id, user.password_hash, sid)


def recovery_digest(code):
    """Return the SHA-256 hash of a recovery code; only the hash is stored."""
    return hashlib.sha256(code.upper().encode("ascii")).hexdigest()


def check_factor(db, user, code, limiter):
    """If the user has two-step sign-in, check the authenticator or recovery code, with a limit on attempts."""
    row = db.get(Passport, user.id)
    if row and row.secret:
        key = f"factor:{user.id}"
        limiter.check(key, 5)
        if not code:
            raise Invalid("Enter the current six-digit code from your authenticator", code="otp_required")
        if len(code) == 6 and code.isascii() and code.isdigit() and pyotp.TOTP(row.secret).verify(code):
            return
        if len(code) == 16 and code.isascii():
            digest = recovery_digest(code)
            codes = row.sections.get("_recovery", [])
            if any(secrets.compare_digest(item, digest) for item in codes):
                row.sections = {**row.sections, "_recovery": [item for item in codes if item != digest]}
                audit(db, user, "Used a recovery code")
                try:
                    db.flush()
                except StaleDataError:
                    raise Invalid("Code already used or profile changed. Try again.") from None
                return
        limiter.hit(key)
        raise Invalid("Check the code or use a new one from your authenticator.", code="otp_invalid")
