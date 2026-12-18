from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.deps import (
    get_allowed_branch_ids,
    get_current_user,
    get_tenant_id,
    require_permission,
)
from app.core.errors import AppError
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent


def _make_user(
    role: str = "staff",
    tenant_id=None,
    role_id=None,
    all_branches: bool = True,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=tenant_id or uuid4(),
        role=role,
        role_id=role_id,
        all_branches=all_branches,
        is_active=True,
        email=f"{role}@example.com",
    )


def _make_role(
    *,
    tenant_id=None,
    name: str = "Front Desk",
    slug: str = "front_desk",
    is_system: bool = False,
    permissions_json: dict | None = None,
) -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=tenant_id,
        name=name,
        slug=slug,
        is_system=is_system,
        permissions_json=permissions_json or {},
        created_at=now,
        updated_at=now,
    )


def _scalar_result(value) -> MagicMock:
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    result.scalar_one.return_value = value
    return result


def _scalars_result(values: list) -> MagicMock:
    result = MagicMock()
    scalars = MagicMock()
    scalars.all.return_value = values
    result.scalars.return_value = scalars
    return result


@pytest.mark.asyncio
async def test_require_permission_allows_privileged_roles() -> None:
    checker = require_permission("bookings", "write")
    db = AsyncMock()
    for role in ("super_admin", "owner", "admin"):
        user = _make_user(role=role)
        resolved = await checker(current_user=user, db=db)
        assert resolved is user
    db.execute.assert_not_called()


@pytest.mark.asyncio
async def test_require_permission_checks_custom_role_permissions() -> None:
    checker = require_permission("bookings", "read")
    role_obj = _make_role(permissions_json={"bookings": ["read"]})
    user = _make_user(role="staff", role_id=role_obj.id)

    db = AsyncMock()
    db.execute = AsyncMock(return_value=_scalar_result(role_obj))
    resolved = await checker(current_user=user, db=db)
    assert resolved is user

    # Missing permission -> 403
    write_checker = require_permission("bookings", "write")
    with pytest.raises(AppError) as exc_info:
        await write_checker(current_user=user, db=db)
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_get_allowed_branch_ids_unrestricted_and_restricted() -> None:
    db = AsyncMock()
    owner = _make_user(role="owner", all_branches=False)
    assert await get_allowed_branch_ids(current_user=owner, db=db) is None

    staff_all = _make_user(role="staff", all_branches=True)
    assert await get_allowed_branch_ids(current_user=staff_all, db=db) is None

    b1, b2 = uuid4(), uuid4()
    staff_restricted = _make_user(role="staff", all_branches=False)
    db.execute = AsyncMock(return_value=_scalars_result([b1, b2]))
    allowed = await get_allowed_branch_ids(current_user=staff_restricted, db=db)
    assert allowed == [b1, b2]


def test_list_roles_returns_system_and_tenant_roles() -> None:
    tenant_id = uuid4()
    owner = _make_user(role="owner", tenant_id=tenant_id)
    sys_role = _make_role(name="Admin", slug="admin", is_system=True)
    custom_role = _make_role(tenant_id=tenant_id, name="Support", slug="support", is_system=False)

    db = AsyncMock()
    db.execute = AsyncMock(return_value=_scalars_result([sys_role, custom_role]))

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.get("/api/v1/roles")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        assert {item["slug"] for item in data} == {"admin", "support"}
    finally:
        app.dependency_overrides.clear()


