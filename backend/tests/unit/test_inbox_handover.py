from collections.abc import AsyncGenerator
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.db.base import utcnow
from app.db.session import get_db
from app.main import app
from app.models.inbox import Conversation, Customer, Escalation, Message
from app.models.tenancy import User
from app.services.channels.base import ChannelAdapter, MockChannelAdapter, OutboundMessage


class _FakeResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any | None:
        return self._items[0] if self._items else None

    def scalars(self) -> "_FakeResult":
        return self

    def all(self) -> list[Any]:
        return list(self._items)


class _FakeAsyncSession:
    """Minimal in-memory AsyncSession stub for unit testing inbox & webhook handlers."""

    def __init__(self) -> None:
        self.customers: dict[UUID, Customer] = {}
        self.conversations: dict[UUID, Conversation] = {}
        self.messages: dict[UUID, Message] = {}
        self.escalations: dict[UUID, Escalation] = {}

    def add(self, obj: Any) -> None:
        now = utcnow()
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now

        if isinstance(obj, Customer):
            self.customers[obj.id] = obj
        elif isinstance(obj, Conversation):
            self.conversations[obj.id] = obj
        elif isinstance(obj, Message):
            self.messages[obj.id] = obj
        elif isinstance(obj, Escalation):
            self.escalations[obj.id] = obj

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def refresh(self, obj: Any) -> None:
        return None

    async def execute(self, stmt: Any) -> _FakeResult:
        sql = str(stmt)
        params = stmt.compile().params

        if "FROM messages" in sql and "provider_message_id" in sql:
            pid = next(iter(params.values()))
            matches = [m.id for m in self.messages.values() if m.provider_message_id == pid]
            return _FakeResult(matches)

        if "FROM conversations" in sql:
            if "conversations.id" in sql:
                conv_id = params.get("id_1")
                tenant_id = params.get("tenant_id_1")
                matches = [
                    c
                    for c in self.conversations.values()
                    if c.id == conv_id and c.tenant_id == tenant_id
                ]
                return _FakeResult(matches)
            tenant_id = params.get("tenant_id_1")
            customer_id = params.get("customer_id_1")
            channel = params.get("channel_1")
            matches = [
                c
                for c in self.conversations.values()
                if c.tenant_id == tenant_id
                and (customer_id is None or c.customer_id == customer_id)
                and (channel is None or c.channel == channel)
                and c.status in {"open", "escalated"}
            ]
            return _FakeResult(matches)

        if "FROM escalations" in sql:
            tenant_id = params.get("tenant_id_1") or params.get("tenant_id_2")
            conv_id = params.get("conversation_id_1")
            matches = [
                e
                for e in self.escalations.values()
                if (tenant_id is None or e.tenant_id == tenant_id)
                and (conv_id is None or e.conversation_id == conv_id)
                and e.status in {"open", "acknowledged"}
            ]
            return _FakeResult(matches)

        if "FROM customers" in sql:
            tenant_id = params.get("tenant_id_1")
            phone = params.get("phone_1")
            email = params.get("email_1")
            matches = [
                c
                for c in self.customers.values()
                if c.tenant_id == tenant_id
                and (
                    (phone is not None and c.phone == phone)
                    or (email is not None and c.email == email)
                )
            ]
            return _FakeResult(matches)

        return _FakeResult([])


@pytest.mark.asyncio
async def test_mock_channel_adapter_contract() -> None:
    adapter = MockChannelAdapter(channel="whatsapp")
    assert isinstance(adapter, ChannelAdapter)

    assert adapter.verify_signature({"X-Mock-Signature": "valid"}, b"{}") is True
    assert adapter.verify_signature({"x-mock-signature": "invalid"}, b"{}") is False

    inbound = adapter.parse_webhook(
        {
            "provider_message_id": "wa-msg-1",
            "sender_identifier": "+15551234567",
            "sender_name": "Alice",
            "content": "Hello, I need help",
        }
    )
    assert len(inbound) == 1
    assert inbound[0].channel == "whatsapp"
    assert inbound[0].provider_message_id == "wa-msg-1"
    assert inbound[0].sender_identifier == "+15551234567"
    assert inbound[0].content == "Hello, I need help"

    assert adapter.parse_webhook({"content": ""}) == []

    outbound = OutboundMessage(
        channel="whatsapp",
        recipient_identifier="+15551234567",
        content="Hi Alice!",
    )
    out_id = await adapter.send_message(outbound)
    assert out_id.startswith("mock-out-")
    assert len(adapter.sent_messages) == 1


