"""Agent runtime: wires the seven agents to the event bus and the MCP tool registry.

Per event and agent: idempotency check (EventLog) → handler in its own transaction →
commit → only then publish the agent's follow-up events (outbox ordering, Section 5.6)."""
from __future__ import annotations

import logging
import threading
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.agents.analytics_agent import AnalyticsAgent
from app.agents.assessment_agent import AssessmentAgent
from app.agents.base import Agent, AgentContext
from app.agents.bus import Event, InMemoryBus, RedisStreamsBus
from app.agents.coach import CoachAgent
from app.agents.curriculum import CurriculumAgent
from app.agents.learning_path import LearningPathAgent
from app.agents.role_gap import RoleGapAgent
from app.agents.skill_profiling import SkillProfilingAgent
from app.agents.tools import build_registry
from app.agents.tutor import TutorAgent
from app.ai.llm import LLMProvider, get_llm
from app.config import settings
from app.db.models import EventLog, NotificationState, utcnow

log = logging.getLogger(__name__)

# Only what a person sent, or asks a person to act on, reaches the bell. The agents' own steps (roadmap built or
# changed, viva prepared, retraining added...) are internal: they stay in the event log for the admin's agent view.
NOTIFY_TOPICS = {"chat.message", "message.received", "query.new", "query.reply", "mentor.escalated"}


