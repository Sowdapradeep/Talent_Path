"""C16 Analytics: personal, college (scoped), college comparison and workforce."""
from __future__ import annotations

from collections import Counter, defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import access, activity
from app.core.profiling import latest_verified
from app.db.models import (College, Concept, ConceptMastery, Escalation, Evidence, Project, ProjectRequirement,
                           Roadmap, RoadmapItem, Technology, User)


def _roadmap_progress(db: Session, user_id: int) -> float | None:
    from app.core.roadmap import active_roadmaps
    ids = [r.id for r in active_roadmaps(db, user_id)]
    if not ids:
        return None
    rows = list(db.scalars(select(RoadmapItem.status).where(RoadmapItem.roadmap_id.in_(ids))))
    return round(sum(s == "done" for s in rows) / len(rows), 3) if rows else 1.0


def personal(db: Session, user: User) -> dict:
    """Build a learner's own analytics: concept states, average mastery per technology, daily activity and verification
    history.
    """
    masteries = list(db.scalars(select(ConceptMastery).where(ConceptMastery.user_id == user.id)))
    concepts = {c.id: c for c in db.scalars(select(Concept))}
    states = Counter(m.state for m in masteries)
    by_tech: dict[str, list[float]] = defaultdict(list)
    for m in masteries:
        by_tech[concepts[m.concept_id].technology_id].append(m.score)
    activity = Counter()
    for created, source in db.execute(select(Evidence.created_at, Evidence.source).where(Evidence.user_id == user.id)):
        activity[created.date().isoformat()] += 1
    return {
        "concept_states": dict(states),
        "mastery_by_technology": [{"technology_id": t, "avg_mastery": round(sum(v) / len(v), 3), "concepts": len(v)}
                                  for t, v in sorted(by_tech.items())],
        "roadmap_progress": _roadmap_progress(db, user.id),
        "verified": [{"technology_id": t, "level": v.level, "met": v.met} for t, v in latest_verified(db, user.id).items()],
        "activity_by_day": [{"date": d, "events": n} for d, n in sorted(activity.items())],
        "weak_concepts": [{"concept_id": m.concept_id, "name": concepts[m.concept_id].name, "score": m.score}
                          for m in masteries if m.state == "not_understood"],
    }


def student_summary(db: Session, s: User) -> dict:
    """Summarise one learner for mentor and manager lists: mastery, verified skills, roadmap progress, open escalations
    and whether they need guidance.
    """
    masteries = list(db.scalars(select(ConceptMastery).where(ConceptMastery.user_id == s.id)))
    verified = latest_verified(db, s.id)
    open_esc = db.scalar(select(func.count(Escalation.id)).where(Escalation.student_id == s.id,
                                                                  Escalation.status == "open"))
    weak = sum(m.state == "not_understood" for m in masteries)
    return {"user_id": s.id, "name": s.name, "department": s.department, "year": s.year_of_study,
            "college_id": s.college_id, "career_goal": s.career_goal,
            "avg_mastery": round(sum(m.score for m in masteries) / len(masteries), 3) if masteries else None,
            "mastered_concepts": sum(m.state == "mastered" for m in masteries), "weak_concepts": weak,
            "verified": [{"technology_id": t, "level": v.level} for t, v in verified.items() if v.met],
            "roadmap_progress": _roadmap_progress(db, s.id), "open_escalations": open_esc or 0,
            "needs_guidance": bool(open_esc) or weak >= 3, "is_synthetic": s.is_synthetic,
            "last_login": _iso(activity.times(db, s.id)[0])}


def _iso(t) -> str | None:
    return t.isoformat() + "Z" if t else None


