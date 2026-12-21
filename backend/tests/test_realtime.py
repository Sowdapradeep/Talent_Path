"""C24 Real-time channel: agent notifications reach the signed-in user over WebSocket."""
from app.seed import DEMO_PASSWORD


def test_websocket_pushes_agent_notifications(client):
    token = client.post("/api/auth/login", json={"email": "student@demo.talentpath.dev",
                                                  "password": DEMO_PASSWORD}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    with client.websocket_connect("/ws") as ws:
        ws.send_text(token)
        msg = ws.receive_json()
    assert msg["topic"] == "diagnostic.ready" and msg["source"] == "assessment"


def test_websocket_rejects_bad_token(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws") as ws:
            ws.send_text("bad")
            ws.receive_json()


def test_notifications_are_read_from_the_event_log_with_a_cursor(client):
    """Notifications come from EventLog, so a separate agent worker process can produce them."""
    token = client.post("/api/auth/login", json={"email": "student2@demo.talentpath.dev",
                                                  "password": DEMO_PASSWORD}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    first = client.get("/api/notifications", headers=h).json()
    assert [n["topic"] for n in first] == ["diagnostic.ready"]
    assert client.get(f"/api/notifications?after={first[-1]['seq']}", headers=h).json() == []
