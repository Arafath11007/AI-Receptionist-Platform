from collections.abc import AsyncGenerator
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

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
    def __init__(self) -> None:
        self.added: list[Any] = []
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


def test_webhook_invalid_signature_returns_401() -> None:
    fake_db = _FakeSession()
    _override_db(fake_db)
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/webhooks/sms",
            headers={"X-Tenant-ID": str(uuid4()), "X-Mock-Signature": "invalid"},
            json={
                "provider_message_id": "msg-sig-1",
                "sender_identifier": "+15550001",
                "content": "Hi",
            },
        )
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "INVALID_WEBHOOK_SIGNATURE"
    finally:
        app.dependency_overrides.clear()


def test_webhook_idempotent_ingestion() -> None:
    fake_db = _FakeSession()
    _override_db(fake_db)
    try:
        client = TestClient(app)
        tenant_id = str(uuid4())
        payload = {
            "provider_message_id": f"msg-idem-{uuid4()}",
            "sender_identifier": "+15550002",
            "sender_name": "Alice",
            "content": "Hello there",
        }

        r1 = client.post(
            "/api/v1/webhooks/whatsapp",
            headers={"X-Tenant-ID": tenant_id},
            json=payload,
        )
        assert r1.status_code == 200
        assert r1.json()["ingested"] == 1
        assert r1.json()["duplicates"] == 0

        r2 = client.post(
            "/api/v1/webhooks/whatsapp",
            headers={"X-Tenant-ID": tenant_id},
            json=payload,
        )
        assert r2.status_code == 200
        assert r2.json()["ingested"] == 0
        assert r2.json()["duplicates"] == 1
        assert len(fake_db.messages_by_provider_id) == 1
    finally:
        app.dependency_overrides.clear()


def test_webhook_opt_out_and_opt_in_keywords() -> None:
    fake_db = _FakeSession()
    _override_db(fake_db)
    try:
        client = TestClient(app)
        tenant_id = str(uuid4())
        sender = "+15550003"

        r_stop = client.post(
            "/api/v1/webhooks/sms",
            headers={"X-Tenant-ID": tenant_id},
            json={
                "provider_message_id": f"msg-stop-{uuid4()}",
                "sender_identifier": sender,
                "content": " stop ",
            },
        )
        assert r_stop.status_code == 200
        assert fake_db.customers[0].consent_status == "opted_out"
        assert fake_db.conversations[0].ai_paused is True

        r_start = client.post(
            "/api/v1/webhooks/sms",
            headers={"X-Tenant-ID": tenant_id},
            json={
                "provider_message_id": f"msg-start-{uuid4()}",
                "sender_identifier": sender,
                "content": "START",
            },
        )
        assert r_start.status_code == 200
        assert fake_db.customers[0].consent_status == "opted_in"

        actions = {e.action for e in fake_db.audit_events}
        assert "customer.opted_out" in actions
        assert "customer.opted_in" in actions
    finally:
        app.dependency_overrides.clear()


def test_webhook_escalation_trigger_records_escalation_and_audit() -> None:
    fake_db = _FakeSession()
    _override_db(fake_db)
    try:
        client = TestClient(app)
        tenant_id = str(uuid4())

        r1 = client.post(
            "/api/v1/webhooks/email",
            headers={"X-Tenant-ID": tenant_id},
            json={
                "provider_message_id": f"msg-esc-{uuid4()}",
                "sender_identifier": "user@example.com",
                "content": "Please let me speak to a human agent right now.",
            },
        )
        assert r1.status_code == 200
        assert r1.json()["ingested"] == 1
        assert fake_db.conversations[0].status == "escalated"
        assert fake_db.conversations[0].ai_paused is True
        assert len(fake_db.escalations) == 1
        assert fake_db.escalations[0].status == "open"
        assert fake_db.escalations[0].priority == "high"
        assert any(e.action == "conversation.escalated" for e in fake_db.audit_events)
    finally:
        app.dependency_overrides.clear()
