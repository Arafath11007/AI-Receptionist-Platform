from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.deps import get_tenant_id
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditEvent
from app.models.booking import Booking
from app.workers.tasks import dispatch_booking_reminders


def _make_booking(
    *,
    start_at: datetime,
    status: str = "confirmed",
    reminder_24h_sent_at: datetime | None = None,
    reminder_2h_sent_at: datetime | None = None,
) -> Booking:
    return Booking(
        id=uuid4(),
        tenant_id=uuid4(),
        service_id=uuid4(),
        resource_id=uuid4(),
        start_at=start_at,
        end_at=start_at + timedelta(hours=1),
        status=status,
        sync_status="synced",
        reminder_24h_sent_at=reminder_24h_sent_at,
        reminder_2h_sent_at=reminder_2h_sent_at,
    )


@pytest.mark.asyncio
async def test_dispatch_booking_reminders_sends_and_skips_opted_out() -> None:
    now = datetime(2026, 12, 18, 10, 0, tzinfo=UTC)

    booking_24h = _make_booking(start_at=now + timedelta(hours=12))
    booking_opted_out = _make_booking(start_at=now + timedelta(hours=10))
    booking_2h = _make_booking(
        start_at=now + timedelta(hours=1),
        reminder_24h_sent_at=now - timedelta(hours=20),
    )

    result_24h = MagicMock()
    result_24h.all.return_value = [
        (booking_24h, "opted_in", None),
        (booking_opted_out, "opted_out", None),
    ]
    result_2h = MagicMock()
    result_2h.all.return_value = [
        (booking_2h, None, None),
    ]

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[result_24h, result_2h])
    db.commit = AsyncMock()

    summary = await dispatch_booking_reminders(db, now=now)

    assert summary == {"sent_24h": 1, "sent_2h": 1, "skipped_opted_out": 1}
    assert booking_24h.reminder_24h_sent_at == now
    assert booking_opted_out.reminder_24h_sent_at is None
    assert booking_2h.reminder_2h_sent_at == now
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_send_booking_reminder_endpoint_records_audit_event() -> None:
    tenant_id = uuid4()
    booking_id = uuid4()
    booking = SimpleNamespace(id=booking_id, tenant_id=tenant_id)

    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = booking

    db = AsyncMock()
    db.execute = AsyncMock(return_value=execute_result)
    db.add = MagicMock()
    db.commit = AsyncMock()

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            response = await client.post(f"/api/v1/bookings/{booking_id}/send-reminder")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "booking_id": str(booking_id)}
    db.add.assert_called_once()
    audit_event = db.add.call_args.args[0]
    assert isinstance(audit_event, AuditEvent)
    assert audit_event.action == "booking.reminder_sent"
    assert audit_event.tenant_id == tenant_id
    assert audit_event.resource_id == str(booking_id)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_send_booking_reminder_endpoint_not_found() -> None:
    tenant_id = uuid4()
    booking_id = uuid4()

    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = None

    db = AsyncMock()
    db.execute = AsyncMock(return_value=execute_result)

    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    app.dependency_overrides[get_db] = lambda: db
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            response = await client.post(f"/api/v1/bookings/{booking_id}/send-reminder")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "BOOKING_NOT_FOUND"


@pytest.mark.asyncio
async def test_dispatch_booking_reminders_sends_whatsapp_when_connected() -> None:
    now = datetime(2026, 12, 18, 10, 0, tzinfo=UTC)
    booking_24h = _make_booking(start_at=now + timedelta(hours=12))

    result_24h = MagicMock()
    result_24h.all.return_value = [
        (booking_24h, "opted_in", "+15551234567"),
    ]
    conn = SimpleNamespace(
        tenant_id=booking_24h.tenant_id,
        channel="whatsapp",
        is_enabled=True,
        config_json={
            "app_secret": "sec",
            "access_token": "tok",
            "phone_number_id": "pnid",
        },
    )
    conn_result = MagicMock()
    conn_result.scalar_one_or_none.return_value = conn

    result_2h = MagicMock()
    result_2h.all.return_value = []

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[result_24h, conn_result, result_2h])
    db.commit = AsyncMock()

    with patch("app.workers.tasks.WhatsAppAdapter") as mock_adapter_cls:
        mock_adapter = MagicMock()
        mock_adapter.send_message = AsyncMock(return_value="wamid.123")
        mock_adapter_cls.return_value = mock_adapter

        summary = await dispatch_booking_reminders(db, now=now)

    assert summary == {"sent_24h": 1, "sent_2h": 0, "skipped_opted_out": 0}
    assert booking_24h.reminder_24h_sent_at == now
    mock_adapter_cls.assert_called_once_with(
        app_secret="sec",
        access_token="tok",
        phone_number_id="pnid",
    )
    mock_adapter.send_message.assert_awaited_once()
    sent_msg = mock_adapter.send_message.call_args.args[0]
    assert sent_msg.recipient_identifier == "+15551234567"
    assert "24h" in sent_msg.content
    assert sent_msg.metadata == conn.config_json
    db.commit.assert_awaited_once()
