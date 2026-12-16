import logging
from collections.abc import Callable, Coroutine
from typing import Any

import redis.asyncio as aioredis
from fastapi import HTTPException, Request, status

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_RATE_LIMIT_PREFIX = "rate_limit:"


def _get_redis_client() -> aioredis.Redis:
    settings = get_settings()
    return aioredis.from_url(settings.REDIS_URL, decode_responses=True)


def rate_limit_dependency(
    limit: int,
    window_seconds: int,
) -> Callable[[Request], Coroutine[Any, Any, None]]:
    """Return a FastAPI dependency that enforces a Redis-backed fixed-window rate limit."""

    async def _rate_limit(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        key = f"{_RATE_LIMIT_PREFIX}{request.url.path}:{client_ip}"
        client = _get_redis_client()
        try:
            count = await client.incr(key)
            if count == 1:
                await client.expire(key, window_seconds)
            if count > limit:
                ttl = await client.ttl(key)
                retry_after = max(1, int(ttl)) if ttl and ttl > 0 else window_seconds
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please try again later.",
                    headers={"Retry-After": str(retry_after)},
                )
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("Redis unavailable during rate limit check; failing open: %s", exc)
        finally:
            await client.aclose()

    return _rate_limit
