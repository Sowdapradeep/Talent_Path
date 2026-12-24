"""C20 MCP-style tool registry. Agents reach data and side effects only through these
tools. Each tool has a JSON input schema (from a Pydantic model) and each agent has an
explicit grant list; every call is validated and permission-checked.

`list_for(agent)` returns tools in MCP `tools/list` shape (name, description, inputSchema)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, NotFound


@dataclass
class Tool:
    """One MCP tool: its name, description, input model (the JSON schema of its arguments) and the function that runs
    it.
    """
    name: str
    description: str
    input_model: type[BaseModel]
    fn: Callable[..., object]


class ToolRegistry:
    """The MCP tool registry: the tools, and which agent is granted which tools."""
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}
        self._grants: dict[str, set[str]] = {}
        self.calls: list[tuple[str, str]] = []

    def register(self, name: str, description: str, input_model: type[BaseModel]):
        """Decorator that registers a function as a tool with a name, a description and an input model."""
        def deco(fn):
            self._tools[name] = Tool(name, description, input_model, fn)
            return fn
        return deco

    def grant(self, agent: str, tools: set[str]) -> None:
        """Grant an agent a set of tools; raises ValueError if any of them is not registered."""
        unknown = tools - set(self._tools)
        if unknown:
            raise ValueError(f"Unknown tools granted to {agent}: {sorted(unknown)}")
        self._grants[agent] = set(tools)

    def call(self, agent: str, name: str, db: Session, **args):
        """Run a tool for an agent: refuse unknown tools and tools the agent is not granted, validate the arguments
        against the input model, then call it.
        """
        if name not in self._tools:
            raise NotFound(f"Unknown tool {name}")
        if name not in self._grants.get(agent, set()):
            raise Forbidden(f"Agent {agent} is not granted tool {name}", code="tool_not_granted")
        tool = self._tools[name]
        params = tool.input_model(**args)
        self.calls.append((agent, name))
        return tool.fn(db, **params.model_dump())

    def list_for(self, agent: str | None = None) -> list[dict]:
        """List the tools (name, description, input schema) granted to an agent, or every tool when no agent is given.
        """
        names = self._grants.get(agent, set()) if agent else set(self._tools)
        return [{"name": t.name, "description": t.description, "inputSchema": t.input_model.model_json_schema()}
                for t in self._tools.values() if t.name in names]

    def grants(self) -> dict[str, list[str]]:
        """Return each agent's granted tool names."""
        return {a: sorted(g) for a, g in self._grants.items()}
