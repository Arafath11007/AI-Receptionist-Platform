from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.deps import get_current_user, get_tenant_id
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent
from app.models.booking import Booking
from app.models.inbox import Conversation, Customer
from app.models.tenancy import User


def _dt(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 17, hour, minute, tzinfo=UTC)


def _make_db_session(execute_results: list[object]) -> tuple[MagicMock, list[object]]:
    added: list[object] = []
    db = MagicMock()
    results_iter = iter(execute_results)

    async def _execute(_stmt: object) -> MagicMock:
        val = next(results_iter)
        res = MagicMock()
        if isinstance(val, list):
            res.scalars.return_value.all.return_value = val
            res.scalar_one_or_none.return_value = val[0] if val else None
        else:
            res.scalar_one_or_none.return_value = val
        return res

    def _add(obj: object) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = _dt(8)
        added.append(obj)

    db.execute = AsyncMock(side_effect=_execute)
    db.add = MagicMock(side_effect=_add)
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db, added


def test_list_customers_supports_q_and_consent_status() -> None:
    tenant_id = uuid4()
    customer = Customer(
        id=uuid4(),
        tenant_id=tenant_id,
        full_name="Alice Smith",
        phone="+15551234567",
        email="alice@example.com",
        external_ids_json={},
        consent_status="opted_in",
        created_at=_dt(9),
    )
    db, _ = _make_db_session([[customer]])

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.get("/api/v1/customers", params={"q": "alice", "consent_status": "opted_in"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["full_name"] == "Alice Smith"
        assert data[0]["consent_status"] == "opted_in"
    finally:
        app.dependency_overrides.clear()


def test_create_customer_writes_audit_event() -> None:
    tenant_id = uuid4()
    user = User(
        id=uuid4(),
        tenant_id=tenant_id,
        email="staff@example.com",
        role="staff",
        is_active=True,
        created_at=_dt(8),
    )
    db, added = _make_db_session([])

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/customers",
            json={
                "full_name": "  Bob Jones ",
                "phone": " +15550001111 ",
                "email": "BOB@Example.COM ",
                "consent_status": "opted_in",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["full_name"] == "Bob Jones"
        assert data["phone"] == "+15550001111"
        assert data["email"] == "bob@example.com"
        assert data["consent_status"] == "opted_in"

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "customer.created"
        assert audit_events[0].tenant_id == tenant_id
        assert audit_events[0].actor_user_id == user.id
        assert audit_events[0].resource_type == "customer"
        assert audit_events[0].resource_id == data["id"]
    finally:
        app.dependency_overrides.clear()


def test_update_customer_writes_audit_event() -> None:
    tenant_id = uuid4()
    customer_id = uuid4()
    user = User(
        id=uuid4(),
        tenant_id=tenant_id,
        email="staff@example.com",
        role="staff",
        is_active=True,
        created_at=_dt(8),
    )
    customer = Customer(
        id=customer_id,
        tenant_id=tenant_id,
        full_name="Old Name",
        phone="+15550000000",
        email="old@example.com",
        external_ids_json={},
        consent_status="unknown",
        created_at=_dt(8),
    )
    db, added = _make_db_session([customer])

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.patch(
            f"/api/v1/customers/{customer_id}",
            json={
                "full_name": "New Name",
                "email": "NEW@Example.COM",
                "consent_status": "opted_out",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["full_name"] == "New Name"
        assert data["email"] == "new@example.com"
        assert data["phone"] == "+15550000000"
        assert data["consent_status"] == "opted_out"

        audit_events = [obj for obj in added if isinstance(obj, AuditEvent)]
        assert len(audit_events) == 1
        assert audit_events[0].action == "customer.updated"
        assert audit_events[0].tenant_id == tenant_id
        assert audit_events[0].actor_user_id == user.id
        assert audit_events[0].resource_id == str(customer_id)
        assert audit_events[0].metadata_json["updated_fields"] == [
            "consent_status",
            "email",
            "full_name",
        ]
    finally:
        app.dependency_overrides.clear()


def test_update_customer_not_found() -> None:
    tenant_id = uuid4()
    user = User(
        id=uuid4(),
        tenant_id=tenant_id,
        email="staff@example.com",
        role="staff",
        is_active=True,
        created_at=_dt(8),
    )
    db, _ = _make_db_session([None])

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.patch(
            f"/api/v1/customers/{uuid4()}",
            json={"full_name": "Ghost"},
        )
        assert resp.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_get_inbox_customer_detail_includes_bookings() -> None:
    tenant_id = uuid4()
    customer_id = uuid4()
    service_id = uuid4()
    resource_id = uuid4()
    booking_id = uuid4()

    customer = Customer(
        id=customer_id,
        tenant_id=tenant_id,
        full_name="Alice Smith",
        phone="+15551234567",
        email="alice@example.com",
        external_ids_json={},
        consent_status="opted_in",
        created_at=_dt(8),
    )
    conversation = Conversation(
        id=uuid4(),
        tenant_id=tenant_id,
        customer_id=customer_id,
        channel="whatsapp",
        status="open",
        ai_paused=False,
        last_message_at=_dt(9),
        created_at=_dt(8),
    )
    booking = Booking(
        id=booking_id,
        tenant_id=tenant_id,
        customer_id=customer_id,
        service_id=service_id,
        resource_id=resource_id,
        start_at=_dt(10),
        end_at=_dt(11),
        status="confirmed",
        sync_status="synced",
        created_at=_dt(8),
    )
    db, _ = _make_db_session([customer, [conversation], [booking]])

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.get(f"/api/v1/inbox/customers/{customer_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == str(customer_id)
        assert len(data["conversations"]) == 1
        assert len(data["bookings"]) == 1
        b = data["bookings"][0]
        assert b["id"] == str(booking_id)
        assert b["service_id"] == str(service_id)
        assert b["resource_id"] == str(resource_id)
        assert b["status"] == "confirmed"
    finally:
        app.dependency_overrides.clear()


def test_customer_tags_and_internal_notes() -> None:
    from types import SimpleNamespace
    from fastapi import FastAPI
    from app.api.v1.inbox import router as inbox_router

    app = FastAPI()
    app.include_router(inbox_router, prefix="/api/v1")

    tenant_id = uuid4()
    user = SimpleNamespace(id=uuid4(), tenant_id=tenant_id, role="owner", is_active=True)

    c1 = SimpleNamespace(
        id=uuid4(),
        tenant_id=tenant_id,
        full_name="Alice VIP",
        phone="+15551112222",
        email="alice@example.com",
        external_ids_json={},
        consent_status="opted_in",
        tags=["VIP", "Allergy"],
        internal_notes="Prefers morning slots",
        created_at=datetime.now(UTC),
    )

    class _FakeScalarResult:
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
            return _FakeScalarResult([c1])

        def add(self, obj):
            pass

        async def commit(self):
            pass

        async def refresh(self, obj):
            pass

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: _FakeDB()

    with TestClient(app) as client:
        # Filter by tag (happy path)
        res = client.get("/api/v1/customers?tag=vip")
        assert res.status_code == 200
        assert len(res.json()) == 1
        assert res.json()[0]["tags"] == ["VIP", "Allergy"]

        # Filter by non-matching tag (edge case)
        res_empty = client.get("/api/v1/customers?tag=nonexistent")
        assert res_empty.status_code == 200
        assert res_empty.json() == []

        # Update tags & internal_notes with duplicates/whitespace (edge case)
        res_patch = client.patch(
            f"/api/v1/customers/{c1.id}",
            json={"tags": ["  VIP ", "vip", "", "FollowUp"], "internal_notes": "  Updated note  "},
        )
        assert res_patch.status_code == 200
        assert res_patch.json()["tags"] == ["VIP", "FollowUp"]
        assert res_patch.json()["internal_notes"] == "Updated note"
