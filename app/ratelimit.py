"""In-memory per-IP rate limiter for live diagnose calls."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from . import config


class RateLimiter:
    def __init__(self, max_per_hour: int | None = None) -> None:
        self.max_per_hour = max_per_hour if max_per_hour is not None else config.RATE_LIMIT_PER_HOUR
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, ip: str) -> bool:
        now = time.monotonic()
        window = 3600.0
        q = self._hits[ip]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= self.max_per_hour:
            return False
        q.append(now)
        return True
