import asyncio
from types import SimpleNamespace
from app.api import ws as ws_module
from app.db.models import EventLog

def test_replay_drains_real_pages(app, session_factory, monkeypatch):
    user_id = 987654
    with session_factory() as db:
        db.add_all([EventLog(event_id=f"burst-{i}", topic="diagnostic.ready", source="test", user_id=user_id, payload={"i": i}) for i in range(55)])
        db.commit()

    class Socket:
        def __init__(self): self.app = app; self.query_params = {}; self.url = SimpleNamespace(query=""); self.receives = 0; self.sent = []
        async def accept(self): pass
        async def receive(self):
            self.receives += 1
            if self.receives == 1: return {"type": "websocket.receive", "text": "test"}
            if self.receives == 2: await asyncio.sleep(2)
            return {"type": "websocket.disconnect"}
        async def send_json(self, item): self.sent.append(item)
    monkeypatch.setattr(ws_module, "_user_id", lambda app, token: user_id)
    socket = Socket()
    asyncio.run(asyncio.wait_for(ws_module.notifications(socket), timeout=4))
    assert [item["payload"]["i"] for item in socket.sent] == list(range(55))