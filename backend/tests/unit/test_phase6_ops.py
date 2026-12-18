from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.core.deps import get_current_user, get_tenant_id
from app.db.session import get_db
from app.main import app


def _make_user(*, tenant_id: UUID | None = None, role: str = "owner") -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=tenant_id or uuid4(),
        email=f"{role}@example.com",
        full_name=f"Test {role}",
        role=role,
        is_active=True,
    )


def test_usage_metering_endpoint() -> None:
    tenant_id = uuid4()
    mock_db = AsyncMock()
    # Order: conversations, messages, ai_messages, bookings, escalations, knowledge_sources
    mock_db.scalar.side_effect = [12, 48, 24, 6, 2, 3]

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: mock_db
    try:
        client = TestClient(app)
        resp = client.get("/api/v1/analytics/usage")
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json() == {
        "tenant_id": str(tenant_id),
        "conversations_count": 12,
        "messages_count": 48,
        "ai_messages_count": 24,
        "bookings_count": 6,
        "escalations_count": 2,
        "knowledge_items_count": 3,
    }


def test_analytics_export_rbac_and_payload() -> None:
    tenant_id = uuid4()
    staff = _make_user(tenant_id=tenant_id, role="staff")
    app.dependency_overrides[get_current_user] = lambda: staff
    app.dependency_overrides[get_db] = lambda: AsyncMock()
    try:
        client = TestClient(app)
        resp_staff = client.get("/api/v1/analytics/export")
    finally:
        app.dependency_overrides.clear()
    assert resp_staff.status_code == 403

    owner = _make_user(tenant_id=tenant_id, role="owner")
    mock_db = AsyncMock()
    # 5 calls for summary + 6 calls for usage
    mock_db.scalar.side_effect = [10, 2, 2, 5, 1, 10, 30, 15, 5, 2, 4]
    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: mock_db
    try:
        client = TestClient(app)
        resp_owner = client.get("/api/v1/analytics/export")
    finally:
        app.dependency_overrides.clear()

    assert resp_owner.status_code == 200
    body = resp_owner.json()
    assert body["tenant_id"] == str(tenant_id)
    assert body["summary"]["total_conversations"] == 10
    assert body["usage"]["messages_count"] == 30
    assert "exported_at" in body


def test_audit_events_with_filters() -> None:
    tenant_id = uuid4()
    owner = _make_user(tenant_id=tenant_id, role="owner")
    mock_db = AsyncMock()
    mock_db.scalar.return_value = 0
    scalars_result = SimpleNamespace(all=lambda: [])
    mock_db.execute.return_value = SimpleNamespace(scalars=lambda: scalars_result)

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: mock_db
    try:
        client = TestClient(app)
        resp = client.get(
            "/api/v1/audit-events?action=booking.created&resource_type=booking"
        )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json()["total"] == 0


def test_admin_update_tenant_rbac_and_success() -> None:
    target_tenant_id = uuid4()

    # Non-super_admin rejected
    owner = _make_user(role="owner")
    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: AsyncMock()
    try:
        client = TestClient(app)
        resp_forbidden = client.patch(
            f"/api/v1/admin/tenants/{target_tenant_id}",
            json={"status": "suspended"},
        )
    finally:
        app.dependency_overrides.clear()
    assert resp_forbidden.status_code == 403

    # Super admin 404 when tenant not found
    super_admin = _make_user(role="super_admin")
    mock_db_missing = AsyncMock()
    mock_db_missing.execute.return_value = SimpleNamespace(scalar_one_or_none=lambda: None)
    app.dependency_overrides[get_current_user] = lambda: super_admin
    app.dependency_overrides[get_db] = lambda: mock_db_missing
    try:
        client = TestClient(app)
        resp_404 = client.patch(
            f"/api/v1/admin/tenants/{target_tenant_id}",
            json={"status": "suspended"},
        )
    finally:
        app.dependency_overrides.clear()
    assert resp_404.status_code == 404
    assert resp_404.json()["error"]["code"] == "TENANT_NOT_FOUND"

    # Super admin 200 on update
    tenant = SimpleNamespace(
        id=target_tenant_id,
        name="Acme Clinic",
        slug="acme-clinic",
        plan="starter",
        status="active",
        created_at=datetime.now(UTC),
    )
    mock_db = AsyncMock()
    mock_db.execute.return_value = SimpleNamespace(scalar_one_or_none=lambda: tenant)
    app.dependency_overrides[get_current_user] = lambda: super_admin
    app.dependency_overrides[get_db] = lambda: mock_db
    try:
        client = TestClient(app)
        resp_ok = client.patch(
            f"/api/v1/admin/tenants/{target_tenant_id}",
            json={"plan": "pro", "status": "suspended"},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp_ok.status_code == 200
    body = resp_ok.json()
    assert body["plan"] == "pro"
    assert body["status"] == "suspended"


def test_admin_system_health_ok_and_degraded() -> None:
    super_admin = _make_user(role="super_admin")

    # Healthy DB
    mock_db_ok = AsyncMock()
    app.dependency_overrides[get_current_user] = lambda: super_admin
    app.dependency_overrides[get_db] = lambda: mock_db_ok
    try:
        client = TestClient(app)
        resp_ok = client.get("/api/v1/admin/health")
    finally:
        app.dependency_overrides.clear()

    assert resp_ok.status_code == 200
    body_ok = resp_ok.json()
    assert body_ok["status"] == "ok"
    assert body_ok["database"] == "ok"
    assert body_ok["redis"] in ("configured", "unconfigured")
    assert body_ok["llm_provider"] in ("configured", "unconfigured")

    # Degraded DB
    mock_db_err = AsyncMock()
    mock_db_err.execute.side_effect = RuntimeError("db down")
    app.dependency_overrides[get_current_user] = lambda: super_admin
    app.dependency_overrides[get_db] = lambda: mock_db_err
    try:
        client = TestClient(app)
        resp_deg = client.get("/api/v1/admin/health")
    finally:
        app.dependency_overrides.clear()

    assert resp_deg.status_code == 200
    body_deg = resp_deg.json()
    assert body_deg["status"] == "degraded"
    assert body_deg["database"] == "error"
