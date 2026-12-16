import logging
import time

import redis.asyncio as aioredis

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_REVOCATION_PREFIX = "revoked_jti:"


def _get_redis_client() -> aioredis.Redis:
    settings = get_settings()
    return aioredis.from_url(settings.REDIS_URL, decode_responses=True)


async def revoke_token(jti: str, exp: int) -> None:
    """Store a revoked JWT ID in Redis until its expiration timestamp."""
    if not jti:
        return
    ttl = int(exp - time.time())
    if ttl <= 0:
        return

    client = _get_redis_client()
    try:
        await client.setex(f"{_REVOCATION_PREFIX}{jti}", ttl, "1")
    except Exception as exc:
        logger.warning("Redis unavailable during token revocation; failing open: %s", exc)
    finally:
        await client.aclose()


async def is_token_revoked(jti: str) -> bool:
    """Check whether a JWT ID has been revoked in Redis (fails open if unreachable)."""
    if not jti:
        return False

    client = _get_redis_client()
    try:
        exists = await client.exists(f"{_REVOCATION_PREFIX}{jti}")
        return bool(exists)
    except Exception as exc:
        logger.warning("Redis unavailable during revocation check; failing open: %s", exc)
        return False
    finally:
        await client.aclose()
