"""Agent base class and per-event context."""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.agents.a2a import AgentCard, AgentSkill
from app.agents.bus import Event
from app.agents.mcp_tools import ToolRegistry


@dataclass
class AgentContext:
    agent: str
    db: Session
    registry: ToolRegistry
    event: Event
    outbox: list[Event] = field(default_factory=list)

    def tool(self, name: str, **args):
        return self.registry.call(self.agent, name, self.db, **args)

    def emit(self, topic: str, payload: dict, user_id: int | None = None) -> None:
        self.outbox.append(Event(topic=topic, payload=payload, source=self.agent,
                                 user_id=user_id if user_id is not None else self.event.user_id))


class Agent:
    name: str = ""
    title: str = ""
    description: str = ""
    subscribes: list[str] = []
    emits: list[str] = []
    tools: set[str] = set()
    skills: list[AgentSkill] = []

    def handle(self, ctx: AgentContext) -> None:  # pragma: no cover - abstract
        raise NotImplementedError

    def card(self, base_url: str) -> AgentCard:
        return AgentCard(name=self.title, description=self.description, url=f"{base_url}/a2a/{self.name}",
                         skills=self.skills, subscribes=self.subscribes, emits=self.emits)
