"""A6 Coach Agent: watches learning evidence, detects concept weaknesses, chooses a new
teaching strategy each time, requests roadmap changes and escalates students to their
college mentor when every strategy has been tried."""
from sqlalchemy import select

from app.agents.a2a import AgentSkill
from app.agents.base import Agent, AgentContext
from app.db.models import User


class CoachAgent(Agent):
    """A6 Coach Agent: watches learner activity, detects weak concepts, chooses a re-teaching strategy, escalates to the
    mentor, and notices a roadmap falling behind.
    """
    name = "coach"
    title = "Coach Agent"
    description = ("Monitors progress, detects concept-level weaknesses, delays and hint dependence, initiates "
                   "interventions and escalates student difficulties to college mentors.")
    subscribes = ["code.executed", "quiz.answered", "hint.requested", "tutor.asked", "roadmap.tick", "check.finished"]
    emits = ["weakness.detected", "intervention.requested", "mentor.escalated", "schedule.slipped"]
    tools = {"detect_weakness", "choose_strategy", "create_escalation", "check_schedule"}
    skills = [AgentSkill(id="coach", name="Learning coach",
                         description="Weakness detection, interventions, escalation", tags=["coach"])]

    def handle(self, ctx: AgentContext) -> None:
        """On roadmap.tick, emit schedule.slipped when the learner is behind plan. On activity (code runs, quiz answers,
        hints, tutor questions, finished checks), check each concept for weakness; for a weak one emit
        weakness.detected and intervention.requested with a strategy, and when the strategies are used up escalate a
        student to their mentor (mentor.escalated) while continuing with a step-by-step trace.
        """
        ev = ctx.event
        if ev.topic == "roadmap.tick":
            s = ctx.tool("check_schedule", user_id=ev.user_id)
            if s["slipped"]:
                ctx.emit("schedule.slipped", {"slip_days": s["slip_days"]})
            return
        for concept_id in ev.payload.get("concepts", []):
            w = ctx.tool("detect_weakness", user_id=ev.user_id, concept_id=concept_id)
            if not w:
                continue
            strategy = ctx.tool("choose_strategy", user_id=ev.user_id, concept_id=concept_id)
            user = ctx.db.scalar(select(User).where(User.id == ev.user_id))
            if strategy == "escalate":
                if user.role == "student" and user.college_id:
                    reason = (f"Still struggling with {concept_id} after simpler explanation, worked example and "
                              f"step-by-step trace: " + "; ".join(w["reasons"]))
                    esc = ctx.tool("create_escalation", user_id=ev.user_id, concept_id=concept_id, reason=reason,
                                   evidence_ids=w["evidence_ids"])
                    if esc["new"]:
                        ctx.emit("mentor.escalated", {**esc, "concept_id": concept_id, "reason": reason})
                strategy = "step_by_step_trace"  # keep supporting the learner while the mentor is informed
            payload = {"concept_id": concept_id, "strategy": strategy, "reasons": w["reasons"],
                       "evidence_ids": w["evidence_ids"], "error_type": w["error_type"]}
            ctx.emit("weakness.detected", payload)
            ctx.emit("intervention.requested", payload)
