from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.deps import get_current_user, get_tenant_id
from app.core.errors import AppError
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent


def _make_user(role: str, tenant_id=None) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=tenant_id or uuid4(),
        role=role,
        is_active=True,
        email=f"{role}@example.com",
    )


def _mock_db_with_scalar(scalar_value) -> AsyncMock:
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = scalar_value
    db.execute = AsyncMock(return_value=result)
    db.add = MagicMock()
    db.commit = AsyncMock()
    return db


@pytest.mark.asyncio
async def test_get_tenant_id_without_header_returns_user_tenant() -> None:
    user = _make_user("owner")
    db = _mock_db_with_scalar(None)

    resolved = await get_tenant_id(current_user=user, db=db, x_tenant_id=None)
    assert resolved == user.tenant_id


@pytest.mark.asyncio
async def test_get_tenant_id_super_admin_valid_header_returns_target_tenant() -> None:
    user = _make_user("super_admin")
    target_tenant_id = uuid4()
    db = _mock_db_with_scalar(target_tenant_id)

    resolved = await get_tenant_id(
        current_user=user,
        db=db,
        x_tenant_id=str(target_tenant_id),
    )
    assert resolved == target_tenant_id


@pytest.mark.asyncio
async def test_get_tenant_id_super_admin_invalid_uuid_raises_400() -> None:
    user = _make_user("super_admin")
    db = _mock_db_with_scalar(None)

    with pytest.raises(AppError) as exc_info:
        await get_tenant_id(current_user=user, db=db, x_tenant_id="not-a-uuid")

    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "INVALID_TENANT_ID"


@pytest.mark.asyncio
async def test_get_tenant_id_super_admin_missing_tenant_raises_404() -> None:
    user = _make_user("super_admin")
    db = _mock_db_with_scalar(None)

    with pytest.raises(AppError) as exc_info:
        await get_tenant_id(current_user=user, db=db, x_tenant_id=str(uuid4()))

    assert exc_info.value.status_code == 404
    assert exc_info.value.code == "TENANT_NOT_FOUND"


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["owner", "admin", "staff"])
async def test_get_tenant_id_non_super_admin_with_header_raises_403(role: str) -> None:
    user = _make_user(role)
    db = _mock_db_with_scalar(None)

    with pytest.raises(AppError) as exc_info:
        await get_tenant_id(current_user=user, db=db, x_tenant_id=str(uuid4()))

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "FORBIDDEN"


def test_enter_tenant_context_writes_audit_event() -> None:
    super_admin = _make_user("super_admin")
    target_tenant_id = uuid4()
    tenant = SimpleNamespace(
        id=target_tenant_id,
        name="Acme Dental",
        slug="acme-dental",
        plan="pro",
        status="active",
        created_at=datetime.now(UTC),
    )
    db = _mock_db_with_scalar(tenant)

    app.dependency_overrides[get_current_user] = lambda: super_admin
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.post(f"/api/v1/admin/tenants/{target_tenant_id}/context")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(target_tenant_id)
    assert body["name"] == "Acme Dental"
    assert body["slug"] == "acme-dental"
    assert body["plan"] == "pro"
    assert body["status"] == "active"

    db.add.assert_called_once()
    audit_event = db.add.call_args.args[0]
    assert isinstance(audit_event, AuditEvent)
    assert audit_event.tenant_id == target_tenant_id
    assert audit_event.actor_user_id == super_admin.id
    assert audit_event.action == "super_admin.tenant_context.enter"
    assert audit_event.resource_type == "tenant"
    assert audit_event.resource_id == str(target_tenant_id)
    db.commit.assert_awaited_once()


def test_exit_tenant_context_writes_audit_event() -> None:
    super_admin = _make_user("super_admin")
    db = _mock_db_with_scalar(None)

    app.dependency_overrides[get_current_user] = lambda: super_admin
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.delete("/api/v1/admin/tenants/context")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    db.add.assert_called_once()
    audit_event = db.add.call_args.args[0]
    assert isinstance(audit_event, AuditEvent)
    assert audit_event.tenant_id == super_admin.tenant_id
    assert audit_event.actor_user_id == super_admin.id
    assert audit_event.action == "super_admin.tenant_context.exit"
    assert audit_event.resource_type == "tenant"
    assert audit_event.resource_id is None
    db.commit.assert_awaited_once()
