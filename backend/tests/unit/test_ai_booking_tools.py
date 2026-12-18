from datetime import UTC, date, datetime, time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.deps import get_tenant_id
from app.db.session import get_db
from app.main import app
from app.services.ai.booking_tools import (
    check_availability_tool,
    create_booking_tool,
    extract_booking_params,
    is_availability_intent,
    is_confirm_booking_intent,
    parse_target_date,
)
from app.services.ai.orchestrator import AIOrchestrator


def _scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


def _scalars_result(values):
    result = MagicMock()
    scalars = MagicMock()
    scalars.all.return_value = values
    result.scalars.return_value = scalars
    return result


def test_intent_and_date_parsing():
    assert is_availability_intent("Do you have any available slots tomorrow?")
    assert not is_availability_intent("What is your refund policy?")
    assert is_confirm_booking_intent("Please confirm booking for this slot")
    assert parse_target_date("Check slots for 2026-12-20") == date(2026, 12, 20)
    assert parse_target_date("Any openings today?", today=date(2026, 12, 17)) == date(2026, 12, 17)
    assert parse_target_date(
        "Any openings tomorrow?", today=date(2026, 12, 17)
    ) == date(2026, 12, 18)


def test_extract_booking_params():
    sid = uuid4()
    rid = uuid4()
    params = extract_booking_params(
        f"confirm booking service {sid} resource {rid} at 2026-12-20T10:00:00Z"
    )
    assert params is not None
    assert params["service_id"] == sid
    assert params["resource_id"] == rid
    assert params["start_at"] == datetime(2026, 12, 20, 10, 0, tzinfo=UTC)


def test_orchestrator_includes_valid_extra_tool_calls():
    orchestrator = AIOrchestrator()
    resp = orchestrator.process_message(
        tenant_id=uuid4(),
        conversation_id=None,
        user_message="What slots are available?",
        knowledge_snippets=["Available slots on 2026-12-20: Consultation at 10:00."],
        extra_tool_calls=[
            {"tool": "check_availability", "slots": [{"start_at": "2026-12-20T10:00:00+00:00"}]},
            {"tool": "disallowed_tool", "foo": "bar"},
        ],
    )
    tools = [tc["tool"] for tc in resp.tool_calls]
    assert "check_availability" in tools
    assert "disallowed_tool" not in tools


async def test_check_availability_tool_returns_real_slots():
    tenant_id = uuid4()
    service = SimpleNamespace(
        id=uuid4(),
        name="Consultation",
        duration_minutes=30,
        buffer_before_minutes=0,
        buffer_after_minutes=0,
        slot_step_minutes=30,
        is_active=True,
    )
    resource = SimpleNamespace(
        id=uuid4(),
        name="Dr. Smith",
        max_concurrent_bookings=1,
        is_active=True,
    )
    target_date = date(2026, 12, 21)  # Monday (weekday=0)
    schedule = SimpleNamespace(
        day_of_week=0,
        is_available=True,
        start_time=time(9, 0),
        end_time=time(10, 0),
    )

    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            _scalar_result(SimpleNamespace(id=tenant_id, timezone="UTC")),
            _scalars_result([service]),
            _scalars_result([resource]),
            _scalars_result([schedule]),
            _scalars_result([]),
            _scalars_result([]),
            _scalar_result(None),
        ]
    )

    slots = await check_availability_tool(db=db, tenant_id=tenant_id, target_date=target_date)
    assert len(slots) == 2
    assert slots[0]["service_name"] == "Consultation"
    assert slots[0]["resource_name"] == "Dr. Smith"
    assert slots[0]["start_at"] == "2026-12-21T09:00:00+00:00"
    assert slots[1]["start_at"] == "2026-12-21T09:30:00+00:00"


async def test_create_booking_tool_overlap_and_success():
    tenant_id = uuid4()
    service_id = uuid4()
    resource_id = uuid4()
    service = SimpleNamespace(id=service_id, duration_minutes=30, is_active=True)
    resource = SimpleNamespace(id=resource_id, is_active=True)
    start_at = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)

    # Overlap case
    existing = SimpleNamespace(
        start_at=datetime(2026, 12, 21, 9, 0, tzinfo=UTC),
        end_at=datetime(2026, 12, 21, 9, 30, tzinfo=UTC),
        status="confirmed",
    )
    db_overlap = AsyncMock()
    db_overlap.execute = AsyncMock(
        side_effect=[
            _scalar_result(service),
            _scalar_result(resource),
            _scalars_result([existing]),
        ]
    )
    overlap_res = await create_booking_tool(
        db=db_overlap,
        tenant_id=tenant_id,
        service_id=service_id,
        resource_id=resource_id,
        start_at=start_at,
    )
    assert overlap_res == {"error": "slot_unavailable"}

    # Success case
    db_ok = AsyncMock()
    db_ok.execute = AsyncMock(
        side_effect=[
            _scalar_result(service),
            _scalar_result(resource),
            _scalars_result([]),
        ]
    )
    db_ok.add = MagicMock()
    db_ok.commit = AsyncMock()

    async def _refresh(obj):
        obj.id = uuid4()

    db_ok.refresh = AsyncMock(side_effect=_refresh)
    ok_res = await create_booking_tool(
        db=db_ok,
        tenant_id=tenant_id,
        service_id=service_id,
        resource_id=resource_id,
        start_at=start_at,
    )
    assert "booking_id" in ok_res
    assert ok_res["status"] == "confirmed"


def test_ai_simulate_returns_check_availability_in_tool_calls():
    tenant_id = uuid4()
    service = SimpleNamespace(
        id=uuid4(),
        name="Consultation",
        duration_minutes=30,
        buffer_before_minutes=0,
        buffer_after_minutes=0,
        slot_step_minutes=30,
        is_active=True,
    )
    resource = SimpleNamespace(
        id=uuid4(),
        name="Dr. Smith",
        max_concurrent_bookings=1,
        is_active=True,
    )
    schedule = SimpleNamespace(
        day_of_week=0,
        is_available=True,
        start_time=time(9, 0),
        end_time=time(10, 0),
    )

    knowledge_rows = MagicMock()
    knowledge_rows.all.return_value = []

    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            knowledge_rows,
            _scalar_result(SimpleNamespace(id=tenant_id, timezone="UTC")),
            _scalars_result([service]),
            _scalars_result([resource]),
            _scalars_result([schedule]),
            _scalars_result([]),
            _scalars_result([]),
            _scalar_result(None),
        ]
    )

    async def _override_get_db():
        yield db

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_tenant_id] = lambda: tenant_id
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/ai/simulate",
            json={"message": "What slots are available on 2026-12-21?"},
        )
        assert resp.status_code == 200
        data = resp.json()
        avail_tools = [tc for tc in data["tool_calls"] if tc.get("tool") == "check_availability"]
        assert len(avail_tools) == 1
        assert len(avail_tools[0]["slots"]) == 2
        assert avail_tools[0]["slots"][0]["service_name"] == "Consultation"
    finally:
        app.dependency_overrides.clear()
