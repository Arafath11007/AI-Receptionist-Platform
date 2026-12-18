from datetime import timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import _create_token, hash_password, verify_password
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent
from app.models.tenancy import User


class _FakeResult:
    def __init__(self, value: User | None) -> None:
        self._value = value

    def scalar_one_or_none(self) -> User | None:
        return self._value


class _FakeDB:
    def __init__(self, user: User | None) -> None:
        self.user = user
        self.added: list[object] = []
        self.committed = False

    async def execute(self, _stmt: object) -> _FakeResult:
        return _FakeResult(self.user)

    def add(self, obj: object) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj: object) -> None:
        return None


def _make_user(*, is_active: bool = True) -> User:
    return User(
        id=uuid4(),
        tenant_id=uuid4(),
        email="staff@example.com",
        hashed_password=hash_password("old-password-123"),
        full_name="Invited Staff",
        role="staff",
        is_active=is_active,
    )


def test_forgot_password_always_returns_ok() -> None:
    user = _make_user(is_active=True)

    async def _override_existing():
        yield _FakeDB(user)

    app.dependency_overrides[get_db] = _override_existing
    try:
        client = TestClient(app)
        resp = client.post("/api/v1/auth/forgot-password", json={"email": user.email})
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json() == {
        "status": "ok",
        "message": "If an account exists, a reset link has been sent.",
    }

    async def _override_missing():
        yield _FakeDB(None)

    app.dependency_overrides[get_db] = _override_missing
    try:
        client = TestClient(app)
        resp_missing = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "unknown@example.com"},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp_missing.status_code == 200
    assert resp_missing.json() == {
        "status": "ok",
        "message": "If an account exists, a reset link has been sent.",
    }


def test_reset_password_happy_path() -> None:
    user = _make_user(is_active=True)
    fake_db = _FakeDB(user)
    token = _create_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        token_type="password_reset",
        expires_delta=timedelta(hours=1),
    )

    async def _override():
        yield fake_db

    app.dependency_overrides[get_db] = _override
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": "new-secure-password"},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert verify_password("new-secure-password", user.hashed_password) is True
    assert fake_db.committed is True
    assert any(
        isinstance(obj, AuditEvent) and obj.action == "user.password_reset"
        for obj in fake_db.added
    )


def test_reset_password_invalid_and_wrong_type_token() -> None:
    user = _make_user(is_active=True)
    wrong_type_token = _create_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        token_type="access",
        expires_delta=timedelta(hours=1),
    )

    async def _override():
        yield _FakeDB(user)

    app.dependency_overrides[get_db] = _override
    try:
        client = TestClient(app)
        resp_bad = client.post(
            "/api/v1/auth/reset-password",
            json={"token": "not-a-jwt", "new_password": "new-secure-password"},
        )
        resp_wrong_type = client.post(
            "/api/v1/auth/reset-password",
            json={"token": wrong_type_token, "new_password": "new-secure-password"},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp_bad.status_code == 400
    assert resp_bad.json()["error"]["code"] == "INVALID_TOKEN"
    assert resp_wrong_type.status_code == 400
    assert resp_wrong_type.json()["error"]["code"] == "INVALID_TOKEN"


def test_accept_invite_happy_path() -> None:
    user = _make_user(is_active=False)
    fake_db = _FakeDB(user)
    invite_token = _create_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        token_type="staff_invite",
        expires_delta=timedelta(days=2),
    )

    async def _override():
        yield fake_db

    app.dependency_overrides[get_db] = _override
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/auth/accept-invite",
            json={
                "token": invite_token,
                "full_name": "Alice Staff",
                "password": "staff-password-123",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["full_name"] == "Alice Staff"
    assert body["user"]["is_active"] is True
    assert user.is_active is True
    assert verify_password("staff-password-123", user.hashed_password) is True
    assert fake_db.committed is True
    assert any(
        isinstance(obj, AuditEvent) and obj.action == "user.invite_accepted"
        for obj in fake_db.added
    )
