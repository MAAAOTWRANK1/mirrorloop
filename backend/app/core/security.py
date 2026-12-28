"""Lightweight sliding-window rate limiter and optional API-key guard."""

from __future__ import annotations

import secrets
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int = 120, window_sec: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, client_key: str) -> tuple[bool, int]:
        now = time.monotonic()
        bucket = self._hits[client_key]
        cutoff = now - self.window_sec
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_sec - (now - bucket[0])))
            return False, retry_after
        bucket.append(now)
        return True, 0


def api_key_valid(request: Request, expected_key: str) -> bool:
    if not expected_key:
        return True
    provided = request.headers.get("X-API-Key", "")
    return secrets.compare_digest(provided, expected_key)


def rate_limit_response(retry_after: int) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        headers={"Retry-After": str(retry_after)},
        content={
            "detail": "Rate limit exceeded. Please slow down.",
            "retry_after_sec": retry_after,
        },
    )
