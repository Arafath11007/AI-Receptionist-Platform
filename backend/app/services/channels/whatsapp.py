import hashlib
import hmac
import logging
from datetime import UTC, datetime
from typing import Any

import httpx

from app.services.channels.base import ChannelAdapter, ChannelType, InboundMessage, OutboundMessage

logger = logging.getLogger(__name__)


class WhatsAppAdapter(ChannelAdapter):
    """Meta WhatsApp Cloud API channel adapter."""

    channel: ChannelType = "whatsapp"

    def __init__(
        self,
        app_secret: str,
        access_token: str,
        phone_number_id: str,
        api_version: str = "v19.0",
        openwa_url: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.app_secret = app_secret
        self.access_token = access_token
        self.phone_number_id = phone_number_id
        self.api_version = api_version
        self.openwa_url = openwa_url
        self._client = client

    def verify_signature(self, headers: dict[str, str], body: bytes) -> bool:
        """Verify Meta X-Hub-Signature-256 HMAC-SHA256 header against raw body."""
        signature = ""
        for key, value in headers.items():
            if key.lower() == "x-hub-signature-256":
                signature = value
                break

        if not signature.startswith("sha256=") or not self.app_secret:
            return False

        expected = "sha256=" + hmac.new(
            self.app_secret.encode("utf-8"),
            body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(signature, expected)

    def parse_webhook(self, payload: dict[str, Any]) -> list[InboundMessage]:
        """Parse Meta Cloud API webhook payload into InboundMessage items."""
        messages: list[InboundMessage] = []
        for entry in payload.get("entry") or []:
            for change in entry.get("changes") or []:
                value = change.get("value") or {}
                contacts = {
                    c.get("wa_id"): (c.get("profile") or {}).get("name")
                    for c in (value.get("contacts") or [])
                    if c.get("wa_id")
                }
                for msg in value.get("messages") or []:
                    msg_type = msg.get("type")
                    content = ""
                    if msg_type == "text":
                        content = (msg.get("text") or {}).get("body") or ""
                    elif msg_type:
                        content = f"[{msg_type}]"

                    sender = str(msg.get("from") or "")
                    msg_id = str(msg.get("id") or "")
                    if not content or not sender or not msg_id:
                        continue

                    ts: datetime | None = None
                    raw_ts = msg.get("timestamp")
                    if raw_ts is not None:
                        try:
                            ts = datetime.fromtimestamp(int(raw_ts), tz=UTC)
                        except (TypeError, ValueError):
                            ts = None

                    messages.append(
                        InboundMessage(
                            channel=self.channel,
                            provider_message_id=msg_id,
                            sender_identifier=sender,
                            sender_name=contacts.get(sender),
                            content=content,
                            timestamp=ts,
                            metadata={"type": msg_type or "unknown"},
                        )
                    )
        return messages

    async def send_message(self, message: OutboundMessage) -> str:
        """Dispatch an outbound WhatsApp text message via OpenWA (dev) or Meta Graph API."""
        if self.openwa_url:
            chat_id = message.recipient_identifier
            if "@" not in chat_id:
                chat_id = f"{chat_id.lstrip('+')}@c.us"
            url = f"{self.openwa_url.rstrip('/')}/sendText"
            body = {"args": {"to": chat_id, "content": message.content}}
            try:
                if self._client is not None:
                    response = await self._client.post(url, json=body)
                else:
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        response = await client.post(url, json=body)
                response.raise_for_status()
                data = response.json() if response.content else {}
                return str(data.get("response") or data.get("id") or "openwa-sent")
            except httpx.HTTPError as exc:
                logger.error("OpenWA send_message failed: %s", exc)
                raise RuntimeError(f"OpenWA API request failed: {exc}") from exc

        url = f"https://graph.facebook.com/{self.api_version}/{self.phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }
        body = {
            "messaging_product": "whatsapp",
            "to": message.recipient_identifier,
            "type": "text",
            "text": {"body": message.content},
        }

        try:
            if self._client is not None:
                response = await self._client.post(url, headers=headers, json=body)
            else:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(url, headers=headers, json=body)
            response.raise_for_status()
            data = response.json()
            returned_messages = data.get("messages") or []
            if returned_messages and isinstance(returned_messages[0], dict):
                return str(returned_messages[0].get("id") or "")
            return ""
        except httpx.HTTPError as exc:
            logger.error("WhatsApp send_message failed: %s", exc)
            raise RuntimeError(f"WhatsApp API request failed: {exc}") from exc