def test_create_custom_role_and_audit_event() -> None:
    tenant_id = uuid4()
    owner = _make_user(role="owner", tenant_id=tenant_id)

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[_scalar_result(None), _scalar_result(None)])
    added_objects: list = []

    def _add(obj) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(UTC)
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = datetime.now(UTC)
        added_objects.append(obj)

    db.add = MagicMock(side_effect=_add)
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/roles",
            json={
                "name": "Receptionist",
                "slug": "receptionist",
                "is_system": False,
                "permissions_json": {"bookings": ["read", "write"]},
            },
        )
        assert resp.status_code == 201
        assert resp.json()["slug"] == "receptionist"
        audit_events = [o for o in added_objects if isinstance(o, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "role.created"
        assert audit_events[0].resource_type == "role"
    finally:
        app.dependency_overrides.clear()


def test_create_system_role_forbidden_for_non_super_admin_and_slug_collision() -> None:
    tenant_id = uuid4()
    owner = _make_user(role="owner", tenant_id=tenant_id)
    db = AsyncMock()

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/roles",
            json={"name": "Sys", "slug": "sys_custom", "is_system": True},
        )
        assert resp.status_code == 403

        resp_collision = client.post(
            "/api/v1/roles",
            json={"name": "Admin Copy", "slug": "admin", "is_system": False},
        )
        assert resp_collision.status_code == 409
    finally:
        app.dependency_overrides.clear()


def test_patch_and_delete_system_role_protection() -> None:
    tenant_id = uuid4()
    owner = _make_user(role="owner", tenant_id=tenant_id)
    super_admin = _make_user(role="super_admin", tenant_id=tenant_id)
    sys_role = _make_role(name="Admin", slug="admin", is_system=True)

    db = AsyncMock()
    db.execute = AsyncMock(return_value=_scalar_result(sys_role))
    added_objects: list = []
    db.add = MagicMock(side_effect=added_objects.append)
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)

        app.dependency_overrides[get_current_user] = lambda: owner
        assert client.patch(f"/api/v1/roles/{sys_role.id}", json={"name": "X"}).status_code == 403
        assert client.delete(f"/api/v1/roles/{sys_role.id}").status_code == 403

        app.dependency_overrides[get_current_user] = lambda: super_admin
        resp = client.patch(f"/api/v1/roles/{sys_role.id}", json={"name": "Super Admin"})
        assert resp.status_code == 200
        assert any(
            isinstance(o, AuditEvent) and o.action == "role.updated" for o in added_objects
        )
    finally:
        app.dependency_overrides.clear()


def test_delete_custom_role_conflict_and_success() -> None:
    tenant_id = uuid4()
    owner = _make_user(role="owner", tenant_id=tenant_id)
    custom_role = _make_role(tenant_id=tenant_id, name="Temp", slug="temp", is_system=False)

    db = AsyncMock()
    added_objects: list = []
    db.add = MagicMock(side_effect=added_objects.append)
    db.delete = AsyncMock()
    db.commit = AsyncMock()

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)

        # 409 when users assigned
        db.execute = AsyncMock(side_effect=[_scalar_result(custom_role), _scalar_result(2)])
        assert client.delete(f"/api/v1/roles/{custom_role.id}").status_code == 409

        # 204 when unassigned
        db.execute = AsyncMock(side_effect=[_scalar_result(custom_role), _scalar_result(0)])
        assert client.delete(f"/api/v1/roles/{custom_role.id}").status_code == 204
        assert any(
            isinstance(o, AuditEvent) and o.action == "role.deleted" for o in added_objects
        )
    finally:
        app.dependency_overrides.clear()


def test_update_user_access_syncs_role_branches_and_audits() -> None:
    tenant_id = uuid4()
    owner = _make_user(role="owner", tenant_id=tenant_id)
    target_user = _make_user(role="staff", tenant_id=tenant_id, all_branches=True)
    custom_role = _make_role(tenant_id=tenant_id, name="Manager", slug="manager", is_system=False)
    branch_id = uuid4()

    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            _scalar_result(target_user),
            _scalar_result(custom_role),
            _scalars_result([branch_id]),
            MagicMock(),  # delete UserBranch
            _scalars_result([branch_id]),
        ]
    )
    added_objects: list = []
    db.add = MagicMock(side_effect=added_objects.append)
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.patch(
            f"/api/v1/users/{target_user.id}/access",
            json={
                "role_id": str(custom_role.id),
                "all_branches": False,
                "branch_ids": [str(branch_id)],
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["role"] == "staff"
        assert body["role_id"] == str(custom_role.id)
        assert body["all_branches"] is False
        assert body["branch_ids"] == [str(branch_id)]
        assert any(
            isinstance(o, AuditEvent) and o.action == "user.access_updated"
            for o in added_objects
        )
    finally:
        app.dependency_overrides.clear()
