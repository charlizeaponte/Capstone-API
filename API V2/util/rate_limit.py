import time
from collections import defaultdict, deque

from fastapi import Depends, Request

from util.errors import RateLimitError


class _SlidingWindowLimiter:
    """In-process sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._store: dict[str, deque[float]] = defaultdict(deque)

    async def check(self, request: Request) -> None:
        forwarded = request.headers.get("X-Forwarded-For")
        ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
        now = time.monotonic()
        cutoff = now - self.window_seconds

        bucket = self._store[ip]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise RateLimitError("Rate limit exceeded — slow down and retry")
        bucket.append(now)


def make_rate_limiter(max_requests: int, window_seconds: int = 60) -> Depends:
    limiter = _SlidingWindowLimiter(max_requests, window_seconds)

    async def _dependency(request: Request) -> None:
        await limiter.check(request)

    return Depends(_dependency)
