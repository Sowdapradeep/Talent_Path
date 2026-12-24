"""A3 Learning Path Agent: builds and adapts the roadmap."""
from app.agents.a2a import AgentSkill
from app.agents.base import Agent, AgentContext


class LearningPathAgent(Agent):
    """A3 Learning Path Agent: builds the roadmap and changes it when weaknesses, delays, new curriculum or a failed
    verification call for it.
    """
    name = "learning-path"
    title = "Learning Path Agent"
    description = ("Generates personalised, time-aware roadmaps from gaps and prerequisites, and modifies them on "
                   "weaknesses, schedule slips and failed verification.")
    subscribes = ["gap.analyzed", "weakness.detected", "schedule.slipped", "competency.not_met", "curriculum.ready"]
    emits = ["roadmap.created", "roadmap.modified"]
    tools = {"generate_roadmap", "insert_roadmap_step", "reschedule_roadmap", "add_retraining"}
    skills = [AgentSkill(id="roadmap", name="Roadmap planning", description="Prerequisite-ordered, scheduled roadmap",
                         tags=["roadmap"])]

    def handle(self, ctx: AgentContext) -> None:
        """React to gap.analyzed (build the roadmap, emit roadmap.created), weakness.detected (insert targeted
        practice), schedule.slipped (reschedule), curriculum.ready (re-plan with the new topics) and
        competency.not_met (add retraining); each change emits roadmap.modified with the reason.
        """
        ev = ctx.event
        if ev.topic == "gap.analyzed":
            r = ctx.tool("generate_roadmap", user_id=ev.user_id, goal_id=ev.payload["goal_id"])
            ctx.emit("roadmap.created", r)
        elif ev.topic == "weakness.detected":
            r = ctx.tool("insert_roadmap_step", user_id=ev.user_id, concept_id=ev.payload["concept_id"],
                         reason="; ".join(ev.payload["reasons"]), strategy=ev.payload.get("strategy", "targeted_practice"))
            if r.get("added"):
                ctx.emit("roadmap.modified", {**r, "why": "weakness", "concept_id": ev.payload["concept_id"]})
        elif ev.topic == "schedule.slipped":
            r = ctx.tool("reschedule_roadmap", user_id=ev.user_id)
            ctx.emit("roadmap.modified", {**r, "why": "schedule_slipped", "slip_days": ev.payload["slip_days"]})
        elif ev.topic == "curriculum.ready":
            # the Curriculum Agent finished a technology's four stages: re-plan a roadmap that already exists (done
            # topics stay done); a goal still in its diagnostic gets the full curriculum when its roadmap is made
            from app.core import roadmap as roadmaps
            if any(r.goal_id == ev.payload["goal_id"] for r in roadmaps.active_roadmaps(ctx.db, ev.user_id)):
                r = ctx.tool("generate_roadmap", user_id=ev.user_id, goal_id=ev.payload["goal_id"])
                ctx.emit("roadmap.modified", {**r, "why": "curriculum",
                                              "technology_ids": ev.payload["technology_ids"]})
        elif ev.topic == "competency.not_met":
            r = ctx.tool("add_retraining", user_id=ev.user_id, technology_id=ev.payload["technology_id"],
                         concept_ids=ev.payload.get("remaining_weaknesses", []),
                         reason="Competency not yet verified: targeted retraining before reassessment")
            ctx.emit("roadmap.modified", {**r, "why": "retraining", "technology_id": ev.payload["technology_id"]})
