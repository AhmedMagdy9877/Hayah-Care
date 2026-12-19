import logging

from fastapi import Request
from redis.exceptions import RedisError

from app.core.exceptions import RateLimitExceededError
from app.core.redis import redis_client

logger = logging.getLogger(__name__)


def hit(key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    """
    Fixed-window counter. Returns (allowed, retry_after_seconds).

    SET NX EX creates the window once, INCR counts inside it, TTL tells us
    when it resets. The 3 commands run in one MULTI/EXEC => atomic.
    Fails OPEN if Redis is down (we prefer serving users over blocking all).
    """
    try:
        pipe = redis_client.pipeline()
        pipe.set(key, 0, ex=window_seconds, nx=True)
        pipe.incr(key)
        pipe.ttl(key)
        _, count, ttl = pipe.execute()

        # TTL < 0 means the key has NO expiry (should never happen, but if it
        # did the counter would block this client forever): heal it.
        if ttl < 0:
            redis_client.expire(key, window_seconds)
            ttl = window_seconds
    except RedisError:
        logger.warning("Redis unavailable: rate limit skipped for %s", key)
        return True, 0

    # never tell a client "retry after 0 seconds" (it would hammer us)
    return count <= limit, max(int(ttl), 1)


def enforce(key: str, limit: int, window_seconds: int) -> None:
    allowed, retry_after = hit(key, limit, window_seconds)

    if not allowed:
        raise RateLimitExceededError(retry_after)


def client_ip(request: Request) -> str:
    # Behind a reverse proxy run uvicorn with --proxy-headers
    # so request.client.host is the real client IP.
    return request.client.host if request.client else "unknown"


def ip_rate_limit(scope: str, limit: int, window_seconds: int):
    """Dependency factory:  Depends(ip_rate_limit('requests', 5, 3600))"""

    def dependency(request: Request) -> None:
        enforce(f"rl:{scope}:ip:{client_ip(request)}", limit, window_seconds)

    return dependency
