"""C06 Skill profile: claimed, assessed and verified skills, and learning goals.

Claims decide only what to assess. Assessment decides what to teach.
Only verification (assessment + viva) produces a verified skill."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog
from app.core import knowledge_graph as kg
from app.core import skill_grants
from app.core.errors import Invalid, NotFound
from app.core.mastery import mastery_map
from app.db.models import (CareerRole, Concept, LearningGoal, ProfileFile, SkillCertificate, SkillClaim, Technology,
                           User, VerifiedSkill)

ENTRY_OPTIONS = {"role", "technology", "recommendation"}


def set_claims(db: Session, user: User, claims: list[dict]) -> list[SkillClaim]:
    """Replace the user's self-reported claims. Each claim: {technology_id, level 0-4, source}."""
    for c in claims:
        catalog.get_technology(db, c["technology_id"])
        if not 0 <= int(c["level"]) <= 4:
            raise Invalid("Claimed level must be between 0 and 4")
    links: dict[str, int] = {}
    for c in claims:
        fid = c.get("certificate_id")
        if fid is None:
            continue
        doc = db.get(ProfileFile, fid)
        if c.get("source") != "certificate" or not doc or doc.user_id != user.id or doc.kind != "Certificate":
            raise Invalid("Attach one of your own uploaded certificates to a skill claimed from a certificate")
        links[c["technology_id"]] = fid
    for old in db.scalars(select(SkillClaim).where(SkillClaim.user_id == user.id)):
        db.delete(old)
    for old in db.scalars(select(SkillCertificate).where(SkillCertificate.user_id == user.id)):
        db.delete(old)
    db.flush()
    rows = [SkillClaim(user_id=user.id, technology_id=c["technology_id"], claimed_level=int(c["level"]),
                       source=c.get("source", "self")) for c in claims]
    db.add_all(rows)
    db.add_all(SkillCertificate(user_id=user.id, technology_id=t, file_id=f) for t, f in links.items())
    db.flush()
    return rows


def certificates_for(db: Session, user_id: int) -> dict[str, dict]:
    """technology_id -> {id, name} of the certificate attached to that skill."""
    q = (select(SkillCertificate.technology_id, ProfileFile.id, ProfileFile.name)
         .join(ProfileFile, ProfileFile.id == SkillCertificate.file_id)
         .where(SkillCertificate.user_id == user_id))
    return {t: {"id": i, "name": n} for t, i, n in db.execute(q)}


def claims_out(db: Session, user: User) -> list[dict]:
    """Return the user's self-claimed skill levels, with the certificate attached where the claim came from one."""
    certs = certificates_for(db, user.id)
    return [{"technology_id": r.technology_id, "level": r.claimed_level, "source": r.source,
             "certificate": certs.get(r.technology_id) if r.source == "certificate" else None}
            for r in db.scalars(select(SkillClaim).where(SkillClaim.user_id == user.id).order_by(SkillClaim.id))]


def claimed_levels(db: Session, user_id: int) -> dict[str, int]:
    """Return the highest claimed level per technology for a user."""
    out: dict[str, int] = {}
    for c in db.scalars(select(SkillClaim).where(SkillClaim.user_id == user_id)):
        out[c.technology_id] = max(out.get(c.technology_id, 0), c.claimed_level)
    return out


MAX_ACTIVE_GOALS = 4


def goal_label(db: Session, goal: LearningGoal) -> str:
    """Return a readable name for a goal: the career role, or the technology names joined with commas."""
    role = db.get(CareerRole, goal.role_id) if goal.role_id else None
    if role:
        return role.name
    names = [t.name for t in db.scalars(select(Technology).where(Technology.id.in_(goal.technology_ids or [])))]
    return ", ".join(names) or "Learning goal"


def active_goals(db: Session, user_id: int) -> list[LearningGoal]:
    """Goals in progress, newest first. Several can run side by side, each with its own roadmap."""
    return list(db.scalars(select(LearningGoal).where(LearningGoal.user_id == user_id, LearningGoal.status == "active")
                           .order_by(LearningGoal.id.desc())))


def same_goal(goal: LearningGoal, role_id: str | None, technology_ids: list[str]) -> bool:
    """Return True if a goal has the same role, or (without a role) the same set of technologies."""
    if role_id or goal.role_id:
        return goal.role_id == role_id
    return sorted(goal.technology_ids or []) == sorted(technology_ids)


def create_goal(db: Session, user: User, entry_option: str, role_id: str | None = None,
                technology_ids: list[str] | None = None) -> LearningGoal:
    """Create a learning goal for the user from an entry option (role, technology or recommendation) and return it."""
    goal, _ = add_goal(db, user, entry_option, role_id, technology_ids)
    return goal


