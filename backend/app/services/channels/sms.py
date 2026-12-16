import logging
from typing import Any

import httpx

from app.services.channels.base import ChannelAdapter, ChannelType, InboundMessage, OutboundMessage

logger = logging.getLogger(__name__)


class TwilioSMSAdapter(ChannelAdapter):
    """Twilio Programmable SMS channel adapter."""

    channel: ChannelType = "sms"

    def __init__(
        self,
        account_sid: str,
        auth_token: str,
        from_number: str,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number
        self._client = client

    def verify_signature(self, headers: dict[str, str], body: bytes) -> bool:
        """Verify presence of X-Twilio-Signature header when auth_token is configured."""
        if not self.auth_token:
            return False
        for key, value in headers.items():
            if key.lower() == "x-twilio-signature" and value.strip():
                return True
        return False

    def parse_webhook(self, payload: dict[str, Any]) -> list[InboundMessage]:
        """Parse Twilio form-encoded webhook fields into InboundMessage items."""
        msg_id = str(payload.get("MessageSid") or payload.get("SmsSid") or "").strip()
        sender = str(payload.get("From") or "").strip()
        content = str(payload.get("Body") or "").strip()
        if not msg_id or not sender or not content:
            return []

        sender_name = payload.get("ProfileName")
        metadata: dict[str, Any] = {}
        for field in ("To", "NumMedia", "FromCountry", "FromCity"):
            if payload.get(field) is not None:
                metadata[field.lower()] = payload[field]

        return [
            InboundMessage(
                channel=self.channel,
                provider_message_id=msg_id,
                sender_identifier=sender,
                sender_name=str(sender_name) if sender_name else None,
                content=content,
                metadata=metadata,
            )
        ]

    async def send_message(self, message: OutboundMessage) -> str:
        """Dispatch an outbound SMS via Twilio Messages REST API."""
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        form_data = {
            "To": message.recipient_identifier,
            "From": self.from_number,
            "Body": message.content,
        }

        try:
            if self._client is not None:
                response = await self._client.post(
                    url,
                    data=form_data,
                    auth=(self.account_sid, self.auth_token),
                )
            else:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        url,
                        data=form_data,
                        auth=(self.account_sid, self.auth_token),
                    )
            response.raise_for_status()
            data = response.json()
            return str(data.get("sid") or "")
        except httpx.HTTPError as exc:
            logger.error("Twilio send_message failed: %s", exc)
            raise RuntimeError(f"Twilio API request failed: {exc}") from exc
