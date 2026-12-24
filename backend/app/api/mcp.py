"""C20 MCP server endpoint: the tool registry over the Model Context Protocol wire format.

    POST /mcp?agent=<agent name>
    Authorization: Bearer <TALENTPATH_MCP_TOKEN>
    body: one JSON-RPC 2.0 request — initialize | ping | tools/list | tools/call

Tools are exactly those of the in-process registry (same JSON schemas, same per-agent grants), so an
agent running out of process, or an external MCP client acting as one of the seven agents, gets the
same contract and the same permission checks. Without a configured service token the endpoint refuses
every request: tools can change learner data and must never be open to the public.
"""
from __future__ import annotations

import hmac

from fastapi import APIRouter, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response
from app.api.responses import JSONResponse
from pydantic import ValidationError

from app.config import settings
from app.core.errors import DomainError

router = APIRouter(tags=["agents (A2A / MCP)"])

PROTOCOL_VERSION = "2025-06-18"
SERVER_INFO = {"name": "talentpath-tools", "version": "1.0.0"}

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602


def _error(req_id, code: int, message: str, status: int = 200) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}, status_code=status)


def _result(req_id, result: dict) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": req_id, "result": result})


def _tool_result(payload, is_error: bool = False) -> dict:
    import json

    data = jsonable_encoder(payload)
    out = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}], "isError": is_error}
    if not is_error and isinstance(data, dict):
        out["structuredContent"] = data
    return out


def _authorized(request: Request) -> bool:
    token = settings.mcp_token
    if not token:
        return False
    supplied = request.headers.get("authorization", "")
    return hmac.compare_digest(supplied.encode(), f"Bearer {token}".encode())


@router.post("/mcp")
async def mcp(request: Request, agent: str):
    """The MCP endpoint (JSON-RPC 2.0) for outside MCP clients, protected by TALENTPATH_MCP_TOKEN: list tools and call
    them as the named agent, within that agent's grants.
    """
    if not settings.mcp_token:
        return _error(None, INVALID_REQUEST, "MCP endpoint disabled: TALENTPATH_MCP_TOKEN is not configured", 503)
    if not _authorized(request):
        return _error(None, INVALID_REQUEST, "Missing or invalid MCP service token", 401)
    rt = request.app.state.runtime
    if agent not in rt.agents:
        return _error(None, INVALID_PARAMS, f"Unknown agent '{agent}'", 404)
    try:
        msg = await request.json()
    except ValueError:
        return _error(None, PARSE_ERROR, "Body is not valid JSON")
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return _error(msg.get("id") if isinstance(msg, dict) else None, INVALID_REQUEST,
                      "Expected a single JSON-RPC 2.0 request object")
    req_id, method, params = msg.get("id"), msg["method"], msg.get("params") or {}
    if "id" not in msg:  # notification (e.g. notifications/initialized): acknowledge, no body
        return Response(status_code=202)

    if method == "initialize":
        return _result(req_id, {"protocolVersion": PROTOCOL_VERSION,
                                "capabilities": {"tools": {"listChanged": False}},
                                "serverInfo": SERVER_INFO,
                                "instructions": f"TalentPath platform tools granted to the '{agent}' agent."})
    if method == "ping":
        return _result(req_id, {})
    if method == "tools/list":
        return _result(req_id, {"tools": rt.registry.list_for(agent)})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(args, dict):
            return _error(req_id, INVALID_PARAMS, "tools/call needs params.name (string) and params.arguments (object)")
        if name not in {t["name"] for t in rt.registry.list_for(None)}:
            return _error(req_id, INVALID_PARAMS, f"Unknown tool: {name}")
        with request.app.state.session_factory() as db:
            try:
                out = rt.registry.call(agent, name, db, **args)
                db.commit()
            except ValidationError as exc:
                db.rollback()
                return _result(req_id, _tool_result({"error": "invalid_arguments", "details": exc.errors(include_url=False)}, True))
            except DomainError as exc:
                db.rollback()
                return _result(req_id, _tool_result({"error": exc.code, "message": exc.message}, True))
            return _result(req_id, _tool_result(out if isinstance(out, dict) else {"result": out}))
    return _error(req_id, METHOD_NOT_FOUND, f"Method not found: {method}")
