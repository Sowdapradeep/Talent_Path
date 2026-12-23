"""C15 Project talent selection: transparent matching of project requirements against
associates' *verified* competencies, availability and location. No optimizer and no
opaque score: candidates are ordered by named criteria and the manager decides."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import access, catalog
from app.core.errors import Invalid, NotFound
from app.core.profiling import claimed_levels, latest_verified
from app.db.models import Project, ProjectRequirement, Roadmap, RoadmapItem, User


def create_project(db: Session, manager: User, *, name: str, role_id: str | None, start_date: date,
                   duration_weeks: int, location: str, headcount: int, requirements: list[dict]) -> Project:
    """Create a manager's project with its technology requirements."""
    access.require(manager, "project.create")
    if not requirements:
        raise Invalid("Add at least one technology requirement")
    p = Project(manager_id=manager.id, name=name, role_id=role_id, start_date=start_date,
                duration_weeks=duration_weeks, location=location, headcount=headcount)
    db.add(p)
    db.flush()
    for r in requirements:
        catalog.get_technology(db, r["technology_id"])
        if not 1 <= int(r["required_level"]) <= 4:
            raise Invalid("Required level must be between 1 and 4")
        db.add(ProjectRequirement(project_id=p.id, technology_id=r["technology_id"],
                                  required_level=int(r["required_level"])))
    db.flush()
    return p


def requirements(db: Session, project: Project) -> list[ProjectRequirement]:
    """Return a project's technology requirements."""
    return list(db.scalars(select(ProjectRequirement).where(ProjectRequirement.project_id == project.id)))


def _available(u: User, start: date) -> tuple[bool, str]:
    if not u.current_project:
        return True, "On bench (no current project)"
    if u.project_end_date and u.project_end_date <= start:
        return True, f"Current project ends {u.project_end_date.isoformat()}, before the start date"
    end = u.project_end_date.isoformat() if u.project_end_date else "unknown"
    return False, f"Allocated to {u.current_project} until {end}"


def _location_fit(u: User, location: str) -> tuple[bool, str]:
    if location.lower() in ("any", "remote"):
        return True, "Project location is flexible"
    if (u.current_location or "").lower() == location.lower():
        return True, f"Currently in {u.current_location}"
    if (u.permanent_location or "").lower() == location.lower():
        return True, f"Permanent location is {u.permanent_location}"
    return False, f"Located in {u.current_location or u.permanent_location or 'unknown'}"


def _in_progress(db: Session, user_id: int, tech_id: str) -> bool:
    from app.core.roadmap import active_roadmaps
    ids = [r.id for r in active_roadmaps(db, user_id)]
    if not ids:
        return False
    return db.scalar(select(RoadmapItem.id).where(RoadmapItem.roadmap_id.in_(ids), RoadmapItem.technology_id == tech_id,
                                                  RoadmapItem.status != "done").limit(1)) is not None


def rank_candidates(db: Session, manager: User, project: Project) -> list[dict]:
    """Rank the manager's associates for a project: requirements met with verified evidence (claims are shown but
    never count), availability and location, with an explanation of each gap.
    """
    access.require(manager, "project.compare")
    reqs = requirements(db, project)
    out = []
    for u in db.scalars(access.associates(db, manager)):
        verified = latest_verified(db, u.id)
        claims = claimed_levels(db, u.id)
        rows, met = [], 0
        for r in reqs:
            v = verified.get(r.technology_id)
            vlevel = v.level if v and v.met else 0
            ok = vlevel >= r.required_level
            met += ok
            rows.append({"technology_id": r.technology_id, "required_level": r.required_level,
                         "verified_level": vlevel, "met": ok,
                         "verified_at": v.verified_at.isoformat() if v else None,
                         "claimed_level_unverified": claims.get(r.technology_id, 0),
                         "learning_in_progress": _in_progress(db, u.id, r.technology_id),
                         "remaining_weaknesses": v.remaining_weaknesses if v else []})
        from app.core.analytics import resource
        assignment = resource(db, u)
        available, avail_reason = _available(u, project.start_date)
        if assignment["available_from"] and assignment["available_from"] > project.start_date.isoformat():
            available, avail_reason = False, "Available from " + assignment["available_from"]
        elif assignment["resource_status"] == "Training" and not assignment["available_from"]:
            available, avail_reason = False, "Training with no confirmed availability date"
        elif assignment["resource_status"] in {"Training","Available"} and not u.current_project:
            available, avail_reason = True, "Available by project start"
        loc_ok, loc_reason = _location_fit(u, project.location)
        gaps = [r for r in rows if not r["met"]]
        explanation = [f"Meets {met} of {len(reqs)} required competencies with verified evidence", avail_reason,
                       loc_reason]
        for gp in gaps:
            note = f"Gap: {gp['technology_id']} verified L{gp['verified_level']} < required L{gp['required_level']}"
            if gp["claimed_level_unverified"]:
                note += f" (claims L{gp['claimed_level_unverified']}, not verified)"
            if gp["learning_in_progress"]:
                note += " — currently learning"
            explanation.append(note)
        out.append({"user_id": u.id, "name": u.name, "employee_id": u.employee_id, "skill_cluster": u.skill_cluster,
                    "requirements_met": met, "requirements_total": len(reqs),
                    "coverage": round(met / len(reqs), 3) if reqs else 0.0,
                    "available": available, "location_fit": loc_ok, "bench_days": assignment["bench_days"],
                    "requirements": rows, "missing": [g["technology_id"] for g in gaps], "explanation": explanation,
                    "is_synthetic": u.is_synthetic})
    out.sort(key=lambda c: (-c["requirements_met"], not c["available"], not c["location_fit"],
                            -sum(r["verified_level"] for r in c["requirements"]), c["name"]))
    return out


def select_candidates(db: Session, manager: User, project: Project, user_ids: list[int]) -> Project:
    """Select associates for a project; only the manager's own associates can be selected."""
    access.require(manager, "project.select")
    if project.manager_id != manager.id:
        raise NotFound("Project not found")
    associates = {u.id for u in db.scalars(access.associates(db, manager).where(User.id.in_(user_ids)))}
    if associates != set(user_ids):
        raise Invalid("Only associates can be selected")
    project.selected_user_ids = list(user_ids)
    db.flush()
    return project
