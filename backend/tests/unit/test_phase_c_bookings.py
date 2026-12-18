from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.v1.bookings import get_calendar_connector
from app.core.deps import get_tenant_id
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent
from app.models.booking import Booking, Resource, Service, WaitlistEntry
from app.services.connectors.base import MockCalendarConnector


def _dt(day: int, hour: int) -> datetime:
    return datetime(2026, 12, day, hour, 0, tzinfo=UTC)


def _make_db_session(execute_results: list[object]) -> tuple[AsyncMock, list[object]]:
    db = AsyncMock()
    added: list[object] = []
    deleted: list[object] = []

    def _add(obj: object) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(UTC)
        added.append(obj)

    async def _delete(obj: object) -> None:
        deleted.append(obj)

    async def _refresh(obj: object) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(UTC)

    db.add = MagicMock(side_effect=_add)
    db.delete = AsyncMock(side_effect=_delete)
    db.commit = AsyncMock()
    db.refresh = AsyncMock(side_effect=_refresh)

    results_iter = iter(execute_results)

    async def _execute(_stmt: object) -> MagicMock:
        value = next(results_iter)
        res = MagicMock()
        if isinstance(value, list):
            scalars = MagicMock()
            scalars.all.return_value = value
            res.scalars.return_value = scalars
        else:
            res.scalar_one_or_none.return_value = value
        return res

    db.execute = AsyncMock(side_effect=_execute)
    return db, added


def test_group_capacity_allows_up_to_max_concurrent_bookings() -> None:
    """Resource with max_concurrent_bookings=2 allows 2 overlapping bookings, rejects 3rd."""
    tenant_id = uuid4()
    service_id = uuid4()
    resource_id = uuid4()
    customer_id = uuid4()

    service = Service(
        id=service_id,
        tenant_id=tenant_id,
        name="Group Yoga",
        duration_minutes=60,
        price_cents=2500,
        currency="USD",
        is_active=True,
    )
    resource = Resource(
        id=resource_id,
        tenant_id=tenant_id,
        name="Studio A",
        resource_type="room",
        max_concurrent_bookings=2,
        is_active=True,
    )
    existing_one = Booking(
        id=uuid4(),
        tenant_id=tenant_id,
        customer_id=uuid4(),
        service_id=service_id,
        resource_id=resource_id,
        start_at=_dt(20, 10),
        end_at=_dt(20, 11),
        status="confirmed",
        sync_status="synced",
    )
    existing_two = Booking(
        id=uuid4(),
        tenant_id=tenant_id,
        customer_id=uuid4(),
        service_id=service_id,
        resource_id=resource_id,
        start_at=_dt(20, 10),
        end_at=_dt(20, 11),
        status="confirmed",
        sync_status="synced",
    )

    connector = MockCalendarConnector(should_fail=False)
    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_calendar_connector] = lambda: connector

    try:
        # 1st overlap (total=2) -> allowed
        db_ok, _ = _make_db_session([service, resource, [existing_one]])
        app.dependency_overrides[get_db] = lambda: db_ok
        client = TestClient(app)
        resp_ok = client.post(
            "/api/v1/bookings",
            json={
                "service_id": str(service_id),
                "resource_id": str(resource_id),
                "customer_id": str(customer_id),
                "start_at": _dt(20, 10).isoformat(),
            },
        )
        assert resp_ok.status_code == 201

        # 2nd overlap (already 2 active) -> 409 BOOKING_OVERLAP
        db_full, _ = _make_db_session([service, resource, [existing_one, existing_two]])
        app.dependency_overrides[get_db] = lambda: db_full
        resp_full = client.post(
            "/api/v1/bookings",
            json={
                "service_id": str(service_id),
                "resource_id": str(resource_id),
                "customer_id": str(customer_id),
                "start_at": _dt(20, 10).isoformat(),
            },
        )
        assert resp_full.status_code == 409
        assert resp_full.json()["error"]["code"] == "BOOKING_OVERLAP"
    finally:
        app.dependency_overrides.clear()


def test_create_recurring_bookings_series() -> None:
    """POST /api/v1/bookings/recurring creates N bookings with shared recurrence_group_id."""
    tenant_id = uuid4()
    service_id = uuid4()
    resource_id = uuid4()
    customer_id = uuid4()

    service = Service(
        id=service_id,
        tenant_id=tenant_id,
        name="Weekly Therapy",
        duration_minutes=60,
        price_cents=10000,
        currency="USD",
        is_active=True,
    )
    resource = Resource(
        id=resource_id,
        tenant_id=tenant_id,
        name="Dr. Lee",
        resource_type="staff",
        max_concurrent_bookings=1,
        is_active=True,
    )

    db, added = _make_db_session([service, resource, []])
    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/bookings/recurring",
            json={
                "service_id": str(service_id),
                "resource_id": str(resource_id),
                "customer_id": str(customer_id),
                "start_at": _dt(1, 9).isoformat(),
                "frequency": "weekly",
                "occurrences": 3,
                "notes": "Weekly session",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert len(data) == 3

        group_ids = {item["recurrence_group_id"] for item in data}
        assert len(group_ids) == 1
        assert all(item["recurrence_rule"] == "weekly" for item in data)

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "booking.recurring_created"
        assert audit_events[0].metadata_json["occurrences"] == 3
    finally:
        app.dependency_overrides.clear()


def test_waitlist_crud() -> None:
    """Waitlist POST, GET, and DELETE endpoints work for tenant-scoped entries."""
    tenant_id = uuid4()
    service_id = uuid4()
    entry_id = uuid4()

    existing_entry = WaitlistEntry(
        id=entry_id,
        tenant_id=tenant_id,
        customer_name="Jane Doe",
        customer_email="jane@example.com",
        service_id=service_id,
        preferred_date=date(2026, 12, 22),
        status="waiting",
        created_at=datetime.now(UTC),
    )

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id

    try:
        # POST
        db_post, added = _make_db_session([])
        app.dependency_overrides[get_db] = lambda: db_post
        client = TestClient(app)
        resp_post = client.post(
            "/api/v1/bookings/waitlist",
            json={
                "customer_name": "Jane Doe",
                "customer_email": "Jane@Example.com",
                "service_id": str(service_id),
                "preferred_date": "2026-12-22",
            },
        )
        assert resp_post.status_code == 201
        assert resp_post.json()["customer_email"] == "jane@example.com"
        assert resp_post.json()["status"] == "waiting"
        assert any(isinstance(obj, WaitlistEntry) for obj in added)

        # GET
        db_get, _ = _make_db_session([[existing_entry]])
        app.dependency_overrides[get_db] = lambda: db_get
        resp_get = client.get("/api/v1/bookings/waitlist")
        assert resp_get.status_code == 200
        assert len(resp_get.json()) == 1
        assert resp_get.json()[0]["id"] == str(entry_id)

        # DELETE
        db_del, _ = _make_db_session([existing_entry])
        app.dependency_overrides[get_db] = lambda: db_del
        resp_del = client.delete(f"/api/v1/bookings/waitlist/{entry_id}")
        assert resp_del.status_code == 204
    finally:
        app.dependency_overrides.clear()
