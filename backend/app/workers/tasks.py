"""Async Redis background worker tasks and job enqueueing."""

import json
import logging
from typing import Any

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)


async def enqueue_job(redis_url: str, queue_name: str, payload: dict[str, Any]) -> int:
    """Serialize payload as JSON and push it onto a Redis list via LPUSH."""
    client = aioredis.from_url(redis_url, decode_responses=True)
    try:
        serialized = json.dumps(payload)
        return await client.lpush(queue_name, serialized)
    finally:
        await client.aclose()


async def retry_pending_calendar_sync(booking_id: str, tenant_id: str) -> dict[str, str]:
    """Retry a pending calendar synchronization for a booking."""
    logger.info(
        "Retrying pending calendar sync for booking_id=%s tenant_id=%s",
        booking_id,
        tenant_id,
    )
    return {
        "status": "retried",
        "booking_id": booking_id,
        "tenant_id": tenant_id,
    }


async def process_inbound_webhook_job(channel: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Process an inbound webhook payload asynchronously for a given channel."""
    logger.info(
        "Processing inbound webhook job for channel=%s",
        channel,
    )
    return {
        "status": "processed",
        "channel": channel,
        "payload": payload,
    }
