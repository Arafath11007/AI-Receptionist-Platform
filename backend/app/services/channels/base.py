from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

ChannelType = Literal["whatsapp", "sms", "email", "web"]


class InboundMessage(BaseModel):
    """Normalized inbound message parsed from a channel webhook."""

    channel: ChannelType
    provider_message_id: str = Field(min_length=1, max_length=255)
    sender_identifier: str = Field(min_length=1, max_length=320)
    sender_name: str | None = Field(default=None, max_length=255)
    content: str = Field(min_length=1)
    timestamp: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class OutboundMessage(BaseModel):
    """Normalized outbound message to be dispatched via a channel adapter."""

    channel: ChannelType
    recipient_identifier: str = Field(min_length=1, max_length=320)
    content: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChannelAdapter(ABC):
    """Abstract contract for omnichannel messaging providers."""

    channel: ChannelType

    @abstractmethod
    def verify_signature(self, headers: dict[str, str], body: bytes) -> bool:
        """Verify the authenticity of an incoming webhook request."""

    @abstractmethod
    def parse_webhook(self, payload: dict[str, Any]) -> list[InboundMessage]:
        """Parse a provider webhook payload into normalized InboundMessage items."""

    @abstractmethod
    async def send_message(self, message: OutboundMessage) -> str:
        """Send an outbound message and return the provider's message ID."""


class MockChannelAdapter(ChannelAdapter):
    """In-memory mock channel adapter for local development and testing."""

    def __init__(self, channel: ChannelType = "web") -> None:
        self.channel = channel
        self.sent_messages: list[OutboundMessage] = []

    def verify_signature(self, headers: dict[str, str], body: bytes) -> bool:
        """Accept all requests unless X-Mock-Signature is explicitly 'invalid'."""
        sig = headers.get("x-mock-signature") or headers.get("X-Mock-Signature")
        return sig != "invalid"

    def parse_webhook(self, payload: dict[str, Any]) -> list[InboundMessage]:
        """Parse a simple mock webhook payload into an InboundMessage list."""
        provider_message_id = str(payload.get("provider_message_id") or f"mock-{uuid4()}")
        sender_identifier = str(payload.get("sender_identifier") or "mock-customer")
        content = str(payload.get("content") or "")
        if not content:
            return []

        return [
            InboundMessage(
                channel=self.channel,
                provider_message_id=provider_message_id,
                sender_identifier=sender_identifier,
                sender_name=payload.get("sender_name"),
                content=content,
                metadata=dict(payload.get("metadata") or {}),
            )
        ]

    async def send_message(self, message: OutboundMessage) -> str:
        """Record the outbound message in memory and return a synthetic message ID."""
        self.sent_messages.append(message)
        return f"mock-out-{uuid4()}"
