"""A7 Analytics Agent: observes every event to keep live platform metrics; reports
are computed by core/analytics.py."""
from collections import Counter

from app.agents.a2a import AgentSkill
from app.agents.base import Agent, AgentContext


class AnalyticsAgent(Agent):
    """A7 Analytics Agent: hears every event and keeps counts per topic and per verification outcome for the dashboards.
    """
    name = "analytics"
    title = "Analytics Agent"
    description = ("Tracks progress and competency improvement, and produces personal, college, workforce and "
                   "candidate-comparison analytics.")
    subscribes = ["*"]
    emits = []
    tools = {"personal_analytics"}
    skills = [AgentSkill(id="analytics", name="Learning analytics",
                         description="Progress, mastery, college and workforce reports", tags=["analytics"])]

    def __init__(self) -> None:
        self.topic_counts: Counter = Counter()
        self.verifications: Counter = Counter()

    def handle(self, ctx: AgentContext) -> None:
        """Count the event by topic and, for competency.verified or competency.not_met, by technology and outcome."""
        ev = ctx.event
        self.topic_counts[ev.topic] += 1
        if ev.topic in ("competency.verified", "competency.not_met"):
            self.verifications[(ev.payload["technology_id"], ev.topic)] += 1

    def snapshot(self) -> dict:
        """Return the counts so far: events per topic and verification outcomes per technology."""
        return {"events_by_topic": dict(self.topic_counts),
                "verifications": [{"technology_id": t, "outcome": o, "count": n}
                                  for (t, o), n in self.verifications.items()]}
