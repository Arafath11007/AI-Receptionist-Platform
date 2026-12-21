from collections.abc import AsyncGenerator
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent
from app.models.inbox import Conversation, Customer, Escalation, Message


class _FakeResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any | None:
        return self._items[0] if self._items else None


class _FakeSession:
    def __init__(self, channel_connections: list[dict[str, Any]] | None = None) -> None:
        self.added: list[Any] = []
        self.channel_connections = channel_connections or []
        self.messages_by_provider_id: dict[str, Message] = {}
        self.customers: list[Customer] = []
        self.conversations: list[Conversation] = []
        self.escalations: list[Escalation] = []
        self.audit_events: list[AuditEvent] = []

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)
        if isinstance(obj, Message) and obj.provider_message_id:
            self.messages_by_provider_id[obj.provider_message_id] = obj
        elif isinstance(obj, Customer):
            self.customers.append(obj)
        elif isinstance(obj, Conversation):
            self.conversations.append(obj)
        elif isinstance(obj, Escalation):
            self.escalations.append(obj)
        elif isinstance(obj, AuditEvent):
            self.audit_events.append(obj)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _FakeResult:
        sql_text = str(stmt)
        params = stmt.compile().params
        if "FROM channel_connections" in sql_text:
            phone_number_id = next(
                (
                    v
                    for v in params.values()
                    if isinstance(v, str) and v not in ("whatsapp", "phone_number_id")
                ),
                None,
            )
            for conn in self.channel_connections:
                if (
                    conn.get("channel") == "whatsapp"
                    and conn.get("is_enabled") is True
                    and conn.get("config_json", {}).get("phone_number_id") == phone_number_id
                ):
                    return _FakeResult([conn["tenant_id"]])
            return _FakeResult([])
        if "FROM messages" in sql_text:
            pid = next(iter(params.values()), None)
            msg = self.messages_by_provider_id.get(str(pid))
            return _FakeResult([msg.id] if msg else [])
        if "FROM customers" in sql_text:
            return _FakeResult(self.customers[:1])
        if "FROM conversations" in sql_text:
            return _FakeResult(self.conversations[:1])
        if "FROM escalations" in sql_text:
            open_escs = [e.id for e in self.escalations if e.status == "open"]
            return _FakeResult(open_escs[:1])
        return _FakeResult([])


def _override_db(fake_db: _FakeSession) -> None:
    async def _gen() -> AsyncGenerator[_FakeSession, None]:
        yield fake_db

    app.dependency_overrides[get_db] = _gen


def test_whatsapp_webhook_verification_valid_challenge(monkeypatch: Any) -> None:
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "my-secret-verify-token")
    get_settings.cache_clear()
    try:
        client = TestClient(app)
        resp = client.get(
            "/api/v1/webhooks/whatsapp",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "my-secret-verify-token",
                "hub.challenge": "challenge-12345",
            },
        )
        assert resp.status_code == 200
        assert resp.text == "challenge-12345"
        assert resp.headers["content-type"].startswith("text/plain")
    finally:
        get_settings.cache_clear()


def test_whatsapp_webhook_verification_invalid_token_returns_403(monkeypatch: Any) -> None:
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "my-secret-verify-token")
    get_settings.cache_clear()
    try:
        client = TestClient(app)
        resp = client.get(
            "/api/v1/webhooks/whatsapp",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "wrong-token",
                "hub.challenge": "challenge-12345",
            },
        )
        assert resp.status_code == 403
    finally:
        get_settings.cache_clear()


def test_whatsapp_webhook_routes_by_phone_number_id() -> None:
    target_tenant_id: UUID = uuid4()
    fake_db = _FakeSession(
        channel_connections=[
            {
                "tenant_id": target_tenant_id,
                "channel": "whatsapp",
                "is_enabled": True,
                "config_json": {"phone_number_id": "pnid-987654"},
            }
        ]
    )
    _override_db(fake_db)
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/webhooks/whatsapp",
            headers={"X-Webhook-Signature": "mock-valid-signature"},
            json={
                "provider_message_id": "wamid.123",
                "sender_identifier": "+15551234567",
                "content": "Hello from WhatsApp",
                "entry": [
                    {
                        "changes": [
                            {
                                "value": {
                                    "metadata": {
                                        "phone_number_id": "pnid-987654",
                                    }
                                }
                            }
                        ]
                    }
                ],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["channel"] == "whatsapp"
        assert data["ingested"] == 1
        assert len(fake_db.customers) == 1
        assert fake_db.customers[0].tenant_id == target_tenant_id
        assert len(fake_db.conversations) == 1
        assert fake_db.conversations[0].tenant_id == target_tenant_id
    finally:
        app.dependency_overrides.clear()
