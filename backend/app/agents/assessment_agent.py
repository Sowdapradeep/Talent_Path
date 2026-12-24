"""A5 Assessment Agent: diagnostics, viva planning and final verification."""
from sqlalchemy import select

from app.agents.a2a import AgentSkill
from app.db.models import VivaSession
from app.agents.base import Agent, AgentContext


class AssessmentAgent(Agent):
    """A5 Assessment Agent: prepares the adaptive diagnostic, prepares the viva after the proctored assessment, and
    decides verification after the viva.
    """
    name = "assessment"
    title = "Assessment Agent"
    description = ("Prepares adaptive diagnostics, grades independent assessments, plans code-specific vivas and "
                   "produces the final competency verification.")
    subscribes = ["goal.selected", "assessment.finished", "viva.completed"]
    emits = ["diagnostic.ready", "profile.assessed", "viva.ready", "competency.verified", "competency.not_met"]
    tools = {"start_diagnostic", "start_viva", "verify_competency"}
    skills = [AgentSkill(id="diagnostic", name="Diagnostic assessment", description="Adaptive initial assessment",
                         tags=["assessment"]),
              AgentSkill(id="viva", name="Code-specific viva", description="Questions about the learner's own code",
                         tags=["viva"]),
              AgentSkill(id="verify", name="Competency verification", description="Evidence-based verification",
                         tags=["verification"])]

    def handle(self, ctx: AgentContext) -> None:
        """React to goal.selected (start the diagnostic, or skip it for a learner new to the technology and emit
        profile.assessed), assessment.finished (prepare the viva and emit viva.ready) and viva.completed (verify the
        competency and emit competency.verified or competency.not_met).
        """
        ev = ctx.event
        if ev.topic == "goal.selected" and ev.payload.get("knows_it") is False:
            # new to it: nothing to measure, so no diagnostic; the roadmap starts from the fundamentals
            ctx.emit("profile.assessed", {"goal_id": ev.payload["goal_id"], "diagnostic": "skipped"})
        elif ev.topic == "goal.selected":
            r = ctx.tool("start_diagnostic", user_id=ev.user_id, goal_id=ev.payload["goal_id"])
            ctx.emit("diagnostic.ready", {**r, "goal_id": ev.payload["goal_id"]})
        elif ev.topic == "assessment.finished":
            r = ctx.tool("start_viva", user_id=ev.user_id, assessment_id=ev.payload["assessment_id"])
            ctx.emit("viva.ready", {**r, "assessment_id": ev.payload["assessment_id"]})
        elif ev.topic == "viva.completed":
            report = ctx.tool("verify_competency", user_id=ev.user_id, assessment_id=ev.payload["assessment_id"],
                              viva_id=ev.payload["viva_id"])
            vivas = ctx.db.scalars(select(VivaSession.id).where(
                VivaSession.assessment_id == ev.payload["assessment_id"])).all()
            ctx.emit("competency.verified" if report["met"] else "competency.not_met",
                     {"technology_id": report["technology_id"], "level": report["level"], "score": report["score"],
                      "remaining_weaknesses": report["remaining_weaknesses"],
                      "viva_retake": len(vivas) > 1 and ev.payload["viva_id"] != min(vivas)})
