from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.integrations import router as integrations_router
from app.core.deps import get_current_user
from app.core.errors import register_error_handlers
from app.core.security import decode_token
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.tenancy import ChannelConnection


class _FakeResult:
    def __init__(self, items):
        self._items = items

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None


class _FakeDB:
    def __init__(self) -> None:
        self.connections: list[ChannelConnection] = []
        self.audit_events: list[AuditEvent] = []

    async def execute(self, stmt):
        return _FakeResult(self.connections)

    def add(self, obj) -> None:
        if isinstance(obj, ChannelConnection):
            if obj not in self.connections:
                obj.id = uuid4()
                self.connections.append(obj)
        elif isinstance(obj, AuditEvent):
            obj.id = uuid4()
            self.audit_events.append(obj)

    async def flush(self) -> None:
        pass

    async def commit(self) -> None:
        pass


def _build_test_app(fake_db: _FakeDB, current_user) -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(integrations_router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: current_user
    app.dependency_overrides[get_db] = lambda: fake_db
    return app


def test_google_calendar_oauth_flow() -> None:
    tenant_id = uuid4()
    owner = SimpleNamespace(id=uuid4(), tenant_id=tenant_id, role="owner", is_active=True)
    fake_db = _FakeDB()
    app = _build_test_app(fake_db, owner)

    with TestClient(app) as client:
        # 1. Initially disconnected
        res_status_init = client.get("/api/v1/integrations/google-calendar/status")
        assert res_status_init.status_code == 200
        assert res_status_init.json() == {"connected": False, "calendar_id": None}

        # 2. Get auth-url and verify signed state JWT
        res_auth = client.get("/api/v1/integrations/google-calendar/auth-url")
        assert res_auth.status_code == 200
        auth_url = res_auth.json()["auth_url"]
        parsed = urlparse(auth_url)
        assert parsed.netloc == "accounts.google.com"
        query_params = parse_qs(parsed.query)
        state_token = query_params["state"][0]
        claims = decode_token(state_token, expected_type="google_oauth_state")
        assert claims["tenant_id"] == str(tenant_id)
        assert claims["sub"] == str(owner.id)

        # 3. Callback happy path (sandbox tokens when GOOGLE_CLIENT_ID/SECRET unset)
        res_cb = client.get(
            "/api/v1/integrations/google-calendar/callback",
            params={"code": "auth-code-123", "state": state_token},
        )
        assert res_cb.status_code == 200
        assert res_cb.json() == {"status": "connected", "channel": "google_calendar"}
        assert len(fake_db.connections) == 1
        assert fake_db.connections[0].is_enabled is True
        assert fake_db.connections[0].config_json["access_token"] == "sandbox-access-auth-code-123"
        assert fake_db.audit_events[-1].action == "integration.google_calendar.connected"

        # 4. Status now reports connected
        res_status_conn = client.get("/api/v1/integrations/google-calendar/status")
        assert res_status_conn.status_code == 200
        assert res_status_conn.json() == {"connected": True, "calendar_id": "primary"}

        # 5. Disconnect clears tokens and disables connection
        res_del = client.delete("/api/v1/integrations/google-calendar")
        assert res_del.status_code == 200
        assert res_del.json() == {"status": "disconnected"}
        assert fake_db.connections[0].is_enabled is False
        assert fake_db.connections[0].config_json == {}
        assert fake_db.audit_events[-1].action == "integration.google_calendar.disconnected"

        # 6. Status now reports disconnected
        res_status_after = client.get("/api/v1/integrations/google-calendar/status")
        assert res_status_after.status_code == 200
        assert res_status_after.json() == {"connected": False, "calendar_id": None}


def test_google_calendar_callback_invalid_state() -> None:
    tenant_id = uuid4()
    owner = SimpleNamespace(id=uuid4(), tenant_id=tenant_id, role="owner", is_active=True)
    fake_db = _FakeDB()
    app = _build_test_app(fake_db, owner)

    with TestClient(app) as client:
        res = client.get(
            "/api/v1/integrations/google-calendar/callback",
            params={"code": "auth-code-123", "state": "not-a-valid-jwt"},
        )
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "INVALID_STATE"
