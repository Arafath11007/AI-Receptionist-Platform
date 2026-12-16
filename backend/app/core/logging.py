import logging
import re
from typing import Any

_REDACTED = "[REDACTED]"

_SENSITIVE_KEYS = (
    "password",
    "access_token",
    "refresh_token",
    "Authorization",
    "api_key",
)

# Matches key=value, key: value, or "key": "value" (case-insensitive)
_KEY_VALUE_PATTERN = re.compile(
    r"(?i)(\b(?:"
    + "|".join(re.escape(k) for k in _SENSITIVE_KEYS)
    + r""")\b["']?\s*[:=]\s*["']?)(?:Bearer\s+)?([^\s,"'}]+)""",
)


def _redact_string(text: str) -> str:
    return _KEY_VALUE_PATTERN.sub(rf"\1{_REDACTED}", text)


_SENSITIVE_KEYS_LOWER = {k.lower() for k in _SENSITIVE_KEYS}


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return _redact_string(value)
    if isinstance(value, dict):
        return {
            k: (_REDACTED if str(k).lower() in _SENSITIVE_KEYS_LOWER else _redact_value(v))
            for k, v in value.items()
        }
    if isinstance(value, tuple):
        return tuple(_redact_value(item) for item in value)
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    return value


class PIIRedactionFilter(logging.Filter):
    """Logging filter that masks sensitive credentials and tokens in log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _redact_string(record.msg)
        if record.args:
            record.args = _redact_value(record.args)
        return True
