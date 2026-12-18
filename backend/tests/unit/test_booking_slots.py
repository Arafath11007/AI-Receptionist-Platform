from datetime import date, datetime, time, timezone
from types import SimpleNamespace

from app.services.booking.engine import generate_available_slots


def test_generate_available_slots_basic_and_overlap() -> None:
    resource = SimpleNamespace(max_concurrent_bookings=1)
    service = SimpleNamespace(
        duration_minutes=30,
        buffer_before_minutes=0,
        buffer_after_minutes=0,
        slot_step_minutes=30,
    )
    target = date(2026, 12, 21)  # Monday
    schedules = [
        SimpleNamespace(
            day_of_week=0,
            start_time=time(9, 0),
            end_time=time(11, 0),
            is_available=True,
        )
    ]
    existing = [
        SimpleNamespace(
            start_at=datetime(2026, 12, 21, 9, 30, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc),
            status="confirmed",
        )
    ]

    slots = generate_available_slots(
        resource=resource,
        service=service,
        target_date=target,
        timezone="UTC",
        schedules=schedules,
        exceptions=[],
        existing_bookings=existing,
    )
    assert [(s.start_at.hour, s.start_at.minute) for s in slots] == [(9, 0), (10, 0), (10, 30)]


def test_generate_available_slots_with_exception_and_buffers() -> None:
    resource = SimpleNamespace(max_concurrent_bookings=1)
    service = SimpleNamespace(
        duration_minutes=30,
        buffer_before_minutes=0,
        buffer_after_minutes=15,
        slot_step_minutes=45,
    )
    target = date(2026, 12, 21)  # Monday
    schedules = [
        SimpleNamespace(
            day_of_week=0,
            start_time=time(9, 0),
            end_time=time(12, 0),
            is_available=True,
        )
    ]
    exceptions = [
        SimpleNamespace(
            start_at=datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 21, 11, 0, tzinfo=timezone.utc),
            is_available=False,
        )
    ]

    slots = generate_available_slots(
        resource=resource,
        service=service,
        target_date=target,
        timezone="UTC",
        schedules=schedules,
        exceptions=exceptions,
        existing_bookings=[],
    )
    assert [(s.start_at.hour, s.start_at.minute) for s in slots] == [(9, 0), (11, 0)]
