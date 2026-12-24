"""A1 Skill Profiling Agent: maintains claimed, assessed and verified skills."""
from app.agents.a2a import AgentSkill
from app.agents.base import Agent, AgentContext


class SkillProfilingAgent(Agent):
    """A1 Skill Profiling Agent: keeps claimed, assessed and verified skills apart and updates them from evidence."""
    name = "skill-profiling"
    title = "Skill Profiling Agent"
    description = ("Understands existing knowledge, separates claimed from assessed and verified competencies, "
                   "and keeps the verified competency history.")
    subscribes = ["profile.updated", "diagnostic.completed", "competency.verified", "competency.not_met"]
    emits = ["profile.assessed"]
    tools = {"get_skill_profile", "get_concept_mastery", "mark_roadmap_done", "close_verified"}
    skills = [AgentSkill(id="profile", name="Maintain skill profile",
                         description="Claimed vs assessed vs verified skills with evidence", tags=["profile"])]

    def handle(self, ctx: AgentContext) -> None:
        """React to diagnostic.completed (record the measured concept mastery, emit profile.assessed), profile.updated
        (refresh the skill profile), competency.verified (close the technology's open assessment, viva and retraining
        items) and competency.not_met (mark the assessment and viva roadmap items done so retraining comes next).
        """
        ev = ctx.event
        if ev.topic == "diagnostic.completed":
            for concept_id in ev.payload.get("concepts", []):
                ctx.tool("get_concept_mastery", user_id=ev.user_id, concept_id=concept_id)
            ctx.emit("profile.assessed", {"goal_id": ev.payload["goal_id"]})
        elif ev.topic == "profile.updated":
            ctx.tool("get_skill_profile", user_id=ev.user_id)
        elif ev.topic == "competency.verified":
            ctx.tool("close_verified", user_id=ev.user_id, technology_id=ev.payload["technology_id"])
        elif ev.topic == "competency.not_met" and not ev.payload.get("viva_retake"):
            # the assessment and viva just taken are done; a viva retake re-did neither item on the roadmap
            tech = ev.payload["technology_id"]
            ctx.tool("mark_roadmap_done", user_id=ev.user_id, technology_id=tech, kind="assessment")
            ctx.tool("mark_roadmap_done", user_id=ev.user_id, technology_id=tech, kind="viva")
