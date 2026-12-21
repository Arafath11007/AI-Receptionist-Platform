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
from app.models.tenancy import ChannelConnection
from app.services.channels.base import OutboundMessage
from app.services.channels.email import send_smtp_email
from app.services.channels.whatsapp import WhatsAppAdapter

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
                select(Booking, Customer.consent_status, Customer.phone, Customer.email)
                .outerjoin(Customer, Booking.customer_id == Customer.id)
                .where(
                    Booking.status == "confirmed",
                    Booking.start_at > current_time,
                    Booking.start_at <= current_time + delta,
                    sent_col.is_(None),
                )
            )
        ).all()

        for row in rows:
            booking, consent_status, customer_phone = row[0], row[1], row[2]
            customer_email = row[3] if len(row) > 3 else None
            if consent_status == "opted_out":
                counts["skipped_opted_out"] += 1
                continue
            if customer_phone:
                conn = (
                    await db.execute(
                        select(ChannelConnection).where(
                            ChannelConnection.tenant_id == booking.tenant_id,
                            ChannelConnection.channel == "whatsapp",
                            ChannelConnection.is_enabled.is_(True),
                        )
                    )
                ).scalar_one_or_none()
                if conn is not None:
                    config = conn.config_json or {}
                    reminder_label = "24h" if count_key == "sent_24h" else "2h"
                    text = (
                        f"Reminder: your appointment is in {reminder_label} "
                        f"at {booking.start_at.isoformat()}."
                    )
                    try:
                        adapter_kwargs: dict[str, Any] = {
                            "app_secret": config.get("app_secret", ""),
                            "access_token": config.get("access_token", ""),
                            "phone_number_id": config.get("phone_number_id", ""),
                        }
                        if config.get("openwa_url"):
                            adapter_kwargs["openwa_url"] = config["openwa_url"]
                        adapter = WhatsAppAdapter(**adapter_kwargs)
                        await adapter.send_message(
                            OutboundMessage(
                                channel="whatsapp",
                                recipient_identifier=customer_phone,
                                content=text,
                                metadata=config,
                            )
                        )
                    except Exception:
                        logger.exception(
                            "Failed to send %s WhatsApp reminder for booking_id=%s",
                            reminder_label,
                            booking.id,
                        )
            if customer_email:
                email_conn = (
                    await db.execute(
                        select(ChannelConnection).where(
                            ChannelConnection.tenant_id == booking.tenant_id,
                            ChannelConnection.channel == "email",
                            ChannelConnection.is_enabled.is_(True),
                        )
                    )
                ).scalar_one_or_none()
                email_cfg = (email_conn.config_json or {}) if email_conn is not None else {}
                reminder_label = "24h" if count_key == "sent_24h" else "2h"
                try:
                    await send_smtp_email(
                        to_email=customer_email,
                        subject=f"Appointment Reminder ({reminder_label})",
                        body=(
                            f"Reminder: your appointment is in {reminder_label} "
                            f"at {booking.start_at.isoformat()}."
                        ),
                        smtp_host=email_cfg.get("smtp_host", "localhost"),
                        smtp_port=int(email_cfg.get("smtp_port", 1025)),
                        smtp_user=email_cfg.get("smtp_user") or None,
                        smtp_password=email_cfg.get("smtp_password") or None,
                        from_email=email_cfg.get("from_email", "noreply@aireceptionist.local"),
                    )
                except Exception:
                    logger.exception(
                        "Failed to send %s email reminder for booking_id=%s",
                        reminder_label,
                        booking.id,
                    )
            setattr(booking, attr_name, current_time)
            counts[count_key] += 1

    await db.commit()
    return counts
