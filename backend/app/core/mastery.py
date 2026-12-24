"""C06 Concept mastery: transparent, evidence-weighted mastery per user and concept.

mastery = sum(w_i * s_i) / sum(w_i), where w_i = source weight * decay^(newer observations)
State: unknown (no evidence) | not_understood | partial | mastered.
Mastered needs MASTERED_MIN_EVIDENCE direct observations worth MASTERED_MIN_WEIGHT; until then a strong score stays partial.
Not Bayesian by design (Section 22 of the brief): every value lists the evidence ids behind it."""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import policy
from app.db.models import ConceptMastery, Evidence, utcnow


@dataclass
class MasteryValue:
    """A learner's mastery of one concept: the score, the weight of evidence, the state (unknown, not understood,
    partial or mastered) and the evidence ids.
    """
    concept_id: str
    score: float = 0.0
    weight: float = 0.0
    state: str = "unknown"
    evidence_ids: list[int] = field(default_factory=list)


def compute(evidence: list[Evidence], concept_id: str) -> MasteryValue:
    """Compute concept mastery from evidence: a recency-weighted average score; 'mastered' needs enough direct
    observations and weight (see policy.py).
    """
    scored = [e for e in evidence if e.score is not None and e.source in policy.EVIDENCE_WEIGHTS]
    if not scored:
        return MasteryValue(concept_id)
    scored.sort(key=lambda e: (e.created_at, e.id))
    n = len(scored)
    num = den = 0.0
    for i, e in enumerate(scored):
        w = policy.EVIDENCE_WEIGHTS[e.source] * (policy.RECENCY_DECAY ** (n - 1 - i))
        num += w * e.score
        den += w
    score = num / den if den else 0.0
    raw_weight = sum(policy.EVIDENCE_WEIGHTS[e.source] for e in scored)
    # Mastery needs breadth: several direct observations, not one lucky answer or an inference.
    direct = [e for e in scored if e.source not in policy.INDIRECT_SOURCES]
    direct_weight = sum(policy.EVIDENCE_WEIGHTS[e.source] for e in direct)
    enough = len(direct) >= policy.MASTERED_MIN_EVIDENCE and direct_weight >= policy.MASTERED_MIN_WEIGHT
    if score >= policy.MASTERED_SCORE and enough:
        state = "mastered"
    elif score < policy.NOT_UNDERSTOOD_SCORE:
        state = "not_understood"
    else:
        state = "partial"
    return MasteryValue(concept_id, round(score, 3), round(raw_weight, 2), state, [e.id for e in scored])


def recompute(db: Session, user_id: int, concept_id: str) -> MasteryValue:
    """Recompute and save a learner's mastery of one concept from all its evidence."""
    evidence = list(db.scalars(select(Evidence).where(Evidence.user_id == user_id,
                                                      Evidence.concept_id == concept_id)))
    value = compute(evidence, concept_id)
    row = db.get(ConceptMastery, (user_id, concept_id))
    if row is None:
        row = ConceptMastery(user_id=user_id, concept_id=concept_id)
        db.add(row)
    row.score, row.weight, row.state = value.score, value.weight, value.state
    row.evidence_ids, row.updated_at = value.evidence_ids, utcnow()
    db.flush()
    return value


def mastery_map(db: Session, user_id: int) -> dict[str, ConceptMastery]:
    """Return the learner's saved mastery rows keyed by concept id."""
    return {m.concept_id: m for m in db.scalars(select(ConceptMastery).where(ConceptMastery.user_id == user_id))}


def is_mastered(m: ConceptMastery | None) -> bool:
    """Return True if the mastery row exists and its state is mastered."""
    return m is not None and m.state == "mastered"


def is_shown(m: ConceptMastery | None) -> bool:
    """Strong direct evidence (e.g. right in the diagnostic): enough to skip teaching it on the roadmap,
    not enough to call it mastered."""
    if m is None:
        return False
    if m.state == "mastered":
        return True
    return m.state == "partial" and m.score >= policy.MASTERED_SCORE and m.weight > 0
