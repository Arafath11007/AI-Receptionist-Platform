from collections.abc import Iterable
from datetime import datetime
from typing import Any


def has_overlap(
    existing_bookings: Iterable[Any],
    start_at: datetime,
    end_at: datetime,
) -> bool:
    """Return True if [start_at, end_at) overlaps any active existing booking.

    Adjacent intervals (e.g. 10:00-11:00 and 11:00-12:00) do NOT overlap
    because the check uses strict inequality: start_a < end_b and start_b < end_a.
    """
    if start_at >= end_at:
        raise ValueError("start_at must be strictly before end_at")

    for booking in existing_bookings:
        if getattr(booking, "status", None) == "cancelled":
            continue

        if isinstance(booking, tuple):
            existing_start, existing_end = booking
        else:
            existing_start = booking.start_at
            existing_end = booking.end_at

        if existing_start < end_at and start_at < existing_end:
            return True

    return False


from dataclasses import dataclass
from datetime import date, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo


@dataclass(frozen=True, slots=True)
class TimeSlot:
    """An available bookable time slot in UTC."""

    start_at: datetime
    end_at: datetime


def _subtract_interval(
    windows: list[tuple[datetime, datetime]],
    cut_start: datetime,
    cut_end: datetime,
) -> list[tuple[datetime, datetime]]:
    result: list[tuple[datetime, datetime]] = []
    for win_start, win_end in windows:
        if cut_end <= win_start or cut_start >= win_end:
            result.append((win_start, win_end))
        else:
            if win_start < cut_start:
                result.append((win_start, cut_start))
            if cut_end < win_end:
                result.append((cut_end, win_end))
    return result


def generate_available_slots(
    resource: Any,
    service: Any,
    target_date: date,
    timezone: str,
    schedules: Iterable[Any],
    exceptions: Iterable[Any],
    existing_bookings: Iterable[Any],
    service_resource_override: Any | None = None,
) -> list[TimeSlot]:
    """Compute available booking slots for a resource+service on target_date."""
    tz = ZoneInfo(timezone or "UTC")
    weekday = target_date.weekday()

    duration_minutes = (
        getattr(service_resource_override, "duration_minutes_override", None)
        or getattr(service, "duration_minutes", 30)
    )
    buffer_before = getattr(service, "buffer_before_minutes", 0) or 0
    buffer_after = getattr(service, "buffer_after_minutes", 0) or 0
    step_minutes = getattr(service, "slot_step_minutes", None) or duration_minutes
    max_concurrent = getattr(resource, "max_concurrent_bookings", 1) or 1

    windows: list[tuple[datetime, datetime]] = []
    for sched in schedules:
        if getattr(sched, "day_of_week", None) != weekday:
            continue
        if not getattr(sched, "is_available", True):
            continue
        local_start = datetime.combine(target_date, sched.start_time, tzinfo=tz)
        local_end = datetime.combine(target_date, sched.end_time, tzinfo=tz)
        if local_start < local_end:
            windows.append((local_start.astimezone(dt_timezone.utc), local_end.astimezone(dt_timezone.utc)))

    for exc in exceptions:
        exc_start = exc.start_at.astimezone(dt_timezone.utc) if exc.start_at.tzinfo else exc.start_at.replace(tzinfo=dt_timezone.utc)
        exc_end = exc.end_at.astimezone(dt_timezone.utc) if exc.end_at.tzinfo else exc.end_at.replace(tzinfo=dt_timezone.utc)
        if exc_start >= exc_end:
            continue
        if getattr(exc, "is_available", False):
            windows.append((exc_start, exc_end))
        else:
            windows = _subtract_interval(windows, exc_start, exc_end)

    windows.sort(key=lambda w: w[0])
    active_bookings = [
        (
            b.start_at.astimezone(dt_timezone.utc) if b.start_at.tzinfo else b.start_at.replace(tzinfo=dt_timezone.utc),
            b.end_at.astimezone(dt_timezone.utc) if b.end_at.tzinfo else b.end_at.replace(tzinfo=dt_timezone.utc),
        )
        for b in existing_bookings
        if getattr(b, "status", None) != "cancelled"
    ]

    slots: list[TimeSlot] = []
    step_td = timedelta(minutes=step_minutes)
    before_td = timedelta(minutes=buffer_before)
    dur_td = timedelta(minutes=duration_minutes)
    total_td = before_td + dur_td + timedelta(minutes=buffer_after)

    for win_start, win_end in windows:
        cursor = win_start
        while cursor + total_td <= win_end:
            block_start = cursor
            block_end = cursor + total_td
            overlap_count = sum(1 for b_start, b_end in active_bookings if b_start < block_end and block_start < b_end)
            if overlap_count < max_concurrent:
                slots.append(TimeSlot(start_at=cursor + before_td, end_at=cursor + before_td + dur_td))
            cursor += step_td

    return slots