def test_takeover_resume_ai_and_webhook_idempotency() -> None:
    fake_db = _FakeAsyncSession()
    tenant_id = uuid4()
    user_id = uuid4()
    customer_id = uuid4()
    conversation_id = uuid4()

    fake_db.add(
        Customer(
            id=customer_id,
            tenant_id=tenant_id,
            full_name="Bob",
            phone="+15550001111",
        )
    )
    fake_db.add(
        Conversation(
            id=conversation_id,
            tenant_id=tenant_id,
            customer_id=customer_id,
            channel="whatsapp",
            status="escalated",
            ai_paused=False,
            last_message_at=utcnow(),
        )
    )
    fake_db.add(
        Escalation(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            reason="Customer requested human",
            priority="high",
            status="open",
        )
    )

    async def override_get_db() -> AsyncGenerator[_FakeAsyncSession, None]:
        yield fake_db

    async def override_get_current_user() -> User:
        return User(
            id=user_id,
            tenant_id=tenant_id,
            email="staff@acme.test",
            hashed_password="hashed",
            full_name="Staff Member",
            role="staff",
            is_active=True,
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    try:
        client = TestClient(app)

        # 1. Takeover pauses AI and assigns current user
        takeover_res = client.post(f"/api/v1/inbox/conversations/{conversation_id}/takeover")
        assert takeover_res.status_code == 200
        takeover_data = takeover_res.json()
        assert takeover_data["ai_paused"] is True
        assert takeover_data["assigned_user_id"] == str(user_id)

        # 2. Staff message succeeds and keeps AI paused
        msg_res = client.post(
            f"/api/v1/inbox/conversations/{conversation_id}/messages",
            json={"content": "Hi Bob, I am taking over."},
        )
        assert msg_res.status_code == 201
        assert msg_res.json()["sender_type"] == "staff"

        # 3. Escalations list shows the open escalation
        esc_res = client.get("/api/v1/escalations")
        assert esc_res.status_code == 200
        assert len(esc_res.json()) == 1

        # 4. Resume AI clears ai_paused, sets status to open, and resolves escalation
        resume_res = client.post(f"/api/v1/inbox/conversations/{conversation_id}/resume-ai")
        assert resume_res.status_code == 200
        resume_data = resume_res.json()
        assert resume_data["ai_paused"] is False
        assert resume_data["status"] == "open"

        esc_after = client.get("/api/v1/escalations")
        assert esc_after.status_code == 200
        assert esc_after.json() == []

        # 5. Webhook ingestion is idempotent by provider_message_id
        webhook_payload = {
            "provider_message_id": "wa-idem-123",
            "sender_identifier": "+15559998888",
            "sender_name": "Carol",
            "content": "Book an appointment",
        }
        wh_1 = client.post(
            "/api/v1/webhooks/whatsapp",
            headers={"X-Tenant-ID": str(tenant_id)},
            json=webhook_payload,
        )
        assert wh_1.status_code == 200
        assert wh_1.json()["ingested"] == 1
        assert wh_1.json()["duplicates"] == 0

        wh_2 = client.post(
            "/api/v1/webhooks/whatsapp",
            headers={"X-Tenant-ID": str(tenant_id)},
            json=webhook_payload,
        )
        assert wh_2.status_code == 200
        assert wh_2.json()["ingested"] == 0
        assert wh_2.json()["duplicates"] == 1

        idem_msgs = [
            m for m in fake_db.messages.values() if m.provider_message_id == "wa-idem-123"
        ]
        assert len(idem_msgs) == 1
    finally:
        app.dependency_overrides.clear()
