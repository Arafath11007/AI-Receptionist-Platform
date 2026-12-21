import asyncio
import hashlib
import hmac
import logging
import smtplib
from datetime import UTC, datetime
from email.message import EmailMessage
from typing import Any
from uuid import uuid4

import httpx

from app.services.channels.base import ChannelAdapter, ChannelType, InboundMessage, OutboundMessage

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    """Raised when outbound email dispatch fails."""


class EmailChannelAdapter(ChannelAdapter):
    """Email channel adapter supporting inbound webhooks and HTTP/SMTP-ready outbound dispatch."""

    channel: ChannelType = "email"

    def __init__(
        self,
        api_key: str | None = None,
        api_url: str = "https://api.resend.com/emails",
        from_email: str = "noreply@aireceptionist.local",
        webhook_secret: str | None = None,
        smtp_host: str | None = None,
        smtp_port: int = 587,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._api_url = api_url
        self._from_email = from_email
        self._webhook_secret = webhook_secret
        self._smtp_host = smtp_host
        self._smtp_port = smtp_port
        self._client = client

    def verify_signature(self, headers: dict[str, str], body: bytes) -> bool:
        """Verify HMAC-SHA256 webhook signature when webhook_secret is configured."""
        if not self._webhook_secret:
            return True

        signature = (
            headers.get("x-email-signature")
            or headers.get("X-Email-Signature")
            or ""
        ).strip()
        if not signature:
            return False

        expected = hmac.new(
            self._webhook_secret.encode("utf-8"),
            body,
            hashlib.sha256,
        ).hexdigest()
        provided = signature.removeprefix("sha256=")
        return hmac.compare_digest(expected, provided)

    def parse_webhook(self, payload: dict[str, Any]) -> list[InboundMessage]:
        """Parse an inbound email webhook payload into normalized InboundMessage items."""
        sender = str(
            payload.get("from_email")
            or payload.get("from")
            or payload.get("sender")
            or ""
        ).strip()
        content = str(
            payload.get("text")
            or payload.get("body")
            or payload.get("content")
            or payload.get("html")
            or ""
        ).strip()

        if not sender or not content:
            return []

        provider_message_id = str(
            payload.get("message_id")
            or payload.get("id")
            or f"email-{uuid4()}"
        )
        sender_name = payload.get("from_name") or payload.get("sender_name")
        subject = payload.get("subject")

        ts: datetime | None = None
        raw_ts = payload.get("timestamp") or payload.get("created_at")
        if isinstance(raw_ts, (int, float)):
            ts = datetime.fromtimestamp(int(raw_ts), tz=UTC)
        elif isinstance(raw_ts, str) and raw_ts.strip():
            try:
                ts = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            except ValueError:
                ts = None

        metadata: dict[str, Any] = {}
        if subject:
            metadata["subject"] = str(subject)
        if payload.get("to"):
            metadata["to"] = payload["to"]

        return [
            InboundMessage(
                channel=self.channel,
                provider_message_id=provider_message_id,
                sender_identifier=sender,
                sender_name=str(sender_name) if sender_name else None,
                content=content,
                timestamp=ts,
                metadata=metadata,
            )
        ]

    async def send_message(self, message: OutboundMessage) -> str:
        """Dispatch an outbound email via HTTP API and return the provider message ID."""
        subject = str(message.metadata.get("subject") or "Reply from AI Receptionist")
        payload = {
            "from": self._from_email,
            "to": [message.recipient_identifier],
            "subject": subject,
            "text": message.content,
        }
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        try:
            if self._client is not None:
                response = await self._client.post(self._api_url, json=payload, headers=headers)
            else:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(self._api_url, json=payload, headers=headers)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.exception("Email delivery failed for %s", message.recipient_identifier)
            raise EmailDeliveryError(f"Email delivery failed: {exc}") from exc

        data = response.json() if response.content else {}
        return str(data.get("id") or data.get("message_id") or f"email-out-{uuid4()}")


async def send_smtp_email(
    to_email: str,
    subject: str,
    body: str,
    smtp_host: str = "localhost",
    smtp_port: int = 1025,
    smtp_user: str | None = None,
    smtp_password: str | None = None,
    from_email: str = "noreply@aireceptionist.local",
) -> None:
    """Send an email via SMTP (defaults to local Mailpit on localhost:1025)."""
    msg = EmailMessage()
    msg["From"] = smtp_user or from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    def _send() -> None:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            if smtp_user and smtp_password:
                server.starttls()
                server.login(smtp_user, smtp_password)
            server.send_message(msg)

    await asyncio.to_thread(_send)
