"""AI conversational booking tools: availability checking and booking creation."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import (
    Booking,
    Resource,
    ResourceException,
    ResourceSchedule,
    Service,
    ServiceResource,
)
from app.models.tenancy import Tenant
from app.services.booking.engine import generate_available_slots, has_overlap

_AVAILABILITY_PATTERN = re.compile(
    r"\b(availab\w*|slots?|openings?|free\s+time|book\w*|appointment|schedule)\b",
    re.IGNORECASE,
)
_CONFIRM_BOOKING_PATTERN = re.compile(
    r"\b(confirm\s+booking|book\s+now|confirm\s+appointment|reserve\s+slot)\b",
    re.IGNORECASE,
)
_ISO_DATE_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_ISO_DATETIME_PATTERN = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?)\b"
)
_UUID_PATTERN = re.compile(
    r"\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b",
    re.IGNORECASE,
)


def parse_target_date(message: str, today: date | None = None) -> date | None:
    """Extract a target date from a user message (ISO date, today, or tomorrow)."""
    ref_today = today or datetime.now(UTC).date()
    iso_match = _ISO_DATE_PATTERN.search(message)
    if iso_match:
        try:
            return date.fromisoformat(iso_match.group(1))
        except ValueError:
            return None

    lower = message.lower()
    if "tomorrow" in lower:
        return ref_today + timedelta(days=1)
    if "today" in lower:
        return ref_today
    return None


def is_availability_intent(message: str) -> bool:
    """Return True if the user message is asking about booking availability or slots."""
    return bool(_AVAILABILITY_PATTERN.search(message))


def is_confirm_booking_intent(message: str) -> bool:
    """Return True if the user message explicitly confirms a booking."""
    return bool(_CONFIRM_BOOKING_PATTERN.search(message))


async def check_availability_tool(
    db: AsyncSession,
    tenant_id: UUID,
    target_date: date,
    max_slots: int = 10,
) -> list[dict[str, Any]]:
    """Fetch active services/resources/schedules and compute real available slots."""
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    ).scalar_one_or_none()
    tz_name = getattr(tenant, "timezone", None) or "UTC"

    services = (
        await db.execute(
            select(Service).where(
                Service.tenant_id == tenant_id,
                Service.is_active.is_(True),
            )
        )
    ).scalars().all()
    resources = (
        await db.execute(
            select(Resource).where(
                Resource.tenant_id == tenant_id,
                Resource.is_active.is_(True),
            )
        )
    ).scalars().all()

    if not services or not resources:
        return []

    day_start = datetime.combine(target_date, time.min) - timedelta(days=1)
    day_end = datetime.combine(target_date, time.max) + timedelta(days=1)

    all_slots: list[dict[str, Any]] = []
    for resource in resources:
        schedules = (
            await db.execute(
                select(ResourceSchedule).where(
                    ResourceSchedule.resource_id == resource.id,
                    ResourceSchedule.tenant_id == tenant_id,
                )
            )
        ).scalars().all()
        exceptions = (
            await db.execute(
                select(ResourceException).where(
                    ResourceException.resource_id == resource.id,
                    ResourceException.tenant_id == tenant_id,
                    ResourceException.end_at > day_start,
                    ResourceException.start_at < day_end,
                )
            )
        ).scalars().all()
        existing_bookings = (
            await db.execute(
                select(Booking).where(
                    Booking.resource_id == resource.id,
                    Booking.tenant_id == tenant_id,
                    Booking.end_at > day_start,
                    Booking.start_at < day_end,
                )
            )
        ).scalars().all()

        for service in services:
            sr_override = (
                await db.execute(
                    select(ServiceResource).where(
                        ServiceResource.service_id == service.id,
                        ServiceResource.resource_id == resource.id,
                        ServiceResource.tenant_id == tenant_id,
                    )
                )
            ).scalar_one_or_none()

            slots = generate_available_slots(
                resource=resource,
                service=service,
                target_date=target_date,
                timezone=tz_name,
                schedules=schedules,
                exceptions=exceptions,
                existing_bookings=existing_bookings,
                service_resource_override=sr_override,
            )
            for slot in slots:
                all_slots.append(
                    {
                        "service_id": str(service.id),
                        "service_name": service.name,
                        "resource_id": str(resource.id),
                        "resource_name": resource.name,
                        "start_at": slot.start_at.isoformat(),
                        "end_at": slot.end_at.isoformat(),
                    }
                )
                if len(all_slots) >= max_slots:
                    return all_slots

    return all_slots


async def create_booking_tool(
    db: AsyncSession,
    tenant_id: UUID,
    service_id: UUID,
    resource_id: UUID,
    start_at: datetime,
    end_at: datetime | None = None,
    customer_id: UUID | None = None,
) -> dict[str, Any]:
    """Create a confirmed Booking after checking for overlaps."""
    service = (
        await db.execute(
            select(Service).where(
                Service.id == service_id,
                Service.tenant_id == tenant_id,
                Service.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if service is None:
        return {"error": "service_not_found"}

    resource = (
        await db.execute(
            select(Resource).where(
                Resource.id == resource_id,
                Resource.tenant_id == tenant_id,
                Resource.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if resource is None:
        return {"error": "resource_not_found"}

    if start_at.tzinfo is None:
        start_at = start_at.replace(tzinfo=UTC)
    if end_at is None:
        end_at = start_at + timedelta(minutes=service.duration_minutes)
    elif end_at.tzinfo is None:
        end_at = end_at.replace(tzinfo=UTC)

    existing_bookings = (
        await db.execute(
            select(Booking).where(
                Booking.resource_id == resource_id,
                Booking.tenant_id == tenant_id,
                Booking.end_at > start_at,
                Booking.start_at < end_at,
            )
        )
    ).scalars().all()

    if has_overlap(existing_bookings, start_at, end_at):
        return {"error": "slot_unavailable"}

    booking = Booking(
        tenant_id=tenant_id,
        service_id=service_id,
        resource_id=resource_id,
        customer_id=customer_id,
        start_at=start_at,
        end_at=end_at,
        status="confirmed",
    )
    db.add(booking)
    await db.commit()
    await db.refresh(booking)

    return {
        "booking_id": str(booking.id),
        "status": booking.status,
        "service_id": str(booking.service_id),
        "resource_id": str(booking.resource_id),
        "start_at": booking.start_at.isoformat(),
        "end_at": booking.end_at.isoformat(),
    }


def extract_booking_params(message: str) -> dict[str, Any] | None:
    """Extract service_id, resource_id, and start_at from an explicit confirmation message."""
    uuids = _UUID_PATTERN.findall(message)
    dt_match = _ISO_DATETIME_PATTERN.search(message)
    if len(uuids) < 2 or dt_match is None:
        return None
    try:
        start_at = datetime.fromisoformat(dt_match.group(1).replace("Z", "+00:00"))
        return {
            "service_id": UUID(uuids[0]),
            "resource_id": UUID(uuids[1]),
            "start_at": start_at,
        }
    except ValueError:
        return None
