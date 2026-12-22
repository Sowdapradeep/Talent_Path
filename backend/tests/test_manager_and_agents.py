"""Talent selection (C15), workforce analytics (C16), A2A (C19) and MCP grants (C20)."""
import pytest

from app.core.errors import Forbidden


def test_candidates_ranked_on_verified_skills_with_explanations(client, as_user):
    h = as_user("manager@demo.talentpath.dev")
    p = client.post("/api/manager/projects", headers=h, json={
        "name": "SYNTHETIC: Angular migration", "start_date": "2027-01-15", "duration_weeks": 12,
        "location": "Chennai", "headcount": 1,
        "requirements": [{"technology_id": "javascript", "required_level": 3},
                         {"technology_id": "react", "required_level": 3}]}).json()
    data = client.get(f"/api/manager/projects/{p['id']}/candidates", headers=h).json()
    top = data["candidates"][0]
    assert top["name"].startswith("Ravi") and top["requirements_met"] == 2 and top["available"]
    uma = next(c for c in data["candidates"] if c["name"].startswith("Uma"))
    react = next(r for r in uma["requirements"] if r["technology_id"] == "react")
    assert react["met"] is False and react["claimed_level_unverified"] == 2  # claims never count
    assert any("not verified" in e for e in uma["explanation"])
    sel = client.post(f"/api/manager/projects/{p['id']}/select", json={"user_ids": [top["user_id"]]}, headers=h)
    assert sel.json()["selected_user_ids"] == [top["user_id"]]


def test_workforce_analytics_shows_supply_and_gaps(client, as_user):
    w = client.get("/api/manager/workforce", headers=as_user("manager@demo.talentpath.dev")).json()
    assert w["associates"] == 4
    assert any(s["technology_id"] == "python" for s in w["skill_distribution"])


def test_agent_cards_published_for_all_eight_agents(client):
    cards = client.get("/a2a/agents").json()
    assert len(cards) == 8
    assert {c["name"] for c in cards} >= {"Coach Agent", "Assessment Agent", "Learning Path Agent", "Curriculum Agent"}


def test_a2a_message_send_routes_to_agent(client, as_user):
    h = as_user("associate@demo.talentpath.dev")
    body = {"jsonrpc": "2.0", "id": 1, "method": "message/send",
            "params": {"message": {"role": "user", "parts": [{"kind": "data", "data": {
                "topic": "recommendation.requested", "payload": {}}}]}}}
    r = client.post("/a2a/role-gap", json=body, headers=h).json()
    assert r["result"]["status"]["state"] == "completed"
    assert r["result"]["artifacts"][0]["parts"][0]["data"]["topic"] == "recommendations.ready"


def test_mcp_tools_are_granted_per_agent(app):
    rt = app.state.runtime
    tools = client_tools = rt.registry.list_for("tutor")
    assert {t["name"] for t in client_tools} == {"create_intervention", "search_content"}
    assert all("inputSchema" in t for t in tools)
    with app.state.session_factory() as db, pytest.raises(Forbidden):
        rt.registry.call("tutor", "create_escalation", db, user_id=1, concept_id="python.dicts", reason="x",
                         evidence_ids=[])
