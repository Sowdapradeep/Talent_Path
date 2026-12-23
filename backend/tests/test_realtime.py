"""C24 Real-time channel: agent notifications reach the signed-in user over WebSocket."""
from app.seed import DEMO_PASSWORD


def _uid(client, h) -> int:
    return client.get("/api/me", headers=h).json()["id"]


def test_websocket_pushes_notifications(client, app):
    token = client.post("/api/auth/login", json={"email": "student@demo.talentpath.dev",
                                                  "password": DEMO_PASSWORD}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    app.state.runtime.publish("chat.message", {"from_name": "Mentor"}, user_id=_uid(client, h), source="chat")
    with client.websocket_connect("/ws") as ws:
        ws.send_text(token)
        msg = ws.receive_json()
    assert msg["topic"] == "chat.message" and msg["source"] == "chat"


def test_agent_steps_are_internal_and_never_reach_the_bell(client):
    token = client.post("/api/auth/login", json={"email": "student2@demo.talentpath.dev",
                                                  "password": DEMO_PASSWORD}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    assert client.get("/api/goals/active", headers=h).json()["diagnostic"]  # the agents did run
    assert client.get("/api/notifications", headers=h).json() == []


def test_websocket_rejects_bad_token(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws") as ws:
            ws.send_text("bad")
            ws.receive_json()


def test_notifications_are_read_from_the_event_log_with_a_cursor(client, app):
    """Notifications come from EventLog, so a separate agent worker process can produce them."""
    token = client.post("/api/auth/login", json={"email": "student2@demo.talentpath.dev",
                                                  "password": DEMO_PASSWORD}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    app.state.runtime.publish("query.reply", {"subject": "Login"}, user_id=_uid(client, h), source="queries")
    first = client.get("/api/notifications", headers=h).json()
    assert [n["topic"] for n in first] == ["query.reply"]
    assert client.get(f"/api/notifications?after={first[-1]['seq']}", headers=h).json() == []
