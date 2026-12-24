"""Catalog, three entry options, diagnostic, gaps, roadmap, analytics, notifications."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from app.api.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runner, get_runtime, optional_user
from app.core import access, analytics, assessment, catalog_ai, gap_analysis, profiling, projects, recommendation, roadmap, topic_check, xapi
from app.core import knowledge_graph as kg
from app.core.code_runner import CodeRunner
from app.core.errors import Forbidden, NotFound
from app.db.models import (AssessmentSession, CareerRole, Concept, EventLog, Evidence, Roadmap, RoadmapItem, RoleTechnology,
                           Technology, User)

router = APIRouter(prefix="/api", tags=["learning"])


@router.get("/catalog")
def catalog_view(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    """Roles, technologies and topics. AI-created items carry "ai": their review status; ones still waiting for
    review are listed only for the learners who asked for them."""
    hidden_techs, hidden_roles = catalog_ai.hidden_ids(db, user)
    ai = catalog_ai.ai_labels(db)
    reqs: dict[str, dict] = {}
    for rt in db.scalars(select(RoleTechnology)):
        reqs.setdefault(rt.role_id, {})[rt.technology_id] = rt.required_level
    return {
        "roles": [{"id": r.id, "name": r.name, "description": r.description, "technologies": reqs.get(r.id, {}),
                   "ai": ai.get(r.id)}
                  for r in db.scalars(select(CareerRole).order_by(CareerRole.name)) if r.id not in hidden_roles],
        "technologies": [{"id": t.id, "name": t.name, "category": t.category,
                          "practical_verification": bool(t.executable_language) or projects.available(t.id), "ai": ai.get(t.id)}
                         for t in db.scalars(select(Technology).order_by(Technology.category, Technology.name))
                         if t.id not in hidden_techs],
        "concepts": [{"id": c.id, "name": c.name, "technology_id": c.technology_id, "difficulty": c.difficulty,
                      "est_hours": c.est_hours} for c in db.scalars(select(Concept)) if c.technology_id not in hidden_techs],
    }


@router.get("/catalog/graph")
def graph_view(db: Session = Depends(get_db)):
    """Return the knowledge graph (concepts and prerequisite links) as JSON."""
    return kg.to_json(kg.graph(db))


@router.get("/recommendations")
def recommendations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return AI recommendations for the learner, from their interests, with the reasons."""
    access.require(user, "learn.recommendations")
    return recommendation.recommend(db, user)


class GoalIn(BaseModel):
    """Request body for choosing a goal: how the learner enters (role, technology or recommendation), what they chose,
    and whether they already know it.
    """
    entry_option: str = Field(pattern="^(role|technology|recommendation)$")
    role_id: str | None = None
    technology_ids: list[str] = Field(default_factory=list, max_length=10)
    # "I already know it": a diagnostic first, so known topics are skipped. "I'm new to it": no diagnostic, the
    # roadmap starts from the fundamentals.
    knows_it: bool = True


@router.post("/goals", status_code=201)
def create_goal(body: GoalIn, user: User = Depends(current_user), db: Session = Depends(get_db),
                rt: AgentRuntime = Depends(get_runtime)):
    """Choose a learning goal; publishes goal.selected, which starts the diagnostic (or skips it for a beginner) and the
    curriculum.
    """
    access.require(user, "learn.select_role" if body.role_id else "learn.select_technology")
    goal, created = profiling.add_goal(db, user, body.entry_option, body.role_id, body.technology_ids)
    db.commit()
    if not created:  # already in progress: hand back that goal rather than starting it twice
        return JSONResponse(status_code=200, content={**goal_out(db, goal, user), "existing": True})
    rt.publish("goal.selected", {"goal_id": goal.id, "entry_option": goal.entry_option, "knows_it": body.knows_it},
               user_id=user.id)
    return {**goal_out(db, goal, user), "existing": False}


