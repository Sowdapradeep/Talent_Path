"""Sliding-window limits on failed sign-ins and on the public account endpoints (per client address).

Counts live in this process, which is enough for the single-instance deployment; failures count,
successes do not, so ordinary use never meets a limit."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.errors import DomainError


class TooManyRequests(DomainError):
    status = 429
    code = "too_many_requests"


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _count(self, key: str, window: float, now: float) -> int:
        q = self._hits[key]
        while q and q[0] <= now - window:
            q.popleft()
        return len(q)

    def check(self, key: str, limit: int, window: float = 60.0) -> None:
        """Refuse when `key` already has `limit` hits in the window."""
        with self._lock:
            if self._count(key, window, time.monotonic()) >= limit:
                raise TooManyRequests("Too many attempts. Please wait a minute and try again.")

    def hit(self, key: str) -> None:
        with self._lock:
            self._hits[key].append(time.monotonic())


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def get_limiter(request: Request) -> RateLimiter:
    return request.app.state.limiter
