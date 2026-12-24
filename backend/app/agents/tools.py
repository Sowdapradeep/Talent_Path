"""C20 MCP tool definitions: thin, validated wrappers around core domain functions."""
from __future__ import annotations

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.mcp_tools import ToolRegistry
from app.ai.llm import LLMProvider
from app.core import (analytics, catalog, gap_analysis, mastery, profiling, rag, recommendation, roadmap,
                      studio, talent_selection, verification, weakness)
from app.core import assessment as assessment_core
from app.core.errors import NotFound
from app.core import viva as viva_core
from app.db.models import (AssessmentSession, Escalation, Intervention, LearningGoal, Project, Submission, User,
                           VivaSession)


class UserArg(BaseModel):
    """MCP tool arguments: a user id."""
    user_id: int


class UserConcept(BaseModel):
    """MCP tool arguments: a user id and a concept id."""
    user_id: int
    concept_id: str


class UserGoal(BaseModel):
    """MCP tool arguments: a user id and a learning goal id."""
    user_id: int
    goal_id: int


class RoadmapStep(BaseModel):
    """MCP tool arguments for inserting a roadmap step: the user, the concept, the reason and the teaching strategy."""
    user_id: int
    concept_id: str
    reason: str
    strategy: str = "targeted_practice"


class Retraining(BaseModel):
    """MCP tool arguments for adding retraining: the user, the technology, the concepts to retrain and the reason."""
    user_id: int
    technology_id: str
    concept_ids: list[str]
    reason: str


class InterventionArgs(BaseModel):
    """MCP tool arguments for an intervention: the user, the concept, the strategy, the weakness reasons, the evidence
    ids and the error type.
    """
    user_id: int
    concept_id: str
    strategy: str
    reasons: list[str]
    evidence_ids: list[int]
    error_type: str | None = None


class EscalationArgs(BaseModel):
    """MCP tool arguments for escalating to a mentor: the student, the concept, the reason and the evidence ids."""
    user_id: int
    concept_id: str
    reason: str
    evidence_ids: list[int]


class VerifyArgs(BaseModel):
    """MCP tool arguments for verifying a competency: the user, the assessment and the viva."""
    user_id: int
    assessment_id: int
    viva_id: int


class AssessmentArg(BaseModel):
    """MCP tool arguments: a user id and an assessment id."""
    user_id: int
    assessment_id: int


class ProjectArg(BaseModel):
    """MCP tool arguments: a manager id and a project id."""
    manager_id: int
    project_id: int


class SearchArgs(BaseModel):
    """MCP tool arguments for searching teaching content: the query and, optionally, the concept."""
    query: str
    concept_id: str | None = None


class TechArg(BaseModel):
    """MCP tool arguments: a user id and a technology id."""
    user_id: int
    technology_id: str


class KindDone(BaseModel):
    """MCP tool arguments for marking roadmap items done: the user, the technology and the kind of item."""
    user_id: int
    technology_id: str
    kind: str


