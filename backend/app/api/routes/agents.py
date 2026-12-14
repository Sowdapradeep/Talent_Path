"""A2A agent cards and JSON-RPC endpoint, MCP tool listing, agent metrics."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.agents.a2a import handle_jsonrpc
from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_runtime
from app.core import access
from app.db.models import User

router = APIRouter(tags=["agents (A2A / MCP)"])


@router.get("/a2a/agents")
def agent_cards(request: Request, rt: AgentRuntime = Depends(get_runtime)):
    return rt.cards(str(request.base_url).rstrip("/"))


@router.post("/a2a/{agent_name}")
def a2a_message(agent_name: str, body: dict, user: User = Depends(current_user),
                rt: AgentRuntime = Depends(get_runtime)):
    # Clients may only address events about themselves; managers may also trigger project matching.
    data = next((p.get("data") for p in body.get("params", {}).get("message", {}).get("parts", [])
                 if p.get("kind") == "data"), None) or {}
    data["user_id"] = user.id
    if data.get("topic") == "project.created":
        access.require(user, "project.compare")
    return handle_jsonrpc(rt, agent_name, body)


@router.get("/mcp/tools")
def mcp_tools(agent: str | None = None, rt: AgentRuntime = Depends(get_runtime)):
    return {"tools": rt.registry.list_for(agent), "grants": rt.registry.grants()}


@router.get("/api/agents/metrics")
def metrics(user: User = Depends(current_user), rt: AgentRuntime = Depends(get_runtime)):
    access.require(user, "workforce.analytics")
    return rt.agents["analytics"].snapshot() | {"dead_letters": len(getattr(rt.bus, "dead_letters", []))}
