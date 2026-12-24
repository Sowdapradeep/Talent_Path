"""C12 Concept-level weakness detection from observed evidence only.

Signals per concept (since the last intervention on that concept):
failed code runs, wrong quiz answers, hint use, repeated doubts, error types,
and the concept mastery state. Thresholds live in core/policy.py."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import policy
from app.db.models import ConceptMastery, Evidence, Intervention

ERROR_MEANINGS = {
    "KeyError": "reading a dictionary key that does not exist",
    "IndexError": "indexing past the end of a list",
    "TypeError": "combining values of incompatible types or calling with wrong arguments",
    "NameError": "using a name before it is defined",
    "RecursionError": "recursion without a reachable base case",
    "ValueError": "converting text that is not a valid value",
    "ZeroDivisionError": "dividing by zero",
    "AttributeError": "using an attribute or method the object does not have",
    "SyntaxError": "code that is not valid syntax",
    "IndentationError": "inconsistent indentation",
    "ReferenceError": "using a variable that is not defined",
}


@dataclass
class Weakness:
    """A weak concept found from evidence: the reasons, the evidence ids, the error type and the signals behind it."""
    concept_id: str
    reasons: list[str] = field(default_factory=list)
    evidence_ids: list[int] = field(default_factory=list)
    error_type: str | None = None
    signals: dict = field(default_factory=dict)


def _since_last_intervention(db: Session, user_id: int, concept_id: str) -> list[Evidence]:
    last = db.scalar(select(Intervention).where(Intervention.user_id == user_id,
                                                Intervention.concept_id == concept_id)
                     .order_by(Intervention.id.desc()).limit(1))
    q = select(Evidence).where(Evidence.user_id == user_id, Evidence.concept_id == concept_id,
                               Evidence.mode.in_(("learning", "check")))
    if last is not None:
        # evidence ids are monotonic; timestamps can collide on coarse clocks
        q = q.where(Evidence.id > max(last.evidence_ids or [0]))
    rows = list(db.scalars(q.order_by(Evidence.created_at.desc(), Evidence.id.desc()).limit(policy.WEAKNESS_WINDOW)))
    return list(reversed(rows))


def detect(db: Session, user_id: int, concept_id: str) -> Weakness | None:
    """Look at evidence since the last intervention and return a weakness if the learner fails runs in a row, gives
    wrong answers, relies on hints, or keeps asking while still failing; otherwise None.
    """
    ev = _since_last_intervention(db, user_id, concept_id)
    if not ev:
        return None
    failed_streak = 0
    for e in reversed(ev):
        if e.source in ("code_run", "exercise") and e.score is not None:
            if e.score < 1.0:
                failed_streak += 1
            else:
                break
    # wrong quiz answers in the Studio, plus topic-check answers scored below half
    wrong = sum(1 for e in ev if (e.source == "quiz" and e.score == 0.0)
                or (e.source == "topic_check" and e.score is not None and e.score < 0.5))
    hints = sum(1 for e in ev if e.source == "hint")
    doubts = sum(1 for e in ev if e.source == "tutor")
    errors = Counter(e.detail.get("error_type") for e in ev if e.detail.get("error_type"))
    error_type = errors.most_common(1)[0][0] if errors else None
    w = Weakness(concept_id, error_type=error_type,
                 signals={"failed_run_streak": failed_streak, "wrong_answers": wrong, "hints": hints,
                          "doubts": doubts, "errors": dict(errors)})
    if failed_streak >= policy.FAILED_RUNS_THRESHOLD:
        msg = f"{failed_streak} failed attempts in a row"
        if error_type:
            msg += f", mostly {error_type} ({ERROR_MEANINGS.get(error_type, 'runtime error')})"
        w.reasons.append(msg)
    if wrong >= policy.WRONG_ANSWERS_THRESHOLD:
        w.reasons.append(f"{wrong} incorrect quiz answers")
    if hints >= policy.HINTS_THRESHOLD:
        w.reasons.append(f"Relied on {hints} hints")
    if doubts >= 3 and (failed_streak or wrong):
        w.reasons.append(f"Asked {doubts} questions about this concept while still failing")
    if not w.reasons:
        return None
    m = db.get(ConceptMastery, (user_id, concept_id))
    if m is not None and m.state == "not_understood":  # supporting reason only, never a trigger
        w.reasons.append(f"Concept mastery is low ({m.score:.2f})")
    w.evidence_ids = [e.id for e in ev]
    return w


def strategy_for(db: Session, user_id: int, concept_id: str) -> str:
    """Change teaching approach on each new intervention; 'escalate' when all are used."""
    n = len(list(db.scalars(select(Intervention.id).where(Intervention.user_id == user_id,
                                                          Intervention.concept_id == concept_id))))
    return policy.TEACHING_STRATEGIES[n] if n < len(policy.TEACHING_STRATEGIES) else "escalate"