@router.get("/goals")
def list_goals(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Every goal in progress, newest first."""
    return [goal_out(db, g, user) for g in profiling.active_goals(db, user.id)]


@router.post("/goals/{goal_id}/stop")
def stop_goal(goal_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Stop a goal; the remaining roadmaps are rebalanced over the learner's time."""
    goal = profiling.stop_goal(db, user, goal_id)
    roadmap.rebalance(db, user)
    db.commit()
    return {"id": goal.id, "status": goal.status}


def goal_out(db: Session, goal, user: User) -> dict:
    """Serialise a goal for the website: what was chosen, the diagnostic, the levels required and the roadmap."""
    diag = db.scalar(select(AssessmentSession).where(AssessmentSession.goal_id == goal.id,
                                                     AssessmentSession.kind == "diagnostic")
                     .order_by(AssessmentSession.id.desc()))
    levels, concepts = profiling.goal_requirements(db, goal)
    role = db.get(CareerRole, goal.role_id) if goal.role_id else None
    tech_names = [t.name for t in db.scalars(select(Technology).where(Technology.id.in_(goal.technology_ids or [])))]
    return {"id": goal.id, "entry_option": goal.entry_option, "role_id": goal.role_id,
            "label": role.name if role else ", ".join(tech_names) or None,
            "technology_ids": goal.technology_ids, "required_levels": levels, "required_concepts": len(concepts),
            "diagnostic": {"session_id": diag.id, "status": diag.status} if diag else None}


@router.get("/goals/active")
def active_goal(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the learner's current goal."""
    return goal_out(db, profiling.active_goal(db, user.id), user)


def _diag(db: Session, user: User, session_id: int) -> AssessmentSession:
    s = db.get(AssessmentSession, session_id)
    if s is None or s.kind != "diagnostic":
        raise NotFound("Diagnostic not found")
    if s.user_id != user.id:
        raise Forbidden("Not your diagnostic")
    return s


@router.get("/diagnostic/{session_id}")
def diagnostic_state(session_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the diagnostic's state and its current question."""
    s = _diag(db, user, session_id)
    return {"id": s.id, "goal_id": s.goal_id, "status": s.status, "item": assessment.current_item(db, s) if s.status == "open" else None,
            "progress": assessment.progress(s), "result": s.result or None}


class AnswerIn(BaseModel):
    """Request body for a diagnostic answer: the question, the chosen option or code, or 'not learned yet'."""
    item_id: str
    choice: int | None = None  # option items
    code: str | None = Field(default=None, max_length=20_000)  # coding items
    skip: bool = False  # "I haven't learned this yet"


@router.post("/diagnostic/{session_id}/answer")
def diagnostic_answer(session_id: int, body: AnswerIn, user: User = Depends(current_user),
                      db: Session = Depends(get_db), rt: AgentRuntime = Depends(get_runtime),
                      runner: CodeRunner = Depends(get_runner)):
    """Answer one diagnostic question; the next question is harder after a right answer and easier after a wrong one.
    When the diagnostic ends, publish diagnostic.completed.
    """
    s = _diag(db, user, session_id)
    out = assessment.answer_diagnostic(db, user, s, body.item_id, body.choice, body.code, runner, skip=body.skip)
    db.commit()
    if out["done"]:
        touched = [c for bucket in out["result"]["concepts"].values() for c in bucket]
        rt.publish("diagnostic.completed", {"goal_id": s.goal_id, "session_id": s.id, "concepts": touched},
                   user_id=user.id)
    return out


@router.get("/goals/{goal_id}/gaps")
def gaps(goal_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the gap analysis of one of the learner's goals."""
    goal = next((g for g in profiling.active_goals(db, user.id) if g.id == goal_id), None)
    if goal is None:
        raise NotFound("Goal not found or not active")
    return gap_analysis.analyze(db, user.id, goal)


@router.get("/roadmap")
def get_roadmap(goal_id: int | None = None, user: User = Depends(current_user), db: Session = Depends(get_db),
                rt: AgentRuntime = Depends(get_runtime)):
    """One goal's roadmap (the newest goal's when none is named)."""
    r = roadmap.active_roadmap(db, user.id, goal_id)
    db.commit()
    rt.publish("roadmap.tick", {"roadmap_id": r.id}, user_id=user.id, source="scheduler")
    db.expire_all()
    return roadmap.to_dict(db, roadmap.active_roadmap(db, user.id, goal_id))


@router.get("/roadmaps")
def get_roadmaps(user: User = Depends(current_user), db: Session = Depends(get_db),
                 rt: AgentRuntime = Depends(get_runtime)):
    """Every roadmap in progress, one per goal, with the overall progress across them."""
    rs = roadmap.active_roadmaps(db, user.id)
    if rs:
        rt.publish("roadmap.tick", {"roadmap_ids": [r.id for r in rs]}, user_id=user.id, source="scheduler")
        db.expire_all()
        rs = roadmap.active_roadmaps(db, user.id)
    out = [roadmap.to_dict(db, r) for r in rs]
    done = sum(r["progress"]["done"] for r in out)
    total = sum(r["progress"]["total"] for r in out)
    return {"roadmaps": out, "daily_hours": user.daily_learning_hours or 2.0,
            "overall": {"done": done, "total": total, "ratio": round(done / total, 3) if total else 0.0}}


@router.post("/roadmap/regenerate")
def regenerate(goal_id: int | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Build the roadmap again for the current goal (or the given goal)."""
    goal = profiling.active_goal(db, user.id)
    if goal_id is not None:
        goal = next((g for g in profiling.active_goals(db, user.id) if g.id == goal_id), None)
        if goal is None:
            raise NotFound("Goal not found or not in progress")
    r = roadmap.generate(db, user, goal)
    return roadmap.to_dict(db, r)


@router.post("/roadmap/items/{item_id}/complete")
def complete(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Only items with no check of their own; a topic is cleared by passing its topic check (/api/checks)."""
    item = db.get(RoadmapItem, item_id)
    if item is not None and item.kind in topic_check.CHECKABLE:
        raise Forbidden("Clear this topic by passing its topic check", code="check_required")
    item = roadmap.complete_item(db, user, item_id)
    return roadmap.to_dict(db, db.get(Roadmap, item.roadmap_id))


@router.get("/analytics/me")
def my_analytics(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the learner's own progress and mastery figures."""
    return analytics.personal(db, user)


@router.get("/notifications")
def notifications(after: int = 0, latest: bool = False, user: User = Depends(current_user),
                  rt: AgentRuntime = Depends(get_runtime)):
    """Polling fallback for the WebSocket: pass the last seen `seq` as `after`. With `latest`, the newest 30 (the
    bell loads these when a page opens, with their read state, so its count survives a reload)."""
    return rt.notifications(user.id, after=after, latest=latest, limit=30 if latest else 50)


@router.post("/notifications/read")
def notifications_read(user: User = Depends(current_user), rt: AgentRuntime = Depends(get_runtime)):
    """The bell was opened: everything up to now is read."""
    return {"last_read_seq": rt.mark_notifications_read(user.id)}


@router.get("/agent-activity")
def agent_activity(user_id: int | None = None, limit: int = 100, user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    """Administrators only: what the agents did, for everyone (or one person), newest first. Routine scheduler
    checks are left out."""
    access.require(user, "admin.manage")
    q = select(EventLog).where(EventLog.handled_by.is_(None), EventLog.topic != "roadmap.tick")
    if user_id is not None:
        q = q.where(EventLog.user_id == user_id)
    rows = list(db.scalars(q.order_by(EventLog.id.desc()).limit(max(1, min(limit, 300)))))
    people = {u.id: u for u in db.scalars(select(User).where(User.id.in_({r.user_id for r in rows if r.user_id})))} \
        if rows else {}
    return [{"topic": r.topic, "source": r.source, "payload": r.payload, "at": r.created_at.isoformat(),
             "user": ({"id": r.user_id, "name": people[r.user_id].name, "role": people[r.user_id].role}
                      if r.user_id in people else None)} for r in rows]


@router.get("/me/statements")
def my_statements(limit: int = 50, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """C23: the signed-in user's own learning record as xAPI statements (newest first)."""
    rows = db.scalars(select(Evidence).where(Evidence.user_id == user.id)
                      .order_by(Evidence.id.desc()).limit(max(1, min(limit, 200))))
    return [xapi.to_statement(ev, user) for ev in rows]
