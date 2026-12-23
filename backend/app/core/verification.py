"""C14 Final competency verification.

score = weighted mean of available components (weights in core/policy.py):
initial assessment, concept mastery, independent assessment, viva, learning progress.
Gates: the independent assessment and the viva must each reach their minimum —
a strong coding score cannot compensate for not understanding one's own code.
Claims, certificates and experience never contribute."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog, policy
from app.core.assessment import integrity_summary
from app.core import knowledge_graph as kg
from app.core.errors import Conflict
from app.core.mastery import mastery_map
from app.core.viva import summary as viva_summary
from app.core.viva import weak_focuses
from app.db.models import AssessmentSession, Evidence, Roadmap, RoadmapItem, VerifiedSkill, VivaSession


def _initial_assessment(db: Session, user_id: int, tech_id: str, concepts: list[str]) -> float | None:
    scores = list(db.scalars(select(Evidence.score).where(Evidence.user_id == user_id, Evidence.source == "diagnostic",
                                                          Evidence.concept_id.in_(concepts))))
    return round(sum(scores) / len(scores), 3) if scores else None


def _progress(db: Session, user_id: int, tech_id: str) -> float | None:
    from app.core.roadmap import active_roadmaps
    ids = [r.id for r in active_roadmaps(db, user_id)]
    if not ids:
        return None
    rows = list(db.scalars(select(RoadmapItem).where(RoadmapItem.roadmap_id.in_(ids),
                                                     RoadmapItem.technology_id == tech_id,
                                                     RoadmapItem.kind.in_(("learn", "remediation")))))
    if not rows:
        return None
    return round(sum(x.status == "done" for x in rows) / len(rows), 3)


def verify(db: Session, user_id: int, assessment: AssessmentSession, viva: VivaSession) -> VerifiedSkill:
    """Combine a completed assessment and viva with concept mastery into a verified skill: met or not, level, score and
    remaining weaknesses.
    """
    if assessment.status != "completed" or viva.status != "completed":
        raise Conflict("Assessment and viva must both be completed")
    tech_id = assessment.technology_id
    g = kg.graph(db)
    concepts = kg.concepts_for_technology(g, tech_id)
    m = mastery_map(db, user_id)
    with_evidence = [m[c].score for c in concepts if c in m and m[c].state != "unknown"]
    components = {
        "initial_assessment": _initial_assessment(db, user_id, tech_id, concepts),
        "concept_mastery": round(sum(with_evidence) / len(with_evidence), 3) if with_evidence else None,
        "independent_assessment": assessment.result["score"],
        "viva": viva.score,
        "learning_progress": _progress(db, user_id, tech_id),
    }
    used = {k: v for k, v in components.items() if v is not None}
    total_w = sum(policy.VERIFICATION_WEIGHTS[k] for k in used)
    score = round(sum(policy.VERIFICATION_WEIGHTS[k] * v for k, v in used.items()) / total_w, 3)
    gates = {"independent_assessment": components["independent_assessment"] >= policy.GATE_INDEPENDENT_MIN,
             "viva": viva_summary(viva)["passed"]}  # 50% or more, and no viva round below 40%
    level = 0
    if all(gates.values()):
        for threshold, lvl in policy.LEVEL_THRESHOLDS:
            if score >= threshold:
                level = lvl
                break
    met = level >= 2
    if not met:
        mastered_any = any(c in m and m[c].state in ("mastered", "partial") for c in concepts)
        level = 1 if mastered_any else 0
    weak = [c for c in concepts if c in m and m[c].state in ("partial", "not_understood")]
    for f in weak_focuses(viva):
        if f["concept_id"] and f["concept_id"] not in weak:
            weak.append(f["concept_id"])
    vs = VerifiedSkill(
        user_id=user_id, technology_id=tech_id, met=met, level=level, score=score,
        components={"values": components, "weights": policy.VERIFICATION_WEIGHTS, "gates": gates,
                    "viva_weak_focuses": weak_focuses(viva), "viva_rounds": viva_summary(viva)["rounds"], "assessment_id": assessment.id, "viva_id": viva.id,
                    "integrity": integrity_summary(assessment)},
        verified_concepts=[c for c in concepts if c in m and m[c].state == "mastered"] if met else [],
        remaining_weaknesses=weak, assessment_id=assessment.id)
    db.add(vs)
    db.flush()
    return vs


def report(db: Session, vs: VerifiedSkill) -> dict:
    """Return a verified skill for the API: technology, level name, score, components and integrity."""
    tech = catalog.get_technology(db, vs.technology_id)
    return {"technology_id": vs.technology_id, "technology": tech.name, "met": vs.met, "level": vs.level,
            "level_name": policy.LEVEL_NAMES[vs.level], "score": vs.score, "components": vs.components,
            "verified_concepts": vs.verified_concepts, "remaining_weaknesses": vs.remaining_weaknesses,
            "verified_at": vs.verified_at.isoformat(), "integrity": (vs.components or {}).get("integrity")}
