import logging
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.core.logging import PIIRedactionFilter
from app.core.rate_limit import rate_limit_dependency
from app.core.revocation import is_token_revoked, revoke_token
from app.core.security import create_access_token, create_refresh_token, decode_token


def test_tokens_include_unique_jti() -> None:
    user_id = uuid4()
    tenant_id = uuid4()

    access_1 = create_access_token(subject=user_id, tenant_id=tenant_id, role="owner")
    access_2 = create_access_token(subject=user_id, tenant_id=tenant_id, role="owner")
    refresh_1 = create_refresh_token(subject=user_id, tenant_id=tenant_id, role="owner")
    refresh_2 = create_refresh_token(subject=user_id, tenant_id=tenant_id, role="owner")

    claims_a1 = decode_token(access_1, expected_type="access")
    claims_a2 = decode_token(access_2, expected_type="access")
    claims_r1 = decode_token(refresh_1, expected_type="refresh")
    claims_r2 = decode_token(refresh_2, expected_type="refresh")

    assert claims_a1["jti"]
    assert claims_a1["jti"] != claims_a2["jti"]
    assert claims_r1["jti"]
    assert claims_r1["jti"] != claims_r2["jti"]


@pytest.mark.asyncio
async def test_revoke_and_check_token_with_redis() -> None:
    mock_redis = MagicMock()
    mock_redis.setex = AsyncMock(return_value=True)
    mock_redis.exists = AsyncMock(return_value=1)
    mock_redis.aclose = AsyncMock()

    with patch("app.core.revocation._get_redis_client", return_value=mock_redis):
        await revoke_token("abc123", int(time.time()) + 300)
        assert await is_token_revoked("abc123") is True

    mock_redis.setex.assert_awaited_once()
    mock_redis.exists.assert_awaited_once_with("revoked_jti:abc123")
    assert mock_redis.aclose.await_count == 2


@pytest.mark.asyncio
async def test_revocation_fails_open_when_redis_unreachable() -> None:
    mock_redis = MagicMock()
    mock_redis.setex = AsyncMock(side_effect=ConnectionError("Redis down"))
    mock_redis.exists = AsyncMock(side_effect=ConnectionError("Redis down"))
    mock_redis.aclose = AsyncMock()

    with patch("app.core.revocation._get_redis_client", return_value=mock_redis):
        await revoke_token("abc123", int(time.time()) + 300)
        assert await is_token_revoked("abc123") is False


@pytest.mark.asyncio
async def test_rate_limit_returns_429_with_retry_after() -> None:
    mock_redis = MagicMock()
    mock_redis.incr = AsyncMock(side_effect=[1, 2, 3])
    mock_redis.expire = AsyncMock(return_value=True)
    mock_redis.ttl = AsyncMock(return_value=42)
    mock_redis.aclose = AsyncMock()

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/login",
        "headers": [],
        "client": ("127.0.0.1", 12345),
    }
    request = Request(scope)
    dep = rate_limit_dependency(limit=2, window_seconds=60)

    with patch("app.core.rate_limit._get_redis_client", return_value=mock_redis):
        await dep(request)
        await dep(request)
        with pytest.raises(HTTPException) as exc_info:
            await dep(request)

    assert exc_info.value.status_code == 429
    assert exc_info.value.headers == {"Retry-After": "42"}


@pytest.mark.asyncio
async def test_rate_limit_fails_open_when_redis_unreachable() -> None:
    mock_redis = MagicMock()
    mock_redis.incr = AsyncMock(side_effect=ConnectionError("Redis down"))
    mock_redis.aclose = AsyncMock()

    request = SimpleNamespace(
        url=SimpleNamespace(path="/api/v1/auth/login"),
        client=SimpleNamespace(host="127.0.0.1"),
    )
    dep = rate_limit_dependency(limit=1, window_seconds=60)

    with patch("app.core.rate_limit._get_redis_client", return_value=mock_redis):
        await dep(request)  # type: ignore[arg-type]


def test_pii_redaction_filter_masks_sensitive_fields() -> None:
    log_filter = PIIRedactionFilter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=(
            "Login attempt password=supersecret access_token=tok_123 "
            "refresh_token=ref_456 Authorization: Bearer jwt_789 api_key=key_000"
        ),
        args=({"password": "hidden", "api_key": "secret-key", "user": "alice"},),
        exc_info=None,
    )

    assert log_filter.filter(record) is True
    assert "supersecret" not in record.msg
    assert "tok_123" not in record.msg
    assert "ref_456" not in record.msg
    assert "jwt_789" not in record.msg
    assert "key_000" not in record.msg
    assert "[REDACTED]" in record.msg

    redacted_dict = record.args
    assert isinstance(redacted_dict, dict)
    assert redacted_dict["password"] == "[REDACTED]"
    assert redacted_dict["api_key"] == "[REDACTED]"
    assert redacted_dict["user"] == "alice"
