"""Lightweight in-memory sliding-window rate limiter for auth endpoints."""

from collections import defaultdict, deque
import time
from typing import Deque, Dict

from fastapi import Request, status

from app.core.config import get_settings
from app.core.errors import AppError

_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def check_auth_rate_limit(request: Request) -> None:
    settings = get_settings()
    if settings.APP_ENV == "test":
        return
    client_host = request.client.host if request.client else "unknown"
    key = f"{client_host}:{request.url.path}"
    now = time.monotonic()
    window = 60.0
    q = _buckets[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= settings.AUTH_RATE_LIMIT_PER_MIN:
        raise AppError(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "RATE_LIMITED",
            "Too many requests. Please wait a minute and try again.",
        )
    q.append(now)


def reset_rate_limits() -> None:
    _buckets.clear()
