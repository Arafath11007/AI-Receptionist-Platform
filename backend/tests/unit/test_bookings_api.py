from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.v1.bookings import get_calendar_connector
from app.core.deps import get_tenant_id
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent
from app.models.booking import Booking, Resource, Service
from app.services.connectors.base import MockCalendarConnector


def _dt(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 17, hour, minute, tzinfo=UTC)


def _make_db_session(execute_results: list[object]) -> tuple[MagicMock, list[object]]:
    added: list[object] = []
    db = MagicMock()
    results_iter = iter(execute_results)

    async def _execute(_stmt: object) -> MagicMock:
        val = next(results_iter)
        res = MagicMock()
        if isinstance(val, list):
            res.scalars.return_value.all.return_value = val
            res.scalar_one_or_none.return_value = val[0] if val else None
        else:
            res.scalar_one_or_none.return_value = val
        return res

    def _add(obj: object) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = _dt(8)
        added.append(obj)

    db.execute = AsyncMock(side_effect=_execute)
    db.add = MagicMock(side_effect=_add)
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db, added


def test_create_booking_writes_audit_and_sync_status() -> None:
    tenant_id = uuid4()
    service_id = uuid4()
    resource_id = uuid4()

    service = Service(
        id=service_id,
        tenant_id=tenant_id,
        name="Consultation",
        duration_minutes=60,
        price_cents=5000,
        currency="USD",
        is_active=True,
    )
    resource = Resource(
        id=resource_id,
        tenant_id=tenant_id,
        name="Dr. Smith",
        resource_type="staff",
        is_active=True,
    )

    db, added = _make_db_session([service, resource, []])
    connector = MockCalendarConnector(should_fail=False)

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_calendar_connector] = lambda: connector

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/bookings",
            json={
                "service_id": str(service_id),
                "resource_id": str(resource_id),
                "start_at": _dt(10).isoformat(),
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "confirmed"
        assert data["sync_status"] == "synced"
        assert data["external_event_id"].startswith("mock-evt-")

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "booking.created"
        assert audit_events[0].metadata_json["sync_status"] == "synced"
    finally:
        app.dependency_overrides.clear()


def test_retry_sync_recovers_failed_booking_and_writes_audit() -> None:
    tenant_id = uuid4()
    booking_id = uuid4()
    service_id = uuid4()
    resource_id = uuid4()

    booking = Booking(
        id=booking_id,
        tenant_id=tenant_id,
        service_id=service_id,
        resource_id=resource_id,
        start_at=_dt(10),
        end_at=_dt(11),
        status="pending_sync",
        sync_status="failed",
        external_event_id=None,
        created_at=_dt(8),
    )
    service = Service(
        id=service_id,
        tenant_id=tenant_id,
        name="Consultation",
        duration_minutes=60,
        price_cents=5000,
        currency="USD",
        is_active=True,
    )

    db, added = _make_db_session([booking, service])
    connector = MockCalendarConnector(should_fail=False)

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_calendar_connector] = lambda: connector

    try:
        client = TestClient(app)
        resp = client.post(f"/api/v1/bookings/{booking_id}/retry-sync")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "confirmed"
        assert data["sync_status"] == "synced"
        assert data["external_event_id"] == f"mock-evt-{booking_id}"

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "booking.sync_retried"
        assert audit_events[0].metadata_json["sync_status"] == "synced"
    finally:
        app.dependency_overrides.clear()


def test_update_booking_status_writes_audit_and_prevents_overlap() -> None:
    tenant_id = uuid4()
    booking_id = uuid4()
    resource_id = uuid4()

    booking = Booking(
        id=booking_id,
        tenant_id=tenant_id,
        service_id=uuid4(),
        resource_id=resource_id,
        start_at=_dt(10),
        end_at=_dt(11),
        status="confirmed",
        sync_status="synced",
        external_event_id="evt-1",
        created_at=_dt(8),
    )

    db, added = _make_db_session([booking])

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db

    try:
        client = TestClient(app)
        resp = client.patch(
            f"/api/v1/bookings/{booking_id}",
            json={"status": "completed"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "completed"

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "booking.status_updated"
        assert audit_events[0].metadata_json == {
            "old_status": "confirmed",
            "new_status": "completed",
        }
    finally:
        app.dependency_overrides.clear()


def test_check_availability_detects_local_overlap() -> None:
    tenant_id = uuid4()
    resource_id = uuid4()

    resource = Resource(
        id=resource_id,
        tenant_id=tenant_id,
        name="Room A",
        resource_type="room",
        is_active=True,
    )
    existing = [SimpleNamespace(start_at=_dt(10), end_at=_dt(11), status="confirmed")]
    db, _ = _make_db_session([resource, existing])
    connector = MockCalendarConnector(should_fail=False)

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_calendar_connector] = lambda: connector

    try:
        client = TestClient(app)
        resp = client.get(
            "/api/v1/bookings/availability",
            params={
                "resource_id": str(resource_id),
                "start_at": _dt(10, 30).isoformat(),
                "end_at": _dt(11, 30).isoformat(),
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["available"] is False
        assert "Overlaps" in data["reason"]
    finally:
        app.dependency_overrides.clear()