def college(db: Session, viewer: User, college_id: int) -> dict:
    """Build a college's analytics (students, departments, verified levels per technology, weak concepts, readiness),
    within the viewer's granted scope.
    """
    access.require_college(db, viewer, college_id)
    c = db.get(College, college_id)
    students = list(db.scalars(select(User).where(User.role == "student", User.college_id == college_id)))
    summaries = [student_summary(db, s) for s in students]
    by_dept: dict[str, list[dict]] = defaultdict(list)
    for s in summaries:
        by_dept[s["department"] or "Unassigned"].append(s)
    tech_levels: dict[str, list[int]] = defaultdict(list)
    for s in summaries:
        for v in s["verified"]:
            tech_levels[v["technology_id"]].append(v["level"])
    concept_rows = db.execute(
        select(Concept.technology_id, func.avg(ConceptMastery.score))
        .join(Concept, Concept.id == ConceptMastery.concept_id)
        .where(ConceptMastery.user_id.in_([s.id for s in students] or [-1]))
        .group_by(Concept.technology_id)).all()
    mastered_or_verified = [s for s in summaries if s["verified"]]
    return {
        "college": {"id": c.id, "name": c.name, "city": c.city, "is_synthetic": c.is_synthetic},
        "students": len(summaries),
        "avg_mastery": _avg([s["avg_mastery"] for s in summaries]),
        "campus_to_corporate_ready": len(mastered_or_verified),
        "departments": [{"department": d, "students": len(v), "avg_mastery": _avg([s["avg_mastery"] for s in v]),
                         "verified_students": sum(bool(s["verified"]) for s in v)} for d, v in sorted(by_dept.items())],
        "technology_mastery": [{"technology_id": t, "avg_mastery": round(float(a), 3)} for t, a in concept_rows],
        "verified_by_technology": [{"technology_id": t, "students": len(v), "avg_level": round(sum(v) / len(v), 2)}
                                   for t, v in sorted(tech_levels.items())],
        "needs_guidance": [s for s in summaries if s["needs_guidance"]],
        "top_students": sorted([s for s in summaries if s["avg_mastery"] is not None],
                               key=lambda s: (-len(s["verified"]), -(s["avg_mastery"] or 0)))[:5],
    }


def compare_colleges(db: Session, manager: User) -> list[dict]:
    """Compare every college granted to the manager side by side (students, average mastery, ready, needing guidance).
    """
    access.require(manager, "college.compare")
    rows = []
    for cid in sorted(access.granted_college_ids(db, manager)):
        data = college(db, manager, cid)
        rows.append({"college_id": cid, "name": data["college"]["name"], "students": data["students"],
                     "avg_mastery": data["avg_mastery"], "ready": data["campus_to_corporate_ready"],
                     "needs_guidance": len(data["needs_guidance"])})
    return rows


def resource(db, user):
    """Return an associate's allocation status, bench days and available-from date, from their profile or account."""
    from datetime import date
    from app.db.models import Passport
    profile = db.get(Passport, user.id)
    row = profile.sections.get("Allocation", [{}])[0] if profile else {}
    status = row.get("Status", "Allocated" if user.current_project else "Bench")
    days = (date.today()-date.fromisoformat(row["Bench since"])).days if row.get("Bench since") else user.bench_days
    return {"resource_status":status, "bench_days":days, "available_from":row.get("Available from")}


def workforce(db: Session, manager: User) -> dict:
    """Build the manager's workforce view: verified supply per technology and level against the demand of the manager's
    own projects.
    """
    access.require(manager, "workforce.analytics")
    associates = list(db.scalars(access.associates(db, manager)))
    techs = {t.id: t.name for t in db.scalars(select(Technology))}
    supply: dict[str, Counter] = defaultdict(Counter)
    for a in associates:
        for t, v in latest_verified(db, a.id).items():
            if v.met:
                supply[t][v.level] += 1
    # demand comes from this manager's own projects, the same ones listed in Projects & candidates
    demand: Counter = Counter()
    for r in db.scalars(select(ProjectRequirement).join(Project, Project.id == ProjectRequirement.project_id)
                        .where(Project.manager_id == manager.id)):
        demand[r.technology_id] += 1
    gaps = [{"technology_id": t, "name": techs[t], "projects_requiring": n,
             "verified_associates": sum(supply[t].values())} for t, n in demand.most_common()]
    return {
        "associates": len(associates),
        "on_bench": sum(1 for a in associates if resource(db,a)["resource_status"] == "Bench"),
        "skill_distribution": [{"technology_id": t, "name": techs[t], "by_level": dict(c), "total": sum(c.values())}
                               for t, c in sorted(supply.items())],
        "demand_vs_supply": gaps,
        "skill_gaps": [g for g in gaps if g["verified_associates"] < g["projects_requiring"]],
        "clusters": dict(Counter(a.skill_cluster or "Unassigned" for a in associates)),
    }


def associate_summaries(db: Session, manager: User) -> list[dict]:
    """Summarise every associate the manager monitors, with employee details and allocation status."""
    access.require(manager, "associates.monitor")
    out = []
    for a in db.scalars(access.associates(db, manager).order_by(User.name)):
        s = student_summary(db, a)
        s.update({"employee_id": a.employee_id, "skill_cluster": a.skill_cluster, **resource(db, a),
                  "current_project": a.current_project, "current_location": a.current_location})
        out.append(s)
    return out


def _avg(values: list) -> float | None:
    vs = [v for v in values if v is not None]
    return round(sum(vs) / len(vs), 3) if vs else None
