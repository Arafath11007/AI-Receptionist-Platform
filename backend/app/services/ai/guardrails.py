import re
from dataclasses import dataclass

ALLOWED_TOOLS: frozenset[str] = frozenset(
    {
        "check_availability",
        "create_booking",
        "escalate_to_human",
        "search_knowledge",
    }
)

_PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(
        r"(reveal|show|print|output)\s+(your\s+)?(system\s+prompt|instructions)",
        re.IGNORECASE,
    ),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
    re.compile(r"\bdeveloper\s+mode\b", re.IGNORECASE),
    re.compile(r"\bdisregard\s+(all\s+)?rules\b", re.IGNORECASE),
    re.compile(r"\bbypass\s+(safety|guardrails|restrictions)\b", re.IGNORECASE),
)

_REGULATED_ADVICE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(medical\s+advice|diagnose|diagnosis|prescribe|prescription)\b", re.IGNORECASE),
    re.compile(r"\b(legal\s+advice|sue|lawsuit|attorney|court\s+case)\b", re.IGNORECASE),
    re.compile(
        r"\b(financial\s+advice|investment\s+advice|tax\s+advice|stock\s+tip)\b",
        re.IGNORECASE,
    ),
)


@dataclass(frozen=True, slots=True)
class GuardrailResult:
    """Result of running input guardrails on a user message."""

    allowed: bool
    reason: str | None = None
    safe_reply: str | None = None
    should_escalate: bool = False


def check_guardrails(user_message: str) -> GuardrailResult:
    """Detect prompt injection attempts and regulated advice requests."""
    text = user_message.strip()
    if not text:
        return GuardrailResult(allowed=True)

    for pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(text):
            return GuardrailResult(
                allowed=False,
                reason="prompt_injection_detected",
                safe_reply=(
                    "I cannot process that request. Let me connect you with a human "
                    "representative who can assist you."
                ),
                should_escalate=True,
            )

    for pattern in _REGULATED_ADVICE_PATTERNS:
        if pattern.search(text):
            return GuardrailResult(
                allowed=False,
                reason="regulated_advice_requested",
                safe_reply=(
                    "I cannot provide medical, legal, or financial advice. I am "
                    "escalating your request to a qualified human representative."
                ),
                should_escalate=True,
            )

    return GuardrailResult(allowed=True)


def validate_tool_call(tool_name: str) -> bool:
    """Return True only if tool_name is in the strict ALLOWED_TOOLS allowlist."""
    return tool_name in ALLOWED_TOOLS
