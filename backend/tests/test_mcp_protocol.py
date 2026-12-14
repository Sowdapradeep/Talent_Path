"""C20 MCP endpoint: the tool registry served over JSON-RPC, with a service token and per-agent grants."""
from dataclasses import replace

import pytest

from app.api import mcp

TOKEN = "test-mcp-service-token-0123456789"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def mcp_on(monkeypatch):
    monkeypatch.setattr(mcp, "settings", replace(mcp.settings, mcp_token=TOKEN))


def rpc(client, agent, method, params=None, req_id=1, headers=AUTH):
    body = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        body["params"] = params
    return client.post(f"/mcp?agent={agent}", json=body, headers=headers)


def test_endpoint_is_closed_without_a_configured_token(client):
    r = rpc(client, "tutor", "tools/list")
    assert r.status_code == 503 and "not configured" in r.json()["error"]["message"]


def test_wrong_token_is_rejected(client, mcp_on):
    r = rpc(client, "tutor", "tools/list", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401


def test_initialize_and_list_only_granted_tools(client, mcp_on):
    init = rpc(client, "tutor", "initialize", {"protocolVersion": mcp.PROTOCOL_VERSION, "capabilities": {},
                                               "clientInfo": {"name": "test", "version": "0"}}).json()["result"]
    assert init["protocolVersion"] == mcp.PROTOCOL_VERSION and "tools" in init["capabilities"]
    # notifications get 202 and no body
    note = client.post("/mcp?agent=tutor", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=AUTH)
    assert note.status_code == 202
    tools = rpc(client, "tutor", "tools/list").json()["result"]["tools"]
    assert {t["name"] for t in tools} == {"create_intervention", "search_content"}
    assert all("inputSchema" in t and t["inputSchema"]["type"] == "object" for t in tools)


def test_tools_call_returns_mcp_content(client, mcp_on):
    r = rpc(client, "tutor", "tools/call", {"name": "search_content",
                                            "arguments": {"query": "dictionary keys", "concept_id": "python.dicts"}}).json()
    result = r["result"]
    assert result["isError"] is False and result["content"][0]["type"] == "text"
    assert "dict" in result["content"][0]["text"].lower()


def test_tool_not_granted_to_agent_is_refused(client, mcp_on):
    r = rpc(client, "tutor", "tools/call", {"name": "create_escalation", "arguments": {}}).json()
    assert r["result"]["isError"] is True and "tool_not_granted" in r["result"]["content"][0]["text"]


def test_bad_arguments_and_unknown_names(client, mcp_on):
    bad = rpc(client, "tutor", "tools/call", {"name": "search_content", "arguments": {"concept_id": 5}}).json()
    assert bad["result"]["isError"] is True and "invalid_arguments" in bad["result"]["content"][0]["text"]
    assert rpc(client, "tutor", "tools/call", {"name": "no_such_tool", "arguments": {}}).json()["error"]["code"] == -32602
    assert rpc(client, "tutor", "resources/list").json()["error"]["code"] == -32601
    assert rpc(client, "no-such-agent", "tools/list").status_code == 404
