"""Unit tests for Redis background worker tasks."""

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.workers.tasks import enqueue_job, retry_pending_calendar_sync


@pytest.mark.asyncio
async def test_enqueue_job_serializes_payload_and_calls_lpush():
    mock_client = AsyncMock()
    mock_client.lpush.return_value = 1

    payload = {"event": "booking.created", "booking_id": "bk_123", "tenant_id": "tn_456"}

    with patch("app.workers.tasks.aioredis.from_url", return_value=mock_client) as mock_from_url:
        result = await enqueue_job("redis://localhost:6379/0", "jobs:default", payload)

    assert result == 1
    mock_from_url.assert_called_once_with("redis://localhost:6379/0", decode_responses=True)
    mock_client.lpush.assert_awaited_once_with("jobs:default", json.dumps(payload))
    mock_client.aclose.assert_awaited_once()


@pytest.mark.asyncio
async def test_retry_pending_calendar_sync_returns_retried_status():
    result = await retry_pending_calendar_sync(booking_id="bk_789", tenant_id="tn_012")

    assert result == {
        "status": "retried",
        "booking_id": "bk_789",
        "tenant_id": "tn_012",
    }
