from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.deps import get_current_user, get_tenant_id, require_roles
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.main import app
from app.models.tenancy import User


def _make_user(*, role: str = "owner") -> User:
    return User(
        id=uuid4(),
        tenant_id=uuid4(),
        email="user@example.com",
        hashed_password=hash_password("strong-password-123"),
        full_name="Test User",
        role=role,
        is_active=True,
    )


def test_password_hashing_and_verification() -> None:
    raw = "S3cureP@ssword!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_jwt_access_and_refresh_roundtrip() -> None:
    user_id = uuid4()
    tenant_id = uuid4()

    access = create_access_token(subject=user_id, tenant_id=tenant_id, role="owner")
    refresh = create_refresh_token(subject=user_id, tenant_id=tenant_id, role="owner")

    access_payload = decode_token(access, expected_type="access")
    assert access_payload["sub"] == str(user_id)
    assert access_payload["tenant_id"] == str(tenant_id)
    assert access_payload["role"] == "owner"
    assert access_payload["type"] == "access"

    refresh_payload = decode_token(refresh, expected_type="refresh")
    assert refresh_payload["sub"] == str(user_id)
    assert refresh_payload["type"] == "refresh"

    with pytest.raises(ValueError):
        decode_token(refresh, expected_type="access")


def test_rbac_require_roles_allows_owner_and_admin_rejects_staff() -> None:
    checker = require_roles("owner", "admin")

    owner = _make_user(role="owner")
    admin = _make_user(role="admin")
    staff = _make_user(role="staff")

    assert checker(owner) is owner
    assert checker(admin) is admin

    with pytest.raises(AppError) as exc_info:
        checker(staff)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "FORBIDDEN"


def test_rbac_require_roles_allows_super_admin_everywhere() -> None:
    super_admin = _make_user(role="super_admin")

    assert require_roles("owner", "admin")(super_admin) is super_admin
    assert require_roles("owner")(super_admin) is super_admin


@pytest.mark.asyncio
async def test_get_tenant_id_helper() -> None:
    user = _make_user(role="staff")
    assert await get_tenant_id(user, db=None, x_tenant_id=None) == user.tenant_id


def test_missing_token_returns_401() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "UNAUTHORIZED"


def test_staff_rejected_with_403_on_profile_patch() -> None:
    staff = _make_user(role="staff")
    app.dependency_overrides[get_current_user] = lambda: staff
    try:
        client = TestClient(app)
        response = client.patch(
            "/api/v1/tenants/me/profile",
            json={"tone": "friendly"},
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"
    finally:
        app.dependency_overrides.clear()


class _FakeScalarResult:
    def __init__(self, value: object) -> None:
        self._value = value

    def scalar_one_or_none(self) -> object:
        return self._value


class _FakeAsyncSession:
    def __init__(self, user: User | None) -> None:
        self._user = user

    async def execute(self, _stmt: object) -> _FakeScalarResult:
        return _FakeScalarResult(self._user)


def test_refresh_with_valid_refresh_token_returns_new_pair() -> None:
    user = _make_user(role="owner")
    refresh_token = create_refresh_token(subject=user.id, tenant_id=user.tenant_id, role=user.role)

    async def _override_db():
        yield _FakeAsyncSession(user)

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
        assert response.status_code == 200
        body = response.json()
        assert body["token_type"] == "bearer"
        assert decode_token(body["access_token"], expected_type="access")["sub"] == str(user.id)
        assert decode_token(body["refresh_token"], expected_type="refresh")["sub"] == str(user.id)
    finally:
        app.dependency_overrides.clear()


def test_refresh_rejects_access_token_and_invalid_token() -> None:
    user = _make_user(role="owner")
    access_token = create_access_token(subject=user.id, tenant_id=user.tenant_id, role=user.role)

    async def _override_db():
        yield _FakeAsyncSession(user)

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        resp_access = client.post("/api/v1/auth/refresh", json={"refresh_token": access_token})
        assert resp_access.status_code == 401
        assert resp_access.json()["error"]["code"] == "INVALID_TOKEN"

        resp_invalid = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-jwt"})
        assert resp_invalid.status_code == 401
        assert resp_invalid.json()["error"]["code"] == "INVALID_TOKEN"
    finally:
        app.dependency_overrides.clear()


def test_logout_returns_ok() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
