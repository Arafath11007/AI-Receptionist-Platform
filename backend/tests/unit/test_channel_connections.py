from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.tenants import router as tenants_router
from app.core.deps import get_current_user, require_roles
from app.db.session import get_db


def test_channel_connections_crud_and_secret_masking() -> None:
    app = FastAPI()
    app.include_router(tenants_router, prefix="/api/v1")

    tenant_id = uuid4()
    owner = SimpleNamespace(id=uuid4(), tenant_id=tenant_id, role="owner", is_active=True)
    stored: list[object] = []

    class _FakeResult:
        def __init__(self, items):
            self._items = items

        def scalars(self):
            return self

        def all(self):
            return self._items

        def scalar_one_or_none(self):
            return self._items[0] if self._items else None

    class _FakeDB:
        async def execute(self, stmt):
            return _FakeResult(stored)

        def add(self, obj):
            if hasattr(obj, "channel") and obj not in stored:
                obj.id = uuid4()
                stored.append(obj)

        async def flush(self):
            pass

        async def commit(self):
            pass

    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_db] = lambda: _FakeDB()

    with TestClient(app) as client:
        # Happy path: configure WhatsApp and verify secret masking
        res_put = client.put(
            "/api/v1/tenants/me/channels/whatsapp",
            json={
                "is_enabled": True,
                "config": {"phone_number_id": "12345", "access_token": "secret-token-9876"},
            },
        )
        assert res_put.status_code == 200
        body = res_put.json()
        assert body["is_enabled"] is True
        assert body["config"]["phone_number_id"] == "12345"
        assert body["config"]["access_token"] == "****9876"

        # Edge case: invalid channel name
        import pytest
        from app.core.errors import AppError

        with pytest.raises(AppError) as exc_info:
            client.put(
                "/api/v1/tenants/me/channels/telegram",
                json={"is_enabled": True, "config": {}},
            )
        assert exc_info.value.status_code == 400
