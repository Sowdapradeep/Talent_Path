"""C24 Real-time channel: pushes agent notifications (interventions, roadmap changes,
escalations, verification results) to the signed-in user."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.api.deps import user_from_token
from app.core.errors import DomainError

router = APIRouter()

RECHECK_EVERY = 60  # polls (about seconds) between re-checks of the token: an expired token or removed access ends the stream


def _user_id(app, token: str) -> int | None:
    with app.state.session_factory() as db:
        try:
            return user_from_token(db, token).id
        except DomainError:
            return None


@router.websocket("/ws")
async def notifications(ws: WebSocket, token: str):
    app = ws.app
    # database work runs in the thread pool: a blocking query here would stall every other request
    user_id = await run_in_threadpool(_user_id, app, token)
    if user_id is None:
        await ws.close(code=4401)
        return
    await ws.accept()
    rt = app.state.runtime
    after: int | None = None
    polls = 0
    try:
        while True:
            polls += 1
            if polls % RECHECK_EVERY == 0 and await run_in_threadpool(_user_id, app, token) != user_id:
                await ws.close(code=4401)
                return
            if after is None:
                # First poll replays the last two minutes (covers a page reload), then follows a cursor.
                floor = await run_in_threadpool(_latest_seq, rt, user_id)
                items = await run_in_threadpool(lambda: rt.notifications(user_id, recent_seconds=120))
                after = max(floor, items[-1]["seq"]) if items else floor
            else:
                items = await run_in_threadpool(lambda: rt.notifications(user_id, after=after))
                if items:
                    after = items[-1]["seq"]
            for n in items:
                await ws.send_json(n)
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        return


def _latest_seq(rt, user_id: int) -> int:
    from sqlalchemy import func, select

    from app.db.models import EventLog

    with rt.session_factory() as db:
        return db.scalar(select(func.max(EventLog.id)).where(EventLog.user_id == user_id)) or 0
