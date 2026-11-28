from collections import deque
from collections.abc import Callable
from http import HTTPStatus
from math import ceil
from time import monotonic

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import error_response

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
UNLIMITED_PATHS = "/api/auth/"


class WriteLimiter:
    def __init__(self, limit: int, window_seconds: float, now: Callable[[], float] = monotonic) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self.now = now
        self.recent: dict[str, deque[float]] = {}

    def seconds_to_wait(self, user_id: str) -> int:
        if self.limit <= 0:
            return 0
        now = self.now()
        recent = self.recent.setdefault(user_id, deque())
        while recent and recent[0] <= now - self.window_seconds:
            recent.popleft()
        if len(recent) >= self.limit:
            return max(1, ceil(recent[0] + self.window_seconds - now))
        recent.append(now)
        return 0


def limited_user_id(scope: Scope) -> str | None:
    if scope["type"] != "http" or scope["method"] not in WRITE_METHODS or scope["path"].startswith(UNLIMITED_PATHS):
        return None
    return (scope.get("session") or {}).get("user_id")


class WriteLimit:
    def __init__(self, app: ASGIApp, limiter: WriteLimiter) -> None:
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        user_id = limited_user_id(scope)
        wait = self.limiter.seconds_to_wait(user_id) if user_id else 0
        if not wait:
            await self.app(scope, receive, send)
            return
        scope.setdefault("state", {})["error_code"] = "rate_limited"
        response = error_response(
            HTTPStatus.TOO_MANY_REQUESTS,
            "rate_limited",
            f"Too many changes in a short time. Wait {wait}s and try again",
            headers={"Retry-After": str(wait)},
        )
        await response(scope, receive, send)
