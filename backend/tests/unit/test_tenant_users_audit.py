from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.core.security import hash_password
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent
from app.models.tenancy import Branch, BusinessProfile, User


def _make_user(*, role: str = "owner", tenant_id=None, user_id=None) -> User:
    return User(
        id=user_id or uuid4(),
        tenant_id=tenant_id or uuid4(),
        email="owner@example.com",
        hashed_password=hash_password("strong-password-123"),
        full_name="Owner User",
        role=role,
        is_active=True,
        created_at=datetime.now(UTC),
    )


def test_list_tenant_users_requires_owner_or_admin() -> None:
    staff = _make_user(role="staff")
    app.dependency_overrides[get_current_user] = lambda: staff
    try:
        client = TestClient(app)
        response = client.get("/api/v1/tenants/me/users")
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"
    finally:
        app.dependency_overrides.clear()


def test_list_tenant_users_returns_users() -> None:
    owner = _make_user(role="owner")
    staff = _make_user(role="staff", tenant_id=owner.tenant_id)
    staff.email = "staff@example.com"
    staff.full_name = "Staff User"

    db = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = [owner, staff]
    db.execute.return_value = result

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.get("/api/v1/tenants/me/users")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["email"] == "owner@example.com"
        assert data[1]["email"] == "staff@example.com"
    finally:
        app.dependency_overrides.clear()


def test_create_tenant_user_records_audit_event() -> None:
    owner = _make_user(role="owner")
    added: list[object] = []

    db = AsyncMock()
    db.add = MagicMock(side_effect=lambda obj: added.append(obj))
    existing_result = MagicMock()
    existing_result.scalar_one_or_none.return_value = None
    db.execute.return_value = existing_result

    async def _refresh(obj: object) -> None:
        if isinstance(obj, User):
            if obj.id is None:
                obj.id = uuid4()
            if obj.created_at is None:
                obj.created_at = datetime.now(UTC)

    db.refresh.side_effect = _refresh

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/tenants/me/users",
            json={
                "email": "NewStaff@Example.com",
                "full_name": "New Staff",
                "role": "staff",
                "password": "TempPassword123!",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newstaff@example.com"
        assert data["role"] == "staff"
        assert data["is_active"] is True

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "tenant.user.created"
        assert audit_events[0].resource_type == "user"
        assert audit_events[0].actor_user_id == owner.id
        assert audit_events[0].tenant_id == owner.tenant_id
    finally:
        app.dependency_overrides.clear()


def test_create_tenant_user_duplicate_email_returns_409() -> None:
    owner = _make_user(role="owner")
    db = AsyncMock()
    existing_result = MagicMock()
    existing_result.scalar_one_or_none.return_value = SimpleNamespace(id=uuid4())
    db.execute.return_value = existing_result

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/tenants/me/users",
            json={
                "email": "owner@example.com",
                "full_name": "Duplicate",
                "role": "staff",
                "password": "TempPassword123!",
            },
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"
    finally:
        app.dependency_overrides.clear()


def test_update_tenant_user_records_audit_event() -> None:
    owner = _make_user(role="owner")
    target = _make_user(role="staff", tenant_id=owner.tenant_id)
    added: list[object] = []

    db = AsyncMock()
    db.add = MagicMock(side_effect=lambda obj: added.append(obj))
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = target
    db.execute.return_value = user_result

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.patch(
            f"/api/v1/tenants/me/users/{target.id}",
            json={"role": "admin", "is_active": False},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "admin"
        assert data["is_active"] is False

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "tenant.user.updated"
        assert audit_events[0].resource_type == "user"
        assert audit_events[0].resource_id == str(target.id)
        assert audit_events[0].metadata_json == {"role": "admin", "is_active": False}
    finally:
        app.dependency_overrides.clear()


def test_profile_and_branch_mutations_record_audit_events() -> None:
    owner = _make_user(role="owner")
    profile = BusinessProfile(
        id=uuid4(),
        tenant_id=owner.tenant_id,
        industry="Dental",
        greeting="Hello",
        tone="professional",
        escalation_email="ops@example.com",
        business_hours_json={},
    )
    added: list[object] = []

    db = AsyncMock()
    db.add = MagicMock(side_effect=lambda obj: added.append(obj))
    profile_result = MagicMock()
    profile_result.scalar_one_or_none.return_value = profile
    db.execute.return_value = profile_result

    async def _refresh(obj: object) -> None:
        if isinstance(obj, Branch):
            if obj.id is None:
                obj.id = uuid4()
            if obj.created_at is None:
                obj.created_at = datetime.now(UTC)

    db.refresh.side_effect = _refresh

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp1 = client.patch("/api/v1/tenants/me/profile", json={"tone": "friendly"})
        assert resp1.status_code == 200

        resp2 = client.post(
            "/api/v1/tenants/me/branches",
            json={"name": "Downtown", "timezone": "UTC", "is_default": True},
        )
        assert resp2.status_code == 201

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert [e.action for e in audit_events] == [
            "tenant.profile.updated",
            "tenant.branch.created",
        ]
    finally:
        app.dependency_overrides.clear()
