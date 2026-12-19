import redis

from app.core.config import settings

# One shared client (it manages its own connection pool).
# Short timeouts: if Redis is down we must fail fast, not hang the API.
redis_client = redis.Redis.from_url(
    settings.REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=1,
    socket_timeout=1
)
