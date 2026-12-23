"""C08 Gap analysis at technology level and concept level."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core import catalog
from app.core import knowledge_graph as kg
from app.core.mastery import is_shown, mastery_map
from app.core.profiling import goal_requirements
from app.db.models import LearningGoal


def analyze(db: Session, user_id: int, goal: LearningGoal) -> dict:
    """Compare a learner's measured mastery with what the goal needs, in prerequisite order: returns the gaps per
    technology and per concept with the reason for each.
    """
    levels, required = goal_requirements(db, goal)
    g = kg.graph(db)
    m = mastery_map(db, user_id)
    tech_rows = []
    concept_gaps = []
    goal_techs = set(levels)
    for cid in kg.topological_order(g, required):
        node = g.nodes[f"concept:{cid}"]
        row = m.get(cid)
        state = row.state if row else "unknown"
        if not is_shown(row):
            reason = {
                "unknown": "Not yet assessed",
                "not_understood": "Diagnostic or practice evidence shows this concept is not understood",
                "partial": "Partially understood; needs reinforcement",
            }[state]
            concept_gaps.append({"concept_id": cid, "name": node["name"], "technology_id": node["tech"],
                                 "difficulty": node["difficulty"], "state": state,
                                 "score": row.score if row else None, "reason": reason,
                                 "is_prerequisite_outside_goal": node["tech"] not in goal_techs,
                                 "evidence_ids": row.evidence_ids if row else []})
    for tech, level in sorted(levels.items()):
        cs = [c for c in required if g.nodes[f"concept:{c}"]["tech"] == tech]
        mastered = [c for c in cs if m.get(c) and m[c].state == "mastered"]
        tech_rows.append({"technology_id": tech, "name": catalog.get_technology(db, tech).name,
                          "required_level": level, "required_concepts": len(cs), "mastered_concepts": len(mastered),
                          "coverage": round(len(mastered) / len(cs), 3) if cs else 1.0,
                          "status": "covered" if cs and len(mastered) == len(cs) else "gap"})
    prereq_gaps = [c for c in concept_gaps if c["is_prerequisite_outside_goal"]]
    return {
        "goal_id": goal.id,
        "technologies": tech_rows,
        "concept_gaps": concept_gaps,
        "missing_prerequisites": prereq_gaps,
        "summary": {"required_concepts": len(required), "gap_concepts": len(concept_gaps),
                    "covered_technologies": [t["technology_id"] for t in tech_rows if t["status"] == "covered"]},
    }
