"""A4 Content Curation and Tutor Agent: adaptive re-teaching and targeted exercises.
(Interactive tutoring replies are served synchronously by core/studio.ask_tutor through
the same LLM provider and shared context.)"""
from app.agents.a2a import AgentSkill
from app.agents.base import Agent, AgentContext


class TutorAgent(Agent):
    """A4 Content Curation and Tutor Agent (E.D.I.T.H.): prepares targeted re-teaching and exercises when the Coach
    Agent asks for help.
    """
    name = "tutor"
    title = "Content Curation and Tutor Agent"
    description = ("Teaches with the learner's shared Studio context, curates content, and on intervention requests "
                   "re-teaches with a different strategy plus a targeted exercise.")
    subscribes = ["intervention.requested"]
    emits = ["exercise.generated"]
    tools = {"create_intervention", "search_content"}
    skills = [AgentSkill(id="tutor", name="Adaptive teaching",
                         description="Explanations, hints, examples, targeted exercises", tags=["learning"])]

    def handle(self, ctx: AgentContext) -> None:
        """On intervention.requested, re-teach the concept with the chosen strategy and a targeted exercise, then emit
        exercise.generated.
        """
        p = ctx.event.payload
        result = ctx.tool("create_intervention", user_id=ctx.event.user_id, concept_id=p["concept_id"],
                          strategy=p["strategy"], reasons=p["reasons"], evidence_ids=p["evidence_ids"],
                          error_type=p.get("error_type"))
        ctx.emit("exercise.generated", {**result, "concept_id": p["concept_id"]})
