"""Agent worker process for the Redis Streams deployment (Section 4.5, Figure 7).

    TALENTPATH_EVENT_BUS=redis python -m app.agents.worker

Runs one consumer thread per agent, each reading its own consumer group, so a crashed agent
resumes from its last acknowledged event. The API process only publishes; with the in-memory
bus (development and tests) the agents run inside the API process instead and this module is unused.
"""
from __future__ import annotations

import logging
import threading
import time

from app.agents.bus import RedisStreamsBus
from app.agents.runtime import AgentRuntime
from app.config import settings
from app.db.session import SessionLocal, create_schema, engine


def forward_statements_forever(interval_s: float = 30.0) -> None:  # pragma: no cover - long-running loop
    """C23: copy new xAPI statements to the Learning Record Store every `interval_s` seconds."""
    from app.core import lrs

    log = logging.getLogger("talentpath.lrs")
    with lrs.make_client() as client:
        while True:
            try:
                with SessionLocal() as db:
                    sent = lrs.forward_all(db, client)
                if sent:
                    log.info("forwarded %d xAPI statements", sent)
            except Exception as exc:  # keep the loop alive; the cursor makes the next attempt resume safely
                log.warning("LRS forwarding failed, will retry: %s", exc)
            time.sleep(interval_s)


def main() -> None:  # pragma: no cover - exercised in the Compose deployment
    """Run the agents as a separate worker process on the Redis Streams bus (Stage 3). Refuses to start unless
    TALENTPATH_EVENT_BUS is redis.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if settings.event_bus != "redis":
        raise SystemExit("The agent worker needs TALENTPATH_EVENT_BUS=redis; with the in-memory bus agents run in the API.")
    create_schema(engine)
    bus = RedisStreamsBus(settings.redis_url)
    runtime = AgentRuntime(SessionLocal, bus=bus)
    threads = [threading.Thread(target=bus.run_consumer, args=(name,), name=f"agent-{name}", daemon=True)
               for name in runtime.agents]
    if settings.lrs_url:
        threads.append(threading.Thread(target=forward_statements_forever, name="lrs-forwarder", daemon=True))
    for t in threads:
        t.start()
    logging.getLogger("talentpath.worker").info("agents running: %s", ", ".join(runtime.agents))
    for t in threads:
        t.join()


if __name__ == "__main__":
    main()
