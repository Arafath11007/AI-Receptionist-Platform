"""Async integration test suite against live PostgreSQL.

Gated by RUN_INTEGRATION_TESTS=1.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.session import async_session_factory
from app.main import app
from app.models.inbox import Conversation, Customer


@pytest.mark.skipif(
    os.getenv("RUN_INTEGRATION_TESTS") != "1",
    reason="Requires live PostgreSQL",
)
@pytest.mark.asyncio
async def test_full_api_flow_postgres() -> None:
    """Test register, login, service/resource, booking, 409 conflict, and inbox takeover/resume."""
    unique = uuid4().hex[:8]
    email = f"owner-{unique}@example.com"
    password = "StrongPassword123!"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Register
        reg_resp = await client.post(
            "/api/v1/auth/register",
            json={
                "tenant_name": f"Clinic {unique}",
                "email": email,
                "password": password,
                "full_name": "Test Owner",
                "branch_name": "Main Branch",
                "timezone": "UTC",
            },
        )
        assert reg_resp.status_code == 201, reg_resp.text
        reg_data = reg_resp.json()
        tenant_id = UUID(reg_data["user"]["tenant_id"])

        # 2. Login
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_resp.status_code == 200, login_resp.text
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Create service
        svc_resp = await client.post(
            "/api/v1/catalogue/services",
            headers=headers,
            json={
                "name": "Initial Consultation",
                "description": "30-minute consultation",
                "duration_minutes": 30,
                "price_cents": 5000,
                "currency": "USD",
            },
        )
        assert svc_resp.status_code == 201, svc_resp.text
        service_id = svc_resp.json()["id"]

        # 4. Create resource
        res_resp = await client.post(
            "/api/v1/catalogue/resources",
            headers=headers,
            json={
                "name": "Dr. Smith",
                "resource_type": "staff",
            },
        )
        assert res_resp.status_code == 201, res_resp.text
        resource_id = res_resp.json()["id"]

        # 5. Create booking
        start_at = (datetime.now(UTC) + timedelta(days=1)).replace(
            hour=10, minute=0, second=0, microsecond=0
        )
        booking_resp = await client.post(
            "/api/v1/bookings",
            headers=headers,
            json={
                "service_id": service_id,
                "resource_id": resource_id,
                "start_at": start_at.isoformat(),
                "notes": "First visit",
            },
        )
        assert booking_resp.status_code == 201, booking_resp.text
        assert booking_resp.json()["status"] == "confirmed"

        # 6. Double-booking -> 409 Conflict
        conflict_resp = await client.post(
            "/api/v1/bookings",
            headers=headers,
            json={
                "service_id": service_id,
                "resource_id": resource_id,
                "start_at": start_at.isoformat(),
            },
        )
        assert conflict_resp.status_code == 409, conflict_resp.text

        # 7. Seed a conversation and test inbox takeover & resume AI
        async with async_session_factory() as session:
            customer = Customer(
                tenant_id=tenant_id,
                full_name="Jane Doe",
                phone=f"+1555{unique[:7]}",
            )
            session.add(customer)
            await session.flush()

            conversation = Conversation(
                tenant_id=tenant_id,
                customer_id=customer.id,
                channel="sms",
                status="open",
                ai_paused=False,
            )
            session.add(conversation)
            await session.commit()
            conversation_id = str(conversation.id)

        takeover_resp = await client.post(
            f"/api/v1/inbox/conversations/{conversation_id}/takeover",
            headers=headers,
        )
        assert takeover_resp.status_code == 200, takeover_resp.text
        assert takeover_resp.json()["ai_paused"] is True

        resume_resp = await client.post(
            f"/api/v1/inbox/conversations/{conversation_id}/resume-ai",
            headers=headers,
        )
        assert resume_resp.status_code == 200, resume_resp.text
        assert resume_resp.json()["ai_paused"] is False
