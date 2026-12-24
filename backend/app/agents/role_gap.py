"""A2 Role and Gap Analysis Agent: required competencies, gaps, recommendations and
project-candidate comparison."""
from app.agents.a2a import AgentSkill
from app.agents.base import Agent, AgentContext


class RoleGapAgent(Agent):
    """A2 Role and Gap Analysis Agent: compares a learner's measured skills with their goal, makes recommendations, and
    ranks candidates for projects.
    """
    name = "role-gap"
    title = "Role and Gap Analysis Agent"
    description = ("Analyses selected roles and technology stacks, identifies technology- and concept-level gaps, "
                   "recommends related technologies and compares project requirements with associates.")
    subscribes = ["profile.assessed", "project.created", "recommendation.requested"]
    emits = ["gap.analyzed", "candidates.ranked", "recommendations.ready"]
    tools = {"analyze_gaps", "recommend", "rank_candidates"}
    skills = [AgentSkill(id="gaps", name="Gap analysis", description="Technology and concept gaps", tags=["gap"]),
              AgentSkill(id="recommend", name="Recommendations", description="Explainable role/tech suggestions",
                         tags=["recommendation"]),
              AgentSkill(id="candidates", name="Candidate matching", description="Verified-skill project matching",
                         tags=["manager"])]

    def handle(self, ctx: AgentContext) -> None:
        """React to profile.assessed (analyse the gaps, emit gap.analyzed), recommendation.requested (emit
        recommendations.ready) and project.created (rank candidates on verified skills, emit candidates.ranked).
        """
        ev = ctx.event
        if ev.topic == "profile.assessed":
            gaps = ctx.tool("analyze_gaps", user_id=ev.user_id, goal_id=ev.payload["goal_id"])
            ctx.emit("gap.analyzed", {"goal_id": ev.payload["goal_id"], "gap_concepts": gaps["summary"]["gap_concepts"]})
        elif ev.topic == "recommendation.requested":
            recs = ctx.tool("recommend", user_id=ev.user_id)
            ctx.emit("recommendations.ready", {"technologies": [t["technology_id"] for t in recs["technologies"]],
                                               "roles": [r["role_id"] for r in recs["roles"]]})
        elif ev.topic == "project.created":
            ranked = ctx.tool("rank_candidates", manager_id=ev.user_id, project_id=ev.payload["project_id"])
            ctx.emit("candidates.ranked", {"project_id": ev.payload["project_id"],
                                           "top": [c["user_id"] for c in ranked[:5]]})
