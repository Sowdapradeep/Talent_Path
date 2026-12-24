"""Skill levels granted by an administrator (part of C06 Skill profile).

An administrator may grant a learner a skill level by hand, with a reason, for example a certification or interview
checked outside TalentPath. A grant is kept apart from verification on purpose:

- it is shown as "Granted by administrator" with its reason, never as "Verified";
- candidate ranking (C15) and verification (C14) never read it, so only evidence can make a skill verified;
- every grant and revocation is written to the learner's account log with the administrator who did it.

One active grant per learner and technology: granting again replaces the earlier one.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import access, catalog, sessions
from app.core.errors import Invalid, NotFound
from app.db.models import SkillGrant, User, utcnow

GRANTABLE_ROLES = {"student", "associate", "mentor", "manager"}
LEVELS = range(1, 5)
REASON_MIN, REASON_MAX = 3, 300


def _out(db: Session, g: SkillGrant) -> dict:
    return {"id": g.id, "technology_id": g.technology_id, "technology": catalog.get_technology(db, g.technology_id).name,
            "level": g.level, "reason": g.reason, "granted_at": g.granted_at.isoformat()}


def active_for(db: Session, user_id: int) -> list[dict]:
    """Return the learner's grants that are not revoked, newest first."""
    rows = db.scalars(select(SkillGrant).where(SkillGrant.user_id == user_id, SkillGrant.revoked_at.is_(None))
                      .order_by(SkillGrant.granted_at.desc(), SkillGrant.id.desc()))
    return [_out(db, g) for g in rows]


def grant(db: Session, admin: User, user_id: int, technology_id: str, level: int, reason: str) -> dict:
    """Grant a learner a skill level (administrators only). The learner must have a learning role, the technology
    must exist, the level must be 1 to 4 and the reason 3 to 300 characters. An earlier active grant for the same
    technology is revoked. Returns the new grant."""
    access.require(admin, "skill.grant")
    target = db.get(User, user_id)
    if target is None:
        raise NotFound("Person not found")
    if target.role not in GRANTABLE_ROLES:
        raise Invalid("Skills can be granted only to students, associates, mentors and managers")
    tech = catalog.get_technology(db, technology_id)
    if level not in LEVELS:
        raise Invalid("Choose a level from 1 to 4")
    reason = " ".join((reason or "").split())
    if not REASON_MIN <= len(reason) <= REASON_MAX:
        raise Invalid(f"Give a reason of {REASON_MIN} to {REASON_MAX} characters")
    now = utcnow()
    for old in db.scalars(select(SkillGrant).where(SkillGrant.user_id == user_id, SkillGrant.technology_id == tech.id,
                                                   SkillGrant.revoked_at.is_(None))):
        old.revoked_at, old.revoked_by = now, admin.id
    g = SkillGrant(user_id=user_id, technology_id=tech.id, level=level, reason=reason, granted_by=admin.id,
                   granted_at=now)
    db.add(g)
    sessions.audit(db, target, f"Skill granted by administrator: {tech.name} L{level} ({reason})", admin)
    db.flush()
    return _out(db, g)


def revoke(db: Session, admin: User, user_id: int, grant_id: int) -> None:
    """Revoke one of a learner's active grants (administrators only)."""
    access.require(admin, "skill.grant")
    g = db.get(SkillGrant, grant_id)
    if g is None or g.user_id != user_id or g.revoked_at is not None:
        raise NotFound("Grant not found")
    g.revoked_at, g.revoked_by = utcnow(), admin.id
    target = db.get(User, user_id)
    sessions.audit(db, target, f"Skill grant revoked by administrator: {catalog.get_technology(db, g.technology_id).name}",
                   admin)
