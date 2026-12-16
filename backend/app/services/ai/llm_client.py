from typing import Any

import httpx

from app.core.config import get_settings

DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful, concise AI receptionist. Answer the caller's question "
    "using only the provided knowledge base context when available. If the "
    "context does not contain the answer, politely offer to check availability "
    "or connect them with the team."
)

FALLBACK_NO_CONTEXT_REPLY = (
    "Thank you for your message. I don't have specific details on that in "
    "our knowledge base, but I can help check availability or connect you "
    "with our team."
)


class LLMClient:
    """Client for generating receptionist replies via Gemini REST API or deterministic fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float = 15.0,
    ) -> None:
        settings = get_settings()
        self.api_key = settings.GEMINI_API_KEY if api_key is None else api_key
        self.model = settings.LLM_MODEL if model is None else model
        self.timeout = timeout

    def _fallback_reply(self, context_chunks: list[str] | None = None) -> str:
        """Return a deterministic grounded response when no LLM API key is configured."""
        if context_chunks:
            return f"Based on our knowledge base: {context_chunks[0]}"
        return FALLBACK_NO_CONTEXT_REPLY

    def generate_reply(
        self,
        user_message: str,
        context_chunks: list[str] | None = None,
        system_prompt: str | None = None,
    ) -> str:
        """Generate a reply using Gemini REST API, falling back to deterministic output."""
        cleaned_chunks = [c.strip() for c in (context_chunks or []) if c and c.strip()]
        if not self.api_key:
            return self._fallback_reply(cleaned_chunks)

        prompt_parts = [f"User message: {user_message.strip()}"]
        if cleaned_chunks:
            joined_context = "\n\n".join(
                f"[{idx + 1}] {chunk}" for idx, chunk in enumerate(cleaned_chunks)
            )
            prompt_parts.insert(0, f"Knowledge base context:\n{joined_context}")

        payload: dict[str, Any] = {
            "systemInstruction": {
                "parts": [{"text": system_prompt or DEFAULT_SYSTEM_PROMPT}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": "\n\n".join(prompt_parts)}],
                }
            ],
        }
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    url,
                    params={"key": self.api_key},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
        except (httpx.HTTPError, ValueError):
            return self._fallback_reply(cleaned_chunks)

        candidates = data.get("candidates") or []
        if not candidates:
            return self._fallback_reply(cleaned_chunks)

        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts).strip()
        return text or self._fallback_reply(cleaned_chunks)
