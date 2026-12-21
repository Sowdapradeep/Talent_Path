import pytest
from starlette.websockets import WebSocketDisconnect


@pytest.mark.parametrize("frame", [None, b"bad", "x" * 4097])
def test_websocket_requires_bounded_text(client, frame):
    with client.websocket_connect("/ws") as ws:
        if isinstance(frame, bytes):
            ws.send_bytes(frame)
        elif isinstance(frame, str):
            ws.send_text(frame)
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4401


def test_websocket_rejects_query_credentials(client):
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws?token=bad"):
            pass
    assert exc.value.code == 4401

@pytest.mark.parametrize(("frame", "close_code"), [({"type": "websocket.disconnect", "code": 1000}, None), ({"type": "websocket.receive", "text": "unexpected"}, 1008)])
def test_idle_socket_cleanup(monkeypatch, frame, close_code):
    import asyncio
    from types import SimpleNamespace
    from app.api import ws as ws_module

    seen = []
    class Runtime:
        def notifications(self, user_id, **kwargs): seen.append(user_id); return []
    class Socket:
        def __init__(self): self.app = SimpleNamespace(state=SimpleNamespace(runtime=Runtime())); self.url = SimpleNamespace(query=""); self.messages = iter([{"type": "websocket.receive", "text": "unused"}, frame]); self.closed = None
        async def accept(self): pass
        async def receive(self): return next(self.messages)
        async def close(self, code): self.closed = code
    monkeypatch.setattr(ws_module, "_user_id", lambda app, token: 1)
    monkeypatch.setattr(ws_module, "_latest_seq", lambda rt, user_id: 0)
    socket = Socket()
    asyncio.run(asyncio.wait_for(ws_module.notifications(socket), timeout=0.9))
    assert seen == [1]
    assert socket.closed == close_code


def test_replay_drains_first_page(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from app.api import ws as ws_module

    calls = []
    class Runtime:
        def notifications(self, user_id, **kwargs): calls.append(kwargs); return [{"seq": 1}, {"seq": 2}] if len(calls) == 1 else []
    class Socket:
        def __init__(self): self.app = SimpleNamespace(state=SimpleNamespace(runtime=Runtime())); self.query_params = {}; self.receives = 0; self.sent = []; self.url = SimpleNamespace(query="")
        async def accept(self): pass
        async def receive(self):
            self.receives += 1
            if self.receives == 1: return {"type": "websocket.receive", "text": "t"}
            if self.receives == 2: await asyncio.sleep(2)
            return {"type": "websocket.disconnect"}
        async def send_json(self, item): self.sent.append(item)
    monkeypatch.setattr(ws_module, "_user_id", lambda app, token: 1)
    monkeypatch.setattr(ws_module, "_latest_seq", lambda rt, user_id: 100)
    socket = Socket()
    asyncio.run(asyncio.wait_for(ws_module.notifications(socket), timeout=3))
    assert calls[1]["after"] == 2