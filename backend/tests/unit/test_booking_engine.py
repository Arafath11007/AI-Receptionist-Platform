from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.booking.engine import has_overlap
from app.services.connectors.base import ConnectorError, MockCalendarConnector


def _dt(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 16, hour, minute, tzinfo=UTC)


def test_has_overlap_allows_adjacent_slots() -> None:
    existing = [
        (_dt(10), _dt(11)),
        SimpleNamespace(start_at=_dt(13), end_at=_dt(14), status="confirmed"),
    ]
    assert has_overlap(existing, _dt(9), _dt(10)) is False
    assert has_overlap(existing, _dt(11), _dt(12)) is False
    assert has_overlap(existing, _dt(12), _dt(13)) is False
    assert has_overlap(existing, _dt(14), _dt(15)) is False


def test_has_overlap_rejects_overlapping_slots() -> None:
    existing = [
        SimpleNamespace(start_at=_dt(10), end_at=_dt(11), status="confirmed"),
    ]
    # Exact match
    assert has_overlap(existing, _dt(10), _dt(11)) is True
    # Partial overlap on left
    assert has_overlap(existing, _dt(9, 30), _dt(10, 30)) is True
    # Partial overlap on right
    assert has_overlap(existing, _dt(10, 30), _dt(11, 30)) is True
    # Contained inside existing
    assert has_overlap(existing, _dt(10, 15), _dt(10, 45)) is True
    # Enclosing existing
    assert has_overlap(existing, _dt(9), _dt(12)) is True


def test_has_overlap_ignores_cancelled_bookings() -> None:
    existing = [
        SimpleNamespace(start_at=_dt(10), end_at=_dt(11), status="cancelled"),
    ]
    assert has_overlap(existing, _dt(10), _dt(11)) is False


def test_has_overlap_invalid_range_raises() -> None:
    with pytest.raises(ValueError, match="start_at must be strictly before end_at"):
        has_overlap([], _dt(11), _dt(10))


@pytest.mark.asyncio
async def test_mock_calendar_connector_success() -> None:
    connector = MockCalendarConnector(should_fail=False)
    booking_id = uuid4()
    resource_id = uuid4()

    available = await connector.check_availability(resource_id, _dt(10), _dt(11))
    assert available is True

    event_id = await connector.create_event(
        booking_id=booking_id,
        resource_id=resource_id,
        start_at=_dt(10),
        end_at=_dt(11),
        summary="Consultation",
    )
    assert event_id == f"mock-evt-{booking_id}"
    assert connector.events[event_id]["status"] == "confirmed"

    await connector.cancel_event(event_id)
    assert connector.events[event_id]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_mock_calendar_connector_failure_fallback() -> None:
    connector = MockCalendarConnector(should_fail=True)
    booking_id = uuid4()
    resource_id = uuid4()

    with pytest.raises(ConnectorError):
        await connector.check_availability(resource_id, _dt(10), _dt(11))

    booking_status = "confirmed"
    external_event_id = None
    try:
        external_event_id = await connector.create_event(
            booking_id=booking_id,
            resource_id=resource_id,
            start_at=_dt(10),
            end_at=_dt(11),
            summary="Consultation",
        )
    except ConnectorError:
        booking_status = "pending_sync"

    assert external_event_id is None
    assert booking_status == "pending_sync"
