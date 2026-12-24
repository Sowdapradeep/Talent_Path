"""C18 Event bus: one interface, two implementations.

- InMemoryBus: development/tests; delivery is synchronous and its order is fixed.
- RedisStreamsBus: production; consumer group per agent, at-least-once delivery,
  failed messages retried (reclaimed after an idle time), dead-letter stream after
  MAX_DELIVERIES deliveries."""
from __future__ import annotations

import json
import logging
import os
import socket
import time
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

log = logging.getLogger(__name__)
MAX_DELIVERIES = 3


@dataclass
class Event:
    """One event on the bus: a topic, a payload, the agent or API that sent it, the learner it concerns, a unique id and
    a timestamp.
    """
    topic: str
    payload: dict
    source: str
    user_id: int | None = None
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_json(self) -> str:
        """Serialise the event to JSON (used by the Redis Streams bus)."""
        return json.dumps(asdict(self))

    @staticmethod
    def from_json(s: str) -> "Event":
        """Rebuild an event from its JSON form."""
        return Event(**json.loads(s))


Handler = Callable[[Event], None]


class InMemoryBus:
    """Stage 2 event bus inside the API process. Events are delivered in publish order to every subscriber of the topic
    (or of '*'); a failing handler is retried up to MAX_DELIVERIES times, then the event is kept as a dead letter.
    """
    def __init__(self) -> None:
        self._subs: list[tuple[str, str, Handler]] = []
        self._queue: deque[Event] = deque()
        self._draining = False
        self.dead_letters: list[tuple[Event, str, str]] = []
        self.history: list[Event] = []

    def subscribe(self, topic: str, handler: Handler, consumer: str) -> None:
        """Register a handler for a topic ('*' for every topic) under a consumer name."""
        self._subs.append((topic, consumer, handler))

    def publish(self, event: Event) -> None:
        """Queue the event and deliver it, and any events the handlers publish in turn, one after another in order."""
        self._queue.append(event)
        if self._draining:
            return
        self._draining = True
        try:
            while self._queue:
                ev = self._queue.popleft()
                self.history.append(ev)
                for topic, consumer, handler in list(self._subs):
                    if topic in (ev.topic, "*"):
                        for attempt in range(1, MAX_DELIVERIES + 1):
                            try:
                                handler(ev)
                                break
                            except Exception as exc:  # retry, then dead-letter
                                log.exception("Handler %s failed on %s (attempt %d)", consumer, ev.topic, attempt)
                                if attempt == MAX_DELIVERIES:
                                    self.dead_letters.append((ev, consumer, repr(exc)))
        finally:
            self._draining = False


class RedisStreamsBus:
    """One stream, one consumer group per agent. Each worker process reads as its own consumer
    (`<agent>@<host>:<pid>`), so replicas share the work. A handler failure leaves the message
    pending; after `retry_idle_ms` it is reclaimed (XAUTOCLAIM, which counts a new delivery)
    by any live consumer of that group, including after a crash. After MAX_DELIVERIES it goes
    to the dead-letter stream."""

    STREAM = "talentpath:events"
    DEAD = "talentpath:dead-letter"

    def __init__(self, url: str | None = None, client=None, retry_idle_ms: int = 30_000) -> None:
        if client is None:
            import redis

            client = redis.Redis.from_url(url, decode_responses=True)
        self.r = client
        self.retry_idle_ms = retry_idle_ms
        self.instance = f"{socket.gethostname()}:{os.getpid()}"
        self._subs: list[tuple[str, str, Handler]] = []

    def subscribe(self, topic: str, handler: Handler, consumer: str) -> None:
        """Register a handler for a topic and create the consumer's group on the Redis stream if it does not exist yet.
        """
        self._subs.append((topic, consumer, handler))
        try:
            self.r.xgroup_create(self.STREAM, consumer, id="$", mkstream=True)
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    def publish(self, event: Event) -> None:
        """Append the event to the Redis stream (trimmed to about 100,000 entries)."""
        self.r.xadd(self.STREAM, {"data": event.to_json()}, maxlen=100_000, approximate=True)

    def _handle(self, consumer: str, name: str, msg_id: str, fields: dict) -> None:
        handlers = [(t, h) for t, c, h in self._subs if c == consumer]
        try:
            ev = Event.from_json(fields["data"])
            for topic, h in handlers:
                if topic in (ev.topic, "*"):
                    h(ev)
            self.r.xack(self.STREAM, consumer, msg_id)
        except Exception as exc:
            log.exception("Handler %s failed on message %s", consumer, msg_id)
            pending = self.r.xpending_range(self.STREAM, consumer, min=msg_id, max=msg_id, count=1)
            if not pending or pending[0]["times_delivered"] >= MAX_DELIVERIES:
                self.r.xadd(self.DEAD, {"data": fields.get("data", ""), "consumer": consumer, "error": repr(exc)})
                self.r.xack(self.STREAM, consumer, msg_id)
            # otherwise it stays pending and is retried by poll_once after retry_idle_ms

    def poll_once(self, consumer: str, block_ms: int = 5000) -> int:
        """Retry due pending messages, then read new ones. Returns how many messages were handled."""
        name = f"{consumer}@{self.instance}"
        handled = 0
        claimed = self.r.xautoclaim(self.STREAM, consumer, name, min_idle_time=self.retry_idle_ms,
                                    start_id="0-0", count=20)
        for msg_id, fields in claimed[1]:
            if fields is None:  # trimmed from the stream meanwhile
                self.r.xack(self.STREAM, consumer, msg_id)
                continue
            self._handle(consumer, name, msg_id, fields)
            handled += 1
        resp = self.r.xreadgroup(consumer, name, {self.STREAM: ">"}, count=20, block=block_ms or None)
        for _, messages in resp or []:
            for msg_id, fields in messages:
                self._handle(consumer, name, msg_id, fields)
                handled += 1
        return handled

    def run_consumer(self, consumer: str, block_ms: int = 5000) -> None:  # pragma: no cover - endless loop
        """Keep reading and handling events for one consumer group; after a Redis restart or network error, wait briefly
        and continue.
        """
        while True:
            try:
                self.poll_once(consumer, block_ms)
            except Exception:  # Redis restart or network blip: back off, keep the worker alive
                log.exception("Consumer %s lost Redis; retrying", consumer)
                time.sleep(2)

    def dead_letters(self) -> list[dict]:
        """Return the events that failed MAX_DELIVERIES times, from the dead-letter stream."""
        return [f for _, f in self.r.xrange(self.DEAD)]