class AgentRuntime:
    """Starts the eight agents: grants their MCP tools, subscribes them to the bus, logs every event, and serves
    notifications from the event log.
    """
    def __init__(self, session_factory: sessionmaker, bus=None, llm: LLMProvider | None = None,
                 background: bool = True) -> None:
        self.session_factory = session_factory
        self.background = background  # curriculum work in a thread (False: inline, for tests)
        self.bus = bus or (RedisStreamsBus(settings.redis_url) if settings.event_bus == "redis" else InMemoryBus())
        self.llm = llm or get_llm()
        self.registry = build_registry(self.llm)
        self.agents: dict[str, Agent] = {}
        for agent in (SkillProfilingAgent(), RoleGapAgent(), LearningPathAgent(), TutorAgent(), AssessmentAgent(),
                      CoachAgent(), AnalyticsAgent(), CurriculumAgent(self.start_curriculum)):
            self.register(agent)

    def register(self, agent: Agent) -> None:
        """Add an agent: grant its tools and subscribe it to each of its topics."""
        self.agents[agent.name] = agent
        self.registry.grant(agent.name, agent.tools)
        for topic in agent.subscribes:
            self.bus.subscribe(topic, lambda ev, a=agent: self._deliver(a, ev), consumer=agent.name)

    # ---- publishing ----
    def publish(self, topic: str, payload: dict, user_id: int | None = None, source: str = "api") -> Event:
        """Publish an event from the API (or another source), recording it in the event log first; returns the event."""
        ev = Event(topic=topic, payload=payload, source=source, user_id=user_id)
        self._log(ev, handled_by=None)
        self.bus.publish(ev)
        return ev

    def _log(self, ev: Event, handled_by: str | None, db: Session | None = None) -> None:
        own = db is None
        db = db or self.session_factory()
        try:
            db.add(EventLog(event_id=ev.id, topic=ev.topic, source=ev.source, user_id=ev.user_id,
                            payload=ev.payload, handled_by=handled_by))
            db.commit()
        finally:
            if own:
                db.close()

    # ---- delivery ----
    def _run(self, agent: Agent, ev: Event) -> list[Event]:
        with self.session_factory() as db:
            done = db.scalar(select(EventLog.id).where(EventLog.event_id == ev.id, EventLog.handled_by == agent.name))
            if done is not None:
                return []  # idempotent on redelivery
            ctx = AgentContext(agent=agent.name, db=db, registry=self.registry, event=ev)
            try:
                agent.handle(ctx)
                db.add(EventLog(event_id=ev.id, topic=ev.topic, source=ev.source, user_id=ev.user_id,
                                payload={}, handled_by=agent.name))
                db.commit()
            except Exception:
                db.rollback()
                raise
        return ctx.outbox

    def _deliver(self, agent: Agent, ev: Event) -> None:
        for out in self._run(agent, ev):
            self._log(out, handled_by=None)
            self.bus.publish(out)

    def deliver_direct(self, agent: Agent, ev: Event) -> list[Event]:
        """A2A entry point: deliver to one agent, then publish its outputs normally."""
        self._log(ev, handled_by=None)
        outbox = self._run(agent, ev)
        for out in outbox:
            self._log(out, handled_by=None)
            self.bus.publish(out)
        return outbox

    # ---- curriculum work (A8): slow AI calls, run outside the event that asked for them ----
    def start_curriculum(self, job: dict) -> None:
        """Run a Curriculum Agent job (build a curriculum or write lessons), in a background thread on the server. Does
        nothing without an AI model, so nothing is invented.
        """
        if getattr(self.llm, "name", "fake") == "fake":
            return  # no AI model: the listed topics are used as they are, nothing is invented
        if self.background:
            threading.Thread(target=self._curriculum_job, args=(job,), daemon=True, name="curriculum").start()
        else:
            self._curriculum_job(job)

    def _curriculum_job(self, job: dict) -> None:
        from app.core import curriculum
        try:
            if job["kind"] == "ladder":
                built: list[str] = []
                for tech in job["technology_ids"]:
                    key = f"ladder:{tech}"
                    if not curriculum.claim(key):
                        continue
                    try:
                        with self.session_factory() as db:
                            if curriculum.needs_build(db, tech):
                                r = curriculum.build_ladder(db, self.llm, tech)
                                if r["status"] == "ready" and r["added"]:
                                    built.append(tech)
                    finally:
                        curriculum.release(key)
                if built:
                    self.publish("curriculum.ready", {"goal_id": job["goal_id"], "technology_ids": built},
                                 user_id=job["user_id"], source="curriculum")
            elif job["kind"] == "lessons":
                for cid in job["concept_ids"]:
                    key = f"lesson:{cid}"
                    if not curriculum.claim(key):
                        continue
                    try:
                        with self.session_factory() as db:
                            if curriculum.needs_lesson(db, cid):
                                curriculum.write_lesson(db, self.llm, cid)
                    finally:
                        curriculum.release(key)
        except Exception:  # content work never breaks learning; the next event tries again
            log.exception("Curriculum job failed: %s", job.get("kind"))
            if not self.background:
                raise

    # ---- notifications (C24) ----
    # Read from EventLog, not process memory, so events emitted by a separate agent worker
    # (Redis Streams deployment) reach the API's WebSocket exactly like in-process ones.
    def notifications(self, user_id: int, after: int = 0, recent_seconds: int | None = None,
                      limit: int = 50, latest: bool = False) -> list[dict]:
        """Return a learner's notifications from the event log (only notifying topics), after a given sequence number or
        within recent seconds, oldest first or the latest ones, each marked read or unread.
        """
        limit = max(1, min(limit, 100))
        with self.session_factory() as db:
            state = db.get(NotificationState, user_id)
            last_read_seq = state.last_read_seq if state else 0
            q = select(EventLog).where(EventLog.user_id == user_id, EventLog.handled_by.is_(None),
                                       EventLog.topic.in_(NOTIFY_TOPICS), EventLog.id > after)
            if recent_seconds is not None:
                q = q.where(EventLog.created_at >= utcnow() - timedelta(seconds=recent_seconds))
            if latest and after == 0 and recent_seconds is None:
                rows = list(reversed(list(db.scalars(q.order_by(EventLog.id.desc()).limit(limit)))))
            else:
                rows = list(db.scalars(q.order_by(EventLog.id).limit(limit)))
            return [{"seq": e.id, "id": e.event_id, "topic": e.topic, "payload": e.payload, "source": e.source,
                     "ts": e.created_at.isoformat(), "read": e.id <= last_read_seq} for e in rows]

    def mark_notifications_read(self, user_id: int, seq: int | None = None) -> int:
        """Mark the learner's notifications read up to a sequence number (all of them when none is given); returns the
        new last-read number.
        """
        with self.session_factory() as db:
            target = seq
            if target is None:
                target = db.scalar(select(func.max(EventLog.id)).where(
                    EventLog.user_id == user_id, EventLog.handled_by.is_(None),
                    EventLog.topic.in_(NOTIFY_TOPICS))) or 0
            row = db.get(NotificationState, user_id)
            if row is None:
                try:
                    with db.begin_nested():
                        row = NotificationState(user_id=user_id, last_read_seq=max(0, target))
                        db.add(row)
                        db.flush()
                except IntegrityError:
                    row = db.get(NotificationState, user_id)
            if row is not None:
                row.last_read_seq = max(row.last_read_seq, max(0, target))
                row.updated_at = utcnow()
            db.commit()
            return row.last_read_seq if row is not None else max(0, target)

    def cards(self, base_url: str) -> list[dict]:
        """Return the A2A Agent Cards of all agents, with addresses under the given base URL."""
        return [a.card(base_url).model_dump() for a in self.agents.values()]
