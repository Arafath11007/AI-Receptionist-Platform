from collections.abc import AsyncGenerator
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.api.v1 import webhooks as webhooks_module
from app.db.session import get_db
from app.main import app
from app.models.inbox import Conversation, Customer, Message


class _FakeResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any | None:
        return self._items[0] if self._items else None


class _FakeSession:
    def __init__(self) -> None:
        self.added: list[Any] = []
        self.messages: list[Message] = []
        self.messages_by_provider_id: dict[str, Message] = {}
        self.customers: list[Customer] = []
        self.conversations: list[Conversation] = []

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)
        if isinstance(obj, Message):
            self.messages.append(obj)
            if obj.provider_message_id:
                self.messages_by_provider_id[obj.provider_message_id] = obj
        elif isinstance(obj, Customer):
            self.customers.append(obj)
        elif isinstance(obj, Conversation):
            self.conversations.append(obj)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _FakeResult:
        sql_text = str(stmt)
        params = stmt.compile().params
        if "FROM messages" in sql_text:
            pid = next(iter(params.values()), None)
            msg = self.messages_by_provider_id.get(str(pid))
            return _FakeResult([msg.id] if msg else [])
        if "FROM customers" in sql_text:
            return _FakeResult(self.customers[:1])
        if "FROM conversations" in sql_text:
            return _FakeResult(self.conversations[:1])
        return _FakeResult([])


def test_whatsapp_availability_triggers_check_availability_and_ai_reply(
    monkeypatch: Any,
) -> None:
    tenant_id = uuid4()
    fake_db = _FakeSession()
    captured: dict[str, Any] = {}

    async def fake_check_availability_tool(
        *, db: Any, tenant_id: UUID, target_date: Any
    ) -> list[dict[str, Any]]:
        captured["tenant_id"] = tenant_id
        captured["target_date"] = target_date
        return [
            {
                "service_name": "Consultation",
                "resource_name": "Dr. Smith",
                "start_at": "2026-12-19T10:00:00+00:00",
            }
        ]

    monkeypatch.setattr(
        webhooks_module, "check_availability_tool", fake_check_availability_tool
    )

    async def override_get_db() -> AsyncGenerator[_FakeSession, None]:
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/webhooks/whatsapp",
            headers={"X-Tenant-ID": str(tenant_id)},
            json={
                "provider_message_id": "wamid.avail.1",
                "sender_identifier": "+15551234567",
                "sender_name": "Alice",
                "content": "What slots are available tomorrow?",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["ingested"] == 1
        assert captured["tenant_id"] == tenant_id

        ai_messages = [m for m in fake_db.messages if m.sender_type == "ai"]
        assert len(ai_messages) == 1
        ai_msg = ai_messages[0]
        assert "Consultation" in ai_msg.content
        assert ai_msg.metadata_json is not None
        assert any(
            tc.get("tool") == "check_availability"
            for tc in ai_msg.metadata_json.get("tool_calls", [])
        )
    finally:
        app.dependency_overrides.clear()


def test_whatsapp_confirm_booking_passes_customer_id(monkeypatch: Any) -> None:
    tenant_id = uuid4()
    service_id = uuid4()
    resource_id = uuid4()
    fake_db = _FakeSession()
    captured: dict[str, Any] = {}

    async def fake_create_booking_tool(
        *,
        db: Any,
        tenant_id: UUID,
        service_id: UUID,
        resource_id: UUID,
        start_at: Any,
        customer_id: UUID | None = None,
    ) -> dict[str, Any]:
        captured["customer_id"] = customer_id
        return {
            "booking_id": str(uuid4()),
            "status": "confirmed",
            "service_id": str(service_id),
            "resource_id": str(resource_id),
            "start_at": start_at.isoformat(),
            "end_at": start_at.isoformat(),
        }

    monkeypatch.setattr(
        webhooks_module, "create_booking_tool", fake_create_booking_tool
    )

    async def override_get_db() -> AsyncGenerator[_FakeSession, None]:
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/webhooks/whatsapp",
            headers={"X-Tenant-ID": str(tenant_id)},
            json={
                "provider_message_id": "wamid.book.1",
                "sender_identifier": "+15559876543",
                "sender_name": "Bob",
                "content": (
                    f"confirm booking service_id={service_id} "
                    f"resource_id={resource_id} "
                    "start_at=2026-12-19T10:00:00+00:00"
                ),
            },
        )
        assert resp.status_code == 200
        assert resp.json()["ingested"] == 1
        assert len(fake_db.customers) == 1
        assert captured["customer_id"] == fake_db.customers[0].id

        ai_messages = [m for m in fake_db.messages if m.sender_type == "ai"]
        assert len(ai_messages) == 1
        assert "Booking confirmed" in ai_messages[0].content
    finally:
        app.dependency_overrides.clear()