def add_goal(db: Session, user: User, entry_option: str, role_id: str | None = None,
             technology_ids: list[str] | None = None) -> tuple[LearningGoal, bool]:
    """Start a goal alongside the ones in progress. Returns (goal, created): choosing a goal that is already
    in progress returns that goal instead of starting it twice."""
    if entry_option not in ENTRY_OPTIONS:
        raise Invalid(f"entry_option must be one of {sorted(ENTRY_OPTIONS)}")
    technology_ids = technology_ids or []
    if role_id:
        catalog.role_requirements(db, role_id)
    for t in technology_ids:
        catalog.get_technology(db, t)
    from app.core import catalog_ai
    catalog_ai.require_visible(db, user, technology_ids, role_id)
    if not role_id and not technology_ids:
        raise Invalid("Choose a career role or at least one technology")
    current = active_goals(db, user.id)
    for g in current:
        if same_goal(g, role_id, technology_ids):
            return g, False
    if len(current) >= MAX_ACTIVE_GOALS:
        raise Invalid(f"You already have {MAX_ACTIVE_GOALS} goals in progress. Stop one before starting another.",
                      code="too_many_goals")
    goal = LearningGoal(user_id=user.id, entry_option=entry_option, role_id=role_id, technology_ids=technology_ids)
    db.add(goal)
    db.flush()
    return goal, True


def stop_goal(db: Session, user: User, goal_id: int) -> LearningGoal:
    """Stop learning towards a goal. Its roadmap is closed; mastery and verified skills are kept."""
    goal = db.get(LearningGoal, goal_id)
    if goal is None or goal.user_id != user.id:
        raise NotFound("Goal not found")
    goal.status = "stopped"
    db.flush()
    return goal


def active_goal(db: Session, user_id: int) -> LearningGoal:
    """The most recently started goal in progress (the default when a request names no goal)."""
    goal = db.scalar(select(LearningGoal).where(LearningGoal.user_id == user_id, LearningGoal.status == "active")
                     .order_by(LearningGoal.id.desc()))
    if goal is None:
        raise NotFound("No active learning goal. Choose a role, a technology or a recommendation first.",
                       code="no_active_goal")
    return goal


def goal_requirements(db: Session, goal: LearningGoal) -> tuple[dict[str, int], set[str]]:
    """Required level per technology, and the full set of required concepts (incl. prerequisites)."""
    g = kg.graph(db)
    levels: dict[str, int] = {}
    if goal.role_id:
        levels.update(catalog.role_requirements(db, goal.role_id))
    for t in goal.technology_ids:
        levels[t] = max(levels.get(t, 0), 3)
    concepts: set[str] = set()
    for tech, level in levels.items():
        concepts.update(kg.concepts_for_technology(g, tech, max_difficulty=max(1, level)))
    for c in list(concepts):
        concepts |= kg.all_prereqs(g, c)
    return levels, concepts


def latest_verified(db: Session, user_id: int) -> dict[str, VerifiedSkill]:
    """Return the most recent verification result per technology for a user."""
    out: dict[str, VerifiedSkill] = {}
    for v in db.scalars(select(VerifiedSkill).where(VerifiedSkill.user_id == user_id).order_by(VerifiedSkill.id)):
        out[v.technology_id] = v
    return out


def verified_levels(db: Session, user_id: int) -> dict[str, int]:
    """Return the verified level per technology, counting only verifications that were met."""
    return {t: v.level for t, v in latest_verified(db, user_id).items() if v.met}


def skill_profile(db: Session, user: User) -> dict:
    """Return the user's full skill profile: claimed levels, assessed concepts grouped by mastery state, and
    verification history.
    """
    claims = claimed_levels(db, user.id)
    mastery = mastery_map(db, user.id)
    concepts = {c.id: c for c in db.scalars(select(Concept))}
    assessed: dict[str, dict] = {}
    for cid, m in mastery.items():
        tech = concepts[cid].technology_id
        a = assessed.setdefault(tech, {"technology_id": tech, "mastered": [], "partial": [], "not_understood": []})
        if m.state in ("mastered", "partial", "not_understood"):
            a[m.state].append({"concept_id": cid, "name": concepts[cid].name, "score": m.score,
                               "evidence_count": len(m.evidence_ids)})
    verified = []
    history = list(db.scalars(select(VerifiedSkill).where(VerifiedSkill.user_id == user.id)
                              .order_by(VerifiedSkill.verified_at)))
    for tech, v in latest_verified(db, user.id).items():
        verified.append({
            "technology_id": tech, "technology": catalog.get_technology(db, tech).name, "met": v.met,
            "level": v.level, "score": v.score, "components": v.components, "verified_concepts": v.verified_concepts,
            "remaining_weaknesses": v.remaining_weaknesses, "last_verified": v.verified_at.isoformat(),
        })
    certs = certificates_for(db, user.id)
    return {
        "granted": skill_grants.active_for(db, user.id),
        "claimed": [{"technology_id": t, "level": lvl, "note": "Self-reported: decides what to assess only",
                     "certificate": certs.get(t)}
                    for t, lvl in sorted(claims.items())],
        "assessed": list(assessed.values()),
        "verified": verified,
        "verification_history": [{"technology_id": v.technology_id, "met": v.met, "level": v.level,
                                  "score": v.score, "at": v.verified_at.isoformat()} for v in history],
    }
