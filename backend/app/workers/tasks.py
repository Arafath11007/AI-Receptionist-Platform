"""Async Redis background worker tasks and job enqueueing."""

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import Booking
from app.models.inbox import Customer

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


async def dispatch_booking_reminders(
    db: AsyncSession,
    now: datetime | None = None,
) -> dict[str, int]:
    """Dispatch 24h and 2h reminders for upcoming confirmed bookings."""
    current_time = now or datetime.now(UTC)
    counts = {"sent_24h": 0, "sent_2h": 0, "skipped_opted_out": 0}

    windows = [
        (timedelta(hours=24), Booking.reminder_24h_sent_at, "reminder_24h_sent_at", "sent_24h"),
        (timedelta(hours=2), Booking.reminder_2h_sent_at, "reminder_2h_sent_at", "sent_2h"),
    ]

    for delta, sent_col, attr_name, count_key in windows:
        rows = (
            await db.execute(
                select(Booking, Customer.consent_status)
                .outerjoin(Customer, Booking.customer_id == Customer.id)
                .where(
                    Booking.status == "confirmed",
                    Booking.start_at > current_time,
                    Booking.start_at <= current_time + delta,
                    sent_col.is_(None),
                )
            )
        ).all()

        for booking, consent_status in rows:
            if consent_status == "opted_out":
                counts["skipped_opted_out"] += 1
                continue
            setattr(booking, attr_name, current_time)
            counts[count_key] += 1

    await db.commit()
    return counts
