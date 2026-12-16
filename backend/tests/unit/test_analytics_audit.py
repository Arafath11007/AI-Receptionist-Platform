from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.core.deps import get_current_user, get_tenant_id
from app.db.session import get_db
from app.main import app


def _make_user(*, tenant_id: UUID, role: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=tenant_id,
        email=f"{role}@example.com",
        full_name=f"Test {role}",
        role=role,
        is_active=True,
    )


def test_analytics_summary_response_schema() -> None:
    tenant_id = uuid4()
    mock_db = AsyncMock()
    # Order of db.scalar calls in get_analytics_summary:
    # total_conversations, escalation_count, escalated_conversations,
    # confirmed_bookings, pending_sync_bookings
    mock_db.scalar.side_effect = [10, 2, 2, 5, 1]

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: mock_db
    try:
        client = TestClient(app)
        resp = client.get("/api/v1/analytics/summary")
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data == {
        "total_conversations": 10,
        "ai_resolution_rate": 0.8,
        "escalation_count": 2,
        "confirmed_bookings": 5,
        "pending_sync_bookings": 1,
    }


def test_audit_events_rbac_rejects_staff_and_allows_owner_admin() -> None:
    tenant_id = uuid4()
    now = datetime.now(UTC)
    event = SimpleNamespace(
        id=uuid4(),
        tenant_id=tenant_id,
        actor_user_id=uuid4(),
        action="booking.created",
        resource_type="booking",
        resource_id=str(uuid4()),
        metadata_json={"source": "ai"},
        created_at=now,
    )

    # 1. Staff role must be rejected with 403
    staff_user = _make_user(tenant_id=tenant_id, role="staff")
    mock_db = AsyncMock()
    app.dependency_overrides[get_current_user] = lambda: staff_user
    app.dependency_overrides[get_db] = lambda: mock_db
    try:
        client = TestClient(app)
        resp_staff = client.get("/api/v1/audit-events")
    finally:
        app.dependency_overrides.clear()

    assert resp_staff.status_code == 403
    assert resp_staff.json()["error"]["code"] == "FORBIDDEN"

    # 2. Owner and Admin roles must be allowed with 200
    for role in ("owner", "admin"):
        user = _make_user(tenant_id=tenant_id, role=role)
        mock_db = AsyncMock()
        mock_db.scalar.return_value = 1
        scalars_result = SimpleNamespace(all=lambda: [event])
        mock_db.execute.return_value = SimpleNamespace(scalars=lambda sr=scalars_result: sr)

        app.dependency_overrides[get_current_user] = lambda u=user: u
        app.dependency_overrides[get_db] = lambda db=mock_db: db
        try:
            client = TestClient(app)
            resp = client.get("/api/v1/audit-events?limit=10&offset=0")
        finally:
            app.dependency_overrides.clear()

        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1
        assert body["limit"] == 10
        assert body["offset"] == 0
        assert len(body["items"]) == 1
        assert body["items"][0]["action"] == "booking.created"


def test_customer_export_tenant_isolation() -> None:
    tenant_a = uuid4()
    customer_id = uuid4()
    now = datetime.now(UTC)

    # Case 1: Customer belongs to another tenant (not found for tenant_a)
    mock_db_not_found = AsyncMock()
    mock_db_not_found.execute.return_value = SimpleNamespace(scalar_one_or_none=lambda: None)

    app.dependency_overrides[get_tenant_id] = lambda: tenant_a
    app.dependency_overrides[get_db] = lambda: mock_db_not_found
    try:
        client = TestClient(app)
        resp_404 = client.get(f"/api/v1/customers/{customer_id}/export")
    finally:
        app.dependency_overrides.clear()

    assert resp_404.status_code == 404
    assert resp_404.json()["error"]["code"] == "CUSTOMER_NOT_FOUND"

    # Case 2: Customer belongs to tenant_a -> returns profile, conversations, bookings
    customer = SimpleNamespace(
        id=customer_id,
        tenant_id=tenant_a,
        full_name="Jane Doe",
        phone="+15550100",
        email="jane@example.com",
        external_ids_json={"whatsapp": "15550100"},
        consent_status="granted",
        created_at=now,
    )
    conversation = SimpleNamespace(
        id=uuid4(),
        channel="whatsapp",
        status="open",
        ai_paused=False,
        last_message_at=now,
        created_at=now,
    )
    booking = SimpleNamespace(
        id=uuid4(),
        service_id=uuid4(),
        resource_id=uuid4(),
        start_at=now,
        end_at=now,
        status="confirmed",
        notes="Initial consultation",
        created_at=now,
    )

    mock_db_found = AsyncMock()
    mock_db_found.execute.side_effect = [
        SimpleNamespace(scalar_one_or_none=lambda: customer),
        SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [conversation])),
        SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [booking])),
    ]

    app.dependency_overrides[get_tenant_id] = lambda: tenant_a
    app.dependency_overrides[get_db] = lambda: mock_db_found
    try:
        client = TestClient(app)
        resp_200 = client.get(f"/api/v1/customers/{customer_id}/export")
    finally:
        app.dependency_overrides.clear()

    assert resp_200.status_code == 200
    export_data = resp_200.json()
    assert export_data["customer"]["id"] == str(customer_id)
    assert export_data["customer"]["tenant_id"] == str(tenant_a)
    assert len(export_data["conversations"]) == 1
    assert len(export_data["bookings"]) == 1
