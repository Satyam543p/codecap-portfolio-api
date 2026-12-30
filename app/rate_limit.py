import time
from collections import defaultdict

from fastapi import HTTPException, Request, status

_buckets: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def check_rate_limit(
    bucket: str,
    request: Request,
    *,
    max_hits: int,
    window_sec: float = 60.0,
    detail: str = "Too many requests. Please wait a moment and try again.",
) -> None:
    ip = _client_ip(request)
    now = time.monotonic()
    recent = [t for t in _buckets[bucket][ip] if now - t < window_sec]
    if len(recent) >= max_hits:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
        )
    recent.append(now)
    _buckets[bucket][ip] = recent
