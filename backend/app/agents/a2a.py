"""C19 A2A layer: Agent Cards and JSON-RPC `message/send` routing.

Each agent publishes a card (name, description, skills, events handled). A message
whose data part carries {topic, payload, user_id} is delivered to the addressed agent
as an event; the task result lists the follow-up events the agent emitted."""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.bus import Event

PROTOCOL_VERSION = "0.3.0"


class AgentSkill(BaseModel):
    """One skill listed on an A2A Agent Card: an id, a name, a description and tags."""
    id: str
    name: str
    description: str
    tags: list[str] = Field(default_factory=list)


class AgentCard(BaseModel):
    """An agent's A2A Agent Card: who it is, where to reach it, its skills, and the events it subscribes to and emits.
    """
    name: str
    description: str
    url: str
    version: str = "1.0.0"
    protocolVersion: str = PROTOCOL_VERSION
    defaultInputModes: list[str] = ["application/json"]
    defaultOutputModes: list[str] = ["application/json"]
    capabilities: dict = {"streaming": False, "pushNotifications": False}
    skills: list[AgentSkill]
    subscribes: list[str]
    emits: list[str]


def jsonrpc_error(req_id, code: int, message: str) -> dict:
    """Build a JSON-RPC 2.0 error response with the given request id, error code and message."""
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_jsonrpc(runtime, agent_name: str, request: dict) -> dict:
    """Handle an A2A JSON-RPC 2.0 request for one agent. Only the method message/send is supported; the message needs a
    data part with a topic the agent subscribes to. The event is delivered straight to that agent, and the result is
    a completed task whose artifacts are the events the agent emitted; otherwise a JSON-RPC error.
    """
    req_id = request.get("id")
    if request.get("jsonrpc") != "2.0" or request.get("method") != "message/send":
        return jsonrpc_error(req_id, -32601, "Only JSON-RPC 2.0 method 'message/send' is supported")
    agent = runtime.agents.get(agent_name)
    if agent is None:
        return jsonrpc_error(req_id, -32001, f"Unknown agent {agent_name}")
    parts = request.get("params", {}).get("message", {}).get("parts", [])
    data = next((p.get("data") for p in parts if p.get("kind") == "data"), None)
    if not data or "topic" not in data:
        return jsonrpc_error(req_id, -32602, "Message needs a data part with a 'topic'")
    if data["topic"] not in agent.subscribes:
        return jsonrpc_error(req_id, -32602, f"{agent_name} does not handle '{data['topic']}'")
    ev = Event(topic=data["topic"], payload=data.get("payload", {}), source="a2a-client", user_id=data.get("user_id"))
    emitted = runtime.deliver_direct(agent, ev)
    return {"jsonrpc": "2.0", "id": req_id, "result": {
        "kind": "task", "id": ev.id, "status": {"state": "completed"},
        "artifacts": [{"parts": [{"kind": "data", "data": {"topic": e.topic, "payload": e.payload}}]} for e in emitted],
    }}
