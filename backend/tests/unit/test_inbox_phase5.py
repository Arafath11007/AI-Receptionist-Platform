from collections.abc import AsyncGenerator
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.core.deps import get_current_user, get_tenant_id
from app.db.base import utcnow
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent
from app.models.inbox import Conversation, Customer, Escalation, Message
from app.models.tenancy import User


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
    """In-memory AsyncSession stub for Phase 5 Unified Inbox unit tests."""

    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.customers: dict[UUID, Customer] = {}
        self.conversations: dict[UUID, Conversation] = {}
        self.messages: dict[UUID, Message] = {}
        self.escalations: dict[UUID, Escalation] = {}
        self.audit_events: list[AuditEvent] = []

    def add(self, obj: Any) -> None:
        now = utcnow()
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now

        if isinstance(obj, User):
            self.users[obj.id] = obj
        elif isinstance(obj, Customer):
            self.customers[obj.id] = obj
        elif isinstance(obj, Conversation):
            self.conversations[obj.id] = obj
        elif isinstance(obj, Message):
            self.messages[obj.id] = obj
        elif isinstance(obj, Escalation):
            self.escalations[obj.id] = obj
        elif isinstance(obj, AuditEvent):
            self.audit_events.append(obj)

    async def commit(self) -> None:
        return None

    async def refresh(self, obj: Any) -> None:
        return None

    async def execute(self, stmt: Any) -> _FakeResult:
        sql = str(stmt)
        params = stmt.compile().params
        tenant_id = next((v for k, v in params.items() if "tenant_id" in k), None)

        if "FROM customers" in sql:
            cust_id = next((v for k, v in params.items() if k.startswith("id")), None)
            items = [
                c
                for c in self.customers.values()
                if (tenant_id is None or c.tenant_id == tenant_id)
                and (cust_id is None or c.id == cust_id)
            ]
            return _FakeResult(items)

        if "FROM users" in sql:
            user_id = next((v for k, v in params.items() if k.startswith("id")), None)
            items = [
                u
                for u in self.users.values()
                if (tenant_id is None or u.tenant_id == tenant_id)
                and (user_id is None or u.id == user_id)
            ]
            return _FakeResult(items)

        if "FROM escalations" in sql:
            esc_id = next((v for k, v in params.items() if k.startswith("id")), None)
            conv_id = next((v for k, v in params.items() if "conversation_id" in k), None)
            items = [
                e
                for e in self.escalations.values()
                if (tenant_id is None or e.tenant_id == tenant_id)
                and (esc_id is None or e.id == esc_id)
                and (conv_id is None or e.conversation_id == conv_id)
            ]
            return _FakeResult(items)

        if "FROM messages" in sql:
            conv_id = next((v for k, v in params.items() if "conversation_id" in k), None)
            items = [
                m
                for m in self.messages.values()
                if (tenant_id is None or m.tenant_id == tenant_id)
                and (conv_id is None or m.conversation_id == conv_id)
            ]
            return _FakeResult(items)

        if "FROM conversations" in sql:
            conv_id = next((v for k, v in params.items() if k.startswith("id")), None)
            cust_id = next((v for k, v in params.items() if "customer_id" in k), None)
            search_param = next(
                (v for k, v in params.items() if "full_name" in k or "ilike" in k.lower()),
                None,
            )
            items = [
                c
                for c in self.conversations.values()
                if (tenant_id is None or c.tenant_id == tenant_id)
                and (conv_id is None or c.id == conv_id)
                and (cust_id is None or c.customer_id == cust_id)
            ]
            if search_param is not None:
                needle = str(search_param).strip("%").lower()
                items = [
                    c
                    for c in items
                    if (cust := self.customers.get(c.customer_id)) is not None
                    and (
                        needle in (cust.full_name or "").lower()
                        or needle in (cust.phone or "").lower()
                        or needle in (cust.email or "").lower()
                    )
                ]
            return _FakeResult(items)

        return _FakeResult([])


