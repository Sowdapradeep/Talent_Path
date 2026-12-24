"""A8 Curriculum Agent: builds every technology's four-stage curriculum (Foundations, Intermediate, Advanced, Master
class) and writes the next topics' lessons ahead of the learner. Everything it writes goes through its reviewer
before anyone sees it (core/curriculum.py).

AI calls are slow and the bus is synchronous, so the work runs in the background: the agent only decides what is
needed and hands it to the runtime, which builds it and then publishes curriculum.ready."""
from sqlalchemy import select

from app.agents.a2a import AgentSkill
from app.agents.base import Agent, AgentContext
from app.core import curriculum
from app.core import roadmap as roadmaps
from app.core.profiling import goal_requirements
from app.db.models import LearningGoal, Roadmap

LESSONS_AHEAD = 3  # lessons written for the next topics on a roadmap


class CurriculumAgent(Agent):
    """A8 Curriculum Agent: builds each technology's four-stage curriculum and writes and reviews the next lessons ahead
    of the learner.
    """
    name = "curriculum"
    title = "Curriculum Agent"
    description = ("Builds each technology's curriculum from the basics to a master class in four stages, and writes "
                   "lessons ahead of the learner; a reviewer checks every topic, quiz and lesson before it is shown.")
    subscribes = ["goal.selected", "roadmap.created", "roadmap.modified"]
    emits = ["curriculum.ready"]
    tools: set[str] = set()
    skills = [AgentSkill(id="curriculum", name="Curriculum building",
                         description="Four-stage curriculum and reviewed lessons per technology",
                         tags=["curriculum", "content"])]

    def __init__(self, start) -> None:
        self.start = start  # runtime callback: start(job) runs the job in the background

    def handle(self, ctx: AgentContext) -> None:
        """On goal.selected, start building the curriculum of any goal technology that still needs one. On
        roadmap.created (or a roadmap re-planned for the curriculum), start writing the lessons of the next
        unfinished topics that have none yet.
        """
        ev = ctx.event
        if ev.topic == "goal.selected":
            goal = ctx.db.get(LearningGoal, ev.payload["goal_id"])
            if goal is None:
                return
            levels, _ = goal_requirements(ctx.db, goal)
            todo = [t for t in levels if curriculum.needs_build(ctx.db, t)]
            if todo:
                self.start({"kind": "ladder", "user_id": ev.user_id, "goal_id": goal.id, "technology_ids": todo})
        elif ev.topic == "roadmap.created" or (ev.topic == "roadmap.modified" and ev.payload.get("why") == "curriculum"):
            road = ctx.db.get(Roadmap, ev.payload.get("roadmap_id"))
            if road is None:
                road = ctx.db.scalar(select(Roadmap).where(Roadmap.user_id == ev.user_id, Roadmap.status == "active")
                                     .order_by(Roadmap.id.desc()))
            if road is None:
                return
            nxt = [i.concept_id for i in roadmaps.items(ctx.db, road)
                   if i.kind == "learn" and i.status != "done" and i.concept_id]
            todo = [c for c in dict.fromkeys(nxt) if curriculum.needs_lesson(ctx.db, c)][:LESSONS_AHEAD]
            if todo:
                self.start({"kind": "lessons", "user_id": ev.user_id, "concept_ids": todo})