def build_registry(llm: LLMProvider) -> ToolRegistry:
    """Create the MCP tool registry with all 21 tools the agents may use, each backed by a core business rule."""
    reg = ToolRegistry()

    @reg.register("get_skill_profile", "Claimed, assessed and verified skills of a user", UserArg)
    def _profile(db: Session, user_id: int):
        return profiling.skill_profile(db, db.get(User, user_id))

    @reg.register("get_concept_mastery", "Evidence-weighted mastery of one concept", UserConcept)
    def _mastery(db: Session, user_id: int, concept_id: str):
        return mastery.recompute(db, user_id, concept_id).__dict__

    @reg.register("analyze_gaps", "Technology- and concept-level gaps for a learning goal", UserGoal)
    def _gaps(db: Session, user_id: int, goal_id: int):
        return gap_analysis.analyze(db, user_id, db.get(LearningGoal, goal_id))

    @reg.register("recommend", "Explainable role and technology recommendations", UserArg)
    def _recommend(db: Session, user_id: int):
        return recommendation.recommend(db, db.get(User, user_id))

    @reg.register("start_diagnostic", "Create the adaptive diagnostic assessment for a goal", UserGoal)
    def _diag(db: Session, user_id: int, goal_id: int):
        s = assessment_core.start_diagnostic(db, db.get(User, user_id), db.get(LearningGoal, goal_id))
        return {"session_id": s.id}

    @reg.register("generate_roadmap", "Build a personalised, time-aware roadmap", UserGoal)
    def _roadmap(db: Session, user_id: int, goal_id: int):
        r = roadmap.generate(db, db.get(User, user_id), db.get(LearningGoal, goal_id))
        return {"roadmap_id": r.id, "version": r.version}

    @reg.register("insert_roadmap_step", "Insert targeted practice before the next roadmap item", RoadmapStep)
    def _insert(db: Session, user_id: int, concept_id: str, reason: str, strategy: str):
        try:
            r = roadmap.roadmap_for(db, user_id, concept_id=concept_id)
        except NotFound:  # studying a topic outside any roadmap: the tutor's help is enough, nothing to insert
            return {"roadmap_id": None, "item_id": None, "added": False}
        open_step = next((i for i in roadmap.items(db, r) if i.kind == "remediation" and i.concept_id == concept_id
                          and i.status != "done"), None)
        if open_step is not None:  # already has open targeted practice for this topic: do not add another
            return {"roadmap_id": r.id, "item_id": open_step.id, "version": r.version, "added": False}
        item = roadmap.insert_remediation(db, r, concept_id, reason, strategy)
        return {"roadmap_id": r.id, "item_id": item.id, "version": r.version, "added": True}

    @reg.register("add_retraining", "Add targeted retraining and a reassessment to the roadmap", Retraining)
    def _retrain(db: Session, user_id: int, technology_id: str, concept_ids: list[str], reason: str):
        try:
            r = roadmap.roadmap_for(db, user_id, technology_id=technology_id)
        except NotFound:  # assessed without a roadmap for this technology: nothing to add retraining to
            return {"roadmap_id": None, "added": []}
        added = roadmap.add_retraining(db, r, technology_id, concept_ids, reason)
        return {"roadmap_id": r.id, "added": [a.id for a in added]}

    @reg.register("reschedule_roadmap", "Re-plan remaining roadmap items from today", UserArg)
    def _resched(db: Session, user_id: int):
        rs = [r for r in roadmap.active_roadmaps(db, user_id) if roadmap.is_slipped(r, roadmap.items(db, r))]
        rs = rs or roadmap.active_roadmaps(db, user_id)[:1]
        for r in rs:
            roadmap.reschedule(db, r)
        return {"roadmap_id": rs[0].id if rs else None, "roadmap_ids": [r.id for r in rs]}

    @reg.register("check_schedule", "Days the learner is behind the roadmap", UserArg)
    def _check(db: Session, user_id: int):
        rs = roadmap.active_roadmaps(db, user_id)
        slips = [roadmap.slip_days(r, roadmap.items(db, r)) for r in rs]
        return {"slip_days": max(slips, default=0),
                "slipped": any(roadmap.is_slipped(r, roadmap.items(db, r)) for r in rs)}

    @reg.register("mark_roadmap_done", "Mark the next roadmap item of a kind as done", KindDone)
    def _done(db: Session, user_id: int, technology_id: str, kind: str):
        roadmap.complete_kind_for_tech(db, user_id, technology_id, kind)
        return {"ok": True}

    @reg.register("close_verified", "Close the open assessment, viva and retraining items of a verified technology",
                  TechArg)
    def _close_verified(db: Session, user_id: int, technology_id: str):
        return {"closed": roadmap.close_after_verification(db, user_id, technology_id)}

    @reg.register("detect_weakness", "Evidence-based weakness check for one concept", UserConcept)
    def _weak(db: Session, user_id: int, concept_id: str):
        w = weakness.detect(db, user_id, concept_id)
        return w.__dict__ if w else None

    @reg.register("choose_strategy", "Next teaching strategy for a concept, or 'escalate'", UserConcept)
    def _strategy(db: Session, user_id: int, concept_id: str):
        return weakness.strategy_for(db, user_id, concept_id)

    @reg.register("create_intervention", "Re-teach a concept with a new strategy and a targeted exercise",
                  InterventionArgs)
    def _intervene(db: Session, user_id: int, concept_id: str, strategy: str, reasons: list[str],
                   evidence_ids: list[int], error_type: str | None):
        user = db.get(User, user_id)
        ctx = studio.build_context(db, user, concept_id)
        ctx["weakness"] = {"reasons": reasons, "error_type": error_type}
        text = llm.explain(ctx, strategy)
        solved = {s.problem_id for s in db.scalars(select(Submission).where(
            Submission.user_id == user_id, Submission.passed == Submission.total, Submission.total > 0))}
        options = sorted((p for p in catalog.problems() if p["pool"] == "practice" and concept_id in p["concepts"]),
                         key=lambda p: (p["id"] in solved, p["difficulty"], len(p["concepts"])))
        i = Intervention(user_id=user_id, concept_id=concept_id, strategy=strategy, explanation=text,
                         exercise_id=options[0]["id"] if options else None, reasons=reasons, evidence_ids=evidence_ids)
        db.add(i)
        db.flush()
        return {"intervention_id": i.id, "exercise_id": i.exercise_id, "strategy": strategy}

    @reg.register("create_escalation", "Escalate a student's difficulty to their college mentor", EscalationArgs)
    def _escalate(db: Session, user_id: int, concept_id: str, reason: str, evidence_ids: list[int]):
        u = db.get(User, user_id)
        existing = db.scalar(select(Escalation).where(Escalation.student_id == user_id,
                                                      Escalation.concept_id == concept_id,
                                                      Escalation.status == "open"))
        if existing:
            return {"escalation_id": existing.id, "college_id": u.college_id, "new": False}
        e = Escalation(student_id=user_id, college_id=u.college_id, concept_id=concept_id, reason=reason,
                       evidence_ids=evidence_ids)
        db.add(e)
        db.flush()
        return {"escalation_id": e.id, "college_id": u.college_id, "new": True}

    @reg.register("start_viva", "Plan a code-specific viva from the assessment submission", AssessmentArg)
    def _viva(db: Session, user_id: int, assessment_id: int):
        v = viva_core.start(db, db.get(User, user_id), db.get(AssessmentSession, assessment_id), llm=llm)
        return {"viva_id": v.id, "questions": len(v.plan)}

    @reg.register("verify_competency", "Combine assessment, viva and learning evidence into a verification result",
                  VerifyArgs)
    def _verify(db: Session, user_id: int, assessment_id: int, viva_id: int):
        vs = verification.verify(db, user_id, db.get(AssessmentSession, assessment_id), db.get(VivaSession, viva_id))
        return verification.report(db, vs)

    @reg.register("rank_candidates", "Transparent candidate ranking for a project", ProjectArg)
    def _rank(db: Session, manager_id: int, project_id: int):
        return talent_selection.rank_candidates(db, db.get(User, manager_id), db.get(Project, project_id))

    @reg.register("search_content", "Retrieve curated learning content (RAG)", SearchArgs)
    def _search(db: Session, query: str, concept_id: str | None):
        return rag.retrieve(db, query, concept_id)

    @reg.register("personal_analytics", "Learning progress and mastery analytics for a user", UserArg)
    def _analytics(db: Session, user_id: int):
        return analytics.personal(db, db.get(User, user_id))

    return reg
