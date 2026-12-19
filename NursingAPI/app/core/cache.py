import json
import logging
from typing import Any

from redis.exceptions import RedisError

from app.core.config import settings
from app.core.redis import redis_client

logger = logging.getLogger(__name__)

# Cache is an optimisation, never a dependency:
# every function fails OPEN (cache miss / no-op) if Redis is unavailable.


def get_json(key: str) -> Any | None:
    try:
        raw = redis_client.get(key)
    except RedisError:
        logger.warning("Redis unavailable (get %s)", key)
        return None

    return json.loads(raw) if raw is not None else None


def set_json(key: str, value: Any, ttl: int | None = None) -> None:
    try:
        redis_client.set(
            key,
            json.dumps(value, ensure_ascii=False),
            ex=ttl or settings.CACHE_TTL_SECONDS
        )
    except RedisError:
        logger.warning("Redis unavailable (set %s)", key)


def delete(*keys: str) -> None:
    try:
        redis_client.delete(*keys)
    except RedisError:
        logger.warning("Redis unavailable (delete %s)", keys)
