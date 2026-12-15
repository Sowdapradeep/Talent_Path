"""C05 Recommendation (learning entry option 3). Explainable: every score is a sum of
named components, and every recommendation carries plain-language reasons.

Related knowledge makes a technology *easier to learn*; it is never treated as
verified competency."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import knowledge_graph as kg
from app.core.mastery import mastery_map
from app.core.profiling import claimed_levels
from app.db.models import CareerRole, Concept, RoleTechnology, Technology, User


def _known_technologies(db: Session, user: User) -> dict[str, dict]:
    claims = claimed_levels(db, user.id)
    m = mastery_map(db, user.id)
    concepts = {c.id: c.technology_id for c in db.scalars(select(Concept))}
    mastered_by_tech: dict[str, int] = {}
    for cid, row in m.items():
        if row.state == "mastered":
            mastered_by_tech[concepts[cid]] = mastered_by_tech.get(concepts[cid], 0) + 1
    known = {}
    for t in set(claims) | set(mastered_by_tech):
        known[t] = {"claimed_level": claims.get(t, 0), "mastered_concepts": mastered_by_tech.get(t, 0)}
    return {t: v for t, v in known.items() if v["claimed_level"] >= 1 or v["mastered_concepts"] >= 1}


def _matches(text: str, needles: list[str]) -> bool:
    t = text.lower()
    return any(n.lower() in t or t in n.lower() for n in needles if n)


def recommend(db: Session, user: User, limit: int = 5) -> dict:
    g = kg.graph(db)
    known = _known_technologies(db, user)
    m = mastery_map(db, user.id)
    techs = {t.id: t for t in db.scalars(select(Technology))}
    interests = list(user.interests or [])
    goal_text = user.career_goal or ""
    role_techs: dict[str, set[str]] = {}
    for rt in db.scalars(select(RoleTechnology)):
        role_techs.setdefault(rt.role_id, set()).add(rt.technology_id)
    goal_roles = [r for r in db.scalars(select(CareerRole)) if goal_text and _matches(r.name, [goal_text])]

    candidates: dict[str, dict] = {}
    for t in known:
        for target, reason in kg.related_technologies(g, t):
            if target in known:
                continue
            c = candidates.setdefault(target, {"components": {}, "reasons": [], "builds_on": []})
            c["builds_on"].append(t)
            c["reasons"].append(f"You know {techs[t].name}: {reason}")
            c["components"]["transfer"] = 0.5
    for t in techs:
        if t in known:
            continue
        if interests and (_matches(techs[t].name, interests) or _matches(techs[t].category, interests)):
            c = candidates.setdefault(t, {"components": {}, "reasons": [], "builds_on": []})
            c["components"]["interest"] = 0.3
            c["reasons"].append("Matches your stated interests")
        for r in goal_roles:
            if t in role_techs.get(r.id, set()):
                c = candidates.setdefault(t, {"components": {}, "reasons": [], "builds_on": []})
                c["components"]["career_goal"] = 0.3
                c["reasons"].append(f"Required for your career goal: {r.name}")

    daily = max(0.5, user.daily_learning_hours or 2.0)
    from app.core import catalog_ai  # AI-created items still in review are only for the learners who asked
    hidden_techs, hidden_roles = catalog_ai.hidden_ids(db, user)
    tech_recs = []
    for t, c in candidates.items():
        if t in hidden_techs:
            continue
        concept_ids = kg.concepts_for_technology(g, t)
        prereqs = set().union(*(kg.all_prereqs(g, cid) for cid in concept_ids)) - set(concept_ids) if concept_ids else set()
        ready = [p for p in prereqs if m.get(p) and m[p].state == "mastered"]
        if prereqs:
            c["components"]["prerequisites_ready"] = round(0.2 * len(ready) / len(prereqs), 3)
            c["reasons"].append(f"{len(ready)} of {len(prereqs)} prerequisite concepts already mastered")
        hours = sum(g.nodes[f"concept:{cid}"]["hours"] for cid in concept_ids
                    if not (m.get(cid) and m[cid].state == "mastered"))
        tech_recs.append({
            "technology_id": t, "name": techs[t].name, "category": techs[t].category,
            "score": round(sum(c["components"].values()), 3), "components": c["components"],
            "reasons": c["reasons"], "builds_on": c["builds_on"],
            "estimated_hours": hours, "estimated_days_at_your_pace": round(hours / daily, 1),
        })
    tech_recs.sort(key=lambda r: (-r["score"], r["estimated_hours"], r["technology_id"]))

    role_recs = []
    for r in db.scalars(select(CareerRole)):
        if r.id in hidden_roles:
            continue
        req = role_techs.get(r.id, set())
        have = sorted(req & set(known))
        need = sorted(req - set(known))
        coverage = len(have) / len(req) if req else 0.0
        components = {"existing_knowledge": round(0.6 * coverage, 3)}
        reasons = []
        if have:
            reasons.append("You already work with " + ", ".join(techs[t].name for t in have))
        if need:
            reasons.append("You would learn " + ", ".join(techs[t].name for t in need))
        if r in goal_roles:
            components["career_goal"] = 0.4
            reasons.insert(0, "Matches your career goal")
        if interests and any(_matches(techs[t].name, interests) for t in req):
            components["interest"] = 0.2
            reasons.append("Uses technologies you are interested in")
        role_recs.append({"role_id": r.id, "name": r.name, "score": round(sum(components.values()), 3),
                          "components": components, "reasons": reasons, "technologies_known": have,
                          "technologies_to_learn": need})
    role_recs.sort(key=lambda r: (-r["score"], r["role_id"]))
    return {
        "basis": {"known_technologies": known, "interests": interests, "career_goal": goal_text,
                  "daily_learning_hours": daily,
                  "note": "Related knowledge makes learning easier; it is not verified competency."},
        "technologies": tech_recs[:limit],
        "roles": role_recs[:3],
    }
