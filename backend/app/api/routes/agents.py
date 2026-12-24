"""A2A agent cards and JSON-RPC endpoint, MCP tool listing, agent metrics."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from sqlalchemy.orm import Session

from app.agents.a2a import handle_jsonrpc, jsonrpc_error
from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runtime
from app.core import access
from app.core.errors import DomainError, Forbidden
from app.db.models import AssessmentSession, LearningGoal, Project, Roadmap, Submission, User, VivaSession

router = APIRouter(tags=["agents (A2A / MCP)"])


@router.get("/a2a/agents")
def agent_cards(request: Request, rt: AgentRuntime = Depends(get_runtime)):
    """List the A2A Agent Cards of all eight agents."""
    return rt.cards(str(request.base_url).rstrip("/"))


# Records an event payload may name, and the column holding their owner: a client may only name its own.
_OWNED = {"assessment_id": (AssessmentSession, "user_id"), "session_id": (AssessmentSession, "user_id"),
          "check_id": (AssessmentSession, "user_id"), "viva_id": (VivaSession, "user_id"),
          "goal_id": (LearningGoal, "user_id"), "submission_id": (Submission, "user_id"),
          "roadmap_id": (Roadmap, "user_id"), "project_id": (Project, "manager_id")}


def _require_own_records(db: Session, user: User, payload: dict) -> None:
    for key, (model, owner) in _OWNED.items():
        if key not in payload:
            continue
        ref = payload[key]
        row = db.get(model, ref) if type(ref) is int and 0 < ref < 2**31 else None
        if row is None or getattr(row, owner) != user.id:
            raise Forbidden("An agent message may only refer to your own records", code="user_out_of_scope")


@router.post("/a2a/{agent_name}")
def a2a_message(agent_name: str, body: dict, user: User = Depends(current_user),
                rt: AgentRuntime = Depends(get_runtime), db: Session = Depends(get_db)):
    """Send an A2A message/send request to one agent. The event is always about the signed-in user, may name only their
    own records, and project matching needs a manager.
    """
    # Clients may only address events about themselves; managers may also trigger project matching.
    req_id = body.get("id")
    params = body.get("params")
    message = params.get("message") if isinstance(params, dict) else None
    parts = message.get("parts") if isinstance(message, dict) else None
    if not isinstance(parts, list) or not all(isinstance(p, dict) for p in parts):
        return jsonrpc_error(req_id, -32602, "params.message.parts must be a list of parts")
    data = next((p.get("data") for p in parts if p.get("kind") == "data"), None)
    if data is not None:
        if not isinstance(data, dict) or not isinstance(data.get("payload", {}), dict):
            return jsonrpc_error(req_id, -32602, "A data part needs an object with a 'topic' and a 'payload' object")
        data["user_id"] = user.id
        if data.get("topic") == "project.created":
            access.require(user, "project.compare")
        _require_own_records(db, user, data.get("payload", {}))
    try:
        return handle_jsonrpc(rt, agent_name, body)
    except DomainError:
        raise
    except Exception:  # the agent could not use this payload (for example a field it needs is missing)
        return jsonrpc_error(req_id, -32602, "The agent could not handle this message's payload")


@router.get("/mcp/tools")
def mcp_tools(agent: str | None = None, rt: AgentRuntime = Depends(get_runtime)):
    """List the MCP tools (all, or one agent's) and every agent's grants."""
    return {"tools": rt.registry.list_for(agent), "grants": rt.registry.grants()}


@router.get("/api/agents/metrics")
def metrics(user: User = Depends(current_user), rt: AgentRuntime = Depends(get_runtime)):
    """Agent counts for managers: events per topic, verification outcomes and dead letters."""
    access.require(user, "workforce.analytics")
    return rt.agents["analytics"].snapshot() | {"dead_letters": len(getattr(rt.bus, "dead_letters", []))}