def test_inbox_phase5_endpoints_and_audit_events() -> None:
    """Verify Phase 5 inbox endpoints, search, escalation resolve, customer, and audit events."""
    fake_db = _FakeAsyncSession()
    tenant_id = uuid4()
    other_tenant_id = uuid4()
    staff = User(
        id=uuid4(),
        tenant_id=tenant_id,
        email="frontdesk@clinica.test",
        role="staff",
    )
    teammate = User(
        id=uuid4(),
        tenant_id=tenant_id,
        email="manager@clinica.test",
        role="admin",
    )
    fake_db.add(staff)
    fake_db.add(teammate)

    customer = Customer(
        id=uuid4(),
        tenant_id=tenant_id,
        full_name="Alice Johnson",
        phone="+15551234567",
        email="alice@example.com",
        external_ids_json={},
        consent_status="unknown",
    )
    other_customer = Customer(
        id=uuid4(),
        tenant_id=other_tenant_id,
        full_name="Bob Other",
        phone="+15559999999",
        external_ids_json={},
    )
    fake_db.add(customer)
    fake_db.add(other_customer)

    conv = Conversation(
        id=uuid4(),
        tenant_id=tenant_id,
        customer_id=customer.id,
        channel="whatsapp",
        status="escalated",
        ai_paused=False,
        last_message_at=utcnow(),
    )
    other_conv = Conversation(
        id=uuid4(),
        tenant_id=other_tenant_id,
        customer_id=other_customer.id,
        channel="sms",
        status="open",
        ai_paused=False,
        last_message_at=utcnow(),
    )
    fake_db.add(conv)
    fake_db.add(other_conv)

    fake_db.add(
        Message(
            tenant_id=tenant_id,
            conversation_id=conv.id,
            sender_type="customer",
            content="Need to speak with a human",
            metadata_json={},
        )
    )
    escalation = Escalation(
        id=uuid4(),
        tenant_id=tenant_id,
        conversation_id=conv.id,
        reason="Customer requested human",
        priority="high",
        status="open",
    )
    fake_db.add(escalation)

    async def _override_get_db() -> AsyncGenerator[_FakeAsyncSession, None]:
        yield fake_db

    async def _override_current_user() -> User:
        return staff

    async def _override_tenant_id() -> UUID:
        return tenant_id

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _override_current_user
    app.dependency_overrides[get_tenant_id] = _override_tenant_id

    try:
        with TestClient(app) as client:
            # 1. Search conversations by customer name
            search_resp = client.get("/api/v1/inbox/conversations", params={"q": "Alice"})
            assert search_resp.status_code == 200
            assert len(search_resp.json()) == 1
            assert search_resp.json()[0]["id"] == str(conv.id)

            no_match_resp = client.get("/api/v1/inbox/conversations", params={"q": "Bob"})
            assert no_match_resp.status_code == 200
            assert no_match_resp.json() == []

            # 2. List conversation messages
            msgs_resp = client.get(f"/api/v1/inbox/conversations/{conv.id}/messages")
            assert msgs_resp.status_code == 200
            assert len(msgs_resp.json()) == 1
            assert msgs_resp.json()[0]["content"] == "Need to speak with a human"

            # 3. Assign conversation
            assign_resp = client.patch(
                f"/api/v1/inbox/conversations/{conv.id}/assign",
                json={"assigned_user_id": str(teammate.id)},
            )
            assert assign_resp.status_code == 200
            assert assign_resp.json()["assigned_user_id"] == str(teammate.id)

            # 4. Update conversation status
            patch_resp = client.patch(
                f"/api/v1/inbox/conversations/{conv.id}",
                json={"status": "open"},
            )
            assert patch_resp.status_code == 200
            assert patch_resp.json()["status"] == "open"

            # 5. Takeover & Resume AI (writes AuditEvent records)
            takeover_resp = client.post(f"/api/v1/inbox/conversations/{conv.id}/takeover")
            assert takeover_resp.status_code == 200
            assert takeover_resp.json()["ai_paused"] is True

            # 6. Resolve escalation explicitly
            resolve_resp = client.post(f"/api/v1/escalations/{escalation.id}/resolve")
            assert resolve_resp.status_code == 200
            assert resolve_resp.json()["status"] == "resolved"
            assert resolve_resp.json()["resolved_by"] == str(staff.id)

            # 7. Resume AI
            resume_resp = client.post(f"/api/v1/inbox/conversations/{conv.id}/resume-ai")
            assert resume_resp.status_code == 200
            assert resume_resp.json()["ai_paused"] is False

            # 8. Customer profile & consent update
            cust_resp = client.get(f"/api/v1/inbox/customers/{customer.id}")
            assert cust_resp.status_code == 200
            assert cust_resp.json()["full_name"] == "Alice Johnson"
            assert len(cust_resp.json()["conversations"]) == 1

            consent_resp = client.patch(
                f"/api/v1/inbox/customers/{customer.id}/consent",
                json={"consent_status": "granted"},
            )
            assert consent_resp.status_code == 200
            assert consent_resp.json()["consent_status"] == "granted"

        actions = [ev.action for ev in fake_db.audit_events]
        assert "conversation.assigned" in actions
        assert "conversation.takeover" in actions
        assert "escalation.resolved" in actions
        assert "conversation.resume_ai" in actions
        assert "customer.consent_updated" in actions
    finally:
        app.dependency_overrides.clear()
