from collections.abc import Sequence
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.services.ai.guardrails import check_guardrails, validate_tool_call
from app.services.ai.llm_client import LLMClient
from app.services.ai.rag import rank_chunks


class AIResponse(BaseModel):
    """Structured response produced by the AI orchestrator."""

    reply_text: str
    should_escalate: bool = False
    escalation_reason: str | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)


def chunk_text(content: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping chunks for knowledge retrieval."""
    cleaned = content.strip()
    if not cleaned:
        return []
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and < chunk_size")

    chunks: list[str] = []
    start = 0
    step = chunk_size - overlap
    while start < len(cleaned):
        end = start + chunk_size
        chunks.append(cleaned[start:end])
        if end >= len(cleaned):
            break
        start += step
    return chunks


class AIOrchestrator:
    """Coordinates guardrails, knowledge grounding, and structured AI responses."""

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or LLMClient()

    def process_message(
        self,
        tenant_id: UUID,
        conversation_id: UUID | None,
        user_message: str,
        knowledge_snippets: list[str] | None = None,
        query_embedding: Sequence[float] | None = None,
        chunk_embeddings: Sequence[Sequence[float]] | None = None,
        extra_tool_calls: list[dict[str, Any]] | None = None,
    ) -> AIResponse:
        """Process a user message with guardrails and optional knowledge snippets."""
        _ = (tenant_id, conversation_id)
        guardrail = check_guardrails(user_message)
        if not guardrail.allowed:
            tool_calls: list[dict[str, Any]] = []
            if validate_tool_call("escalate_to_human"):
                tool_calls.append(
                    {
                        "tool": "escalate_to_human",
                        "reason": guardrail.reason,
                    }
                )
            return AIResponse(
                reply_text=guardrail.safe_reply or "I cannot assist with that request.",
                should_escalate=guardrail.should_escalate,
                escalation_reason=guardrail.reason,
                tool_calls=tool_calls,
                citations=[],
            )

        top_citations = rank_chunks(
            user_message,
            knowledge_snippets or [],
            top_k=3,
            query_embedding=query_embedding,
            chunk_embeddings=chunk_embeddings,
        )
        reply_text = self.llm_client.generate_reply(
            user_message=user_message,
            context_chunks=top_citations,
        )

        valid_extra_tools = [
            tc
            for tc in (extra_tool_calls or [])
            if isinstance(tc.get("tool"), str) and validate_tool_call(tc["tool"])
        ]

        if top_citations:
            tool_calls = (
                [{"tool": "search_knowledge", "matches": len(top_citations)}]
                if validate_tool_call("search_knowledge")
                else []
            )
            tool_calls.extend(valid_extra_tools)
            return AIResponse(
                reply_text=reply_text,
                should_escalate=False,
                escalation_reason=None,
                tool_calls=tool_calls,
                citations=top_citations,
            )

        return AIResponse(
            reply_text=reply_text,
            should_escalate=False,
            escalation_reason=None,
            tool_calls=valid_extra_tools,
            citations=[],
        )
