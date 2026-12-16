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
