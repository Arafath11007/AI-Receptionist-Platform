import hashlib
import hmac
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest

from app.services.channels.base import OutboundMessage
from app.services.channels.email import EmailChannelAdapter, EmailDeliveryError
from app.services.channels.sms import TwilioSMSAdapter
from app.services.channels.whatsapp import WhatsAppAdapter
from app.services.connectors.base import ConnectorError
from app.services.connectors.google_calendar import GoogleCalendarConnector


def test_whatsapp_signature_verification() -> None:
    secret = "test-app-secret"
    adapter = WhatsAppAdapter(
        app_secret=secret,
        access_token="token",
        phone_number_id="12345",
    )
    body = b'{"entry":[]}'
    valid_sig = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    assert adapter.verify_signature({"X-Hub-Signature-256": valid_sig}, body) is True
    assert adapter.verify_signature({"x-hub-signature-256": valid_sig}, body) is True
    assert adapter.verify_signature({"X-Hub-Signature-256": "sha256=bad"}, body) is False
    assert adapter.verify_signature({}, body) is False


def test_whatsapp_payload_parsing() -> None:
    adapter = WhatsAppAdapter(
        app_secret="secret",
        access_token="token",
        phone_number_id="12345",
    )
    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"wa_id": "15551234567", "profile": {"name": "Alice"}}],
                            "messages": [
                                {
                                    "from": "15551234567",
                                    "id": "wamid.abc123",
                                    "timestamp": "1700000000",
                                    "type": "text",
                                    "text": {"body": "Hello, I need an appointment"},
                                }
                            ],
                        }
                    }
                ]
            }
        ]
    }

    messages = adapter.parse_webhook(payload)
    assert len(messages) == 1
    msg = messages[0]
    assert msg.channel == "whatsapp"
    assert msg.provider_message_id == "wamid.abc123"
    assert msg.sender_identifier == "15551234567"
    assert msg.sender_name == "Alice"
    assert msg.content == "Hello, I need an appointment"
    assert msg.timestamp == datetime.fromtimestamp(1700000000, tz=UTC)


def test_twilio_sms_payload_parsing() -> None:
    adapter = TwilioSMSAdapter(
        account_sid="AC123",
        auth_token="auth-tok",
        from_number="+15550001111",
    )
    payload = {
        "MessageSid": "SM999",
        "From": "+15552223333",
        "To": "+15550001111",
        "Body": "Can I book for tomorrow?",
        "ProfileName": "Bob",
    }

    messages = adapter.parse_webhook(payload)
    assert len(messages) == 1
    msg = messages[0]
    assert msg.channel == "sms"
    assert msg.provider_message_id == "SM999"
    assert msg.sender_identifier == "+15552223333"
    assert msg.sender_name == "Bob"
    assert msg.content == "Can I book for tomorrow?"
    assert adapter.parse_webhook({"From": "+15552223333"}) == []


@pytest.mark.asyncio
async def test_google_calendar_connector_error_handling() -> None:
    def failing_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=503, json={"error": "Service Unavailable"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(failing_handler)) as client:
        connector = GoogleCalendarConnector(access_token="bad-token", client=client)
        now = datetime.now(tz=UTC)

        with pytest.raises(ConnectorError):
            await connector.check_availability(uuid4(), now, now)

        with pytest.raises(ConnectorError):
            await connector.create_event(uuid4(), uuid4(), now, now, "Consultation")

        with pytest.raises(ConnectorError):
            await connector.cancel_event("evt-123")


def test_email_channel_adapter_webhook_and_signature() -> None:
    secret = "email-webhook-secret"
    adapter = EmailChannelAdapter(webhook_secret=secret)
    body = b'{"from":"alice@example.com","text":"Need a quote"}'
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    assert adapter.verify_signature({"X-Email-Signature": f"sha256={sig}"}, body) is True
    assert adapter.verify_signature({"X-Email-Signature": "sha256=bad"}, body) is False
    assert adapter.verify_signature({}, body) is False

    messages = adapter.parse_webhook(
        {
            "message_id": "em-123",
            "from_email": "alice@example.com",
            "from_name": "Alice",
            "subject": "Booking inquiry",
            "text": "Do you have slots on Friday?",
            "timestamp": 1700000000,
        }
    )
    assert len(messages) == 1
    msg = messages[0]
    assert msg.channel == "email"
    assert msg.provider_message_id == "em-123"
    assert msg.sender_identifier == "alice@example.com"
    assert msg.sender_name == "Alice"
    assert msg.content == "Do you have slots on Friday?"
    assert msg.metadata["subject"] == "Booking inquiry"
    assert msg.timestamp == datetime.fromtimestamp(1700000000, tz=UTC)
    assert adapter.parse_webhook({"from_email": "alice@example.com"}) == []


@pytest.mark.asyncio
async def test_email_channel_adapter_outbound_and_failure() -> None:
    def success_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, json={"id": "resend-msg-42"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(success_handler)) as client:
        adapter = EmailChannelAdapter(api_key="test-key", client=client)
        msg_id = await adapter.send_message(
            OutboundMessage(
                channel="email",
                recipient_identifier="bob@example.com",
                content="Your appointment is confirmed.",
                metadata={"subject": "Appointment Confirmed"},
            )
        )
        assert msg_id == "resend-msg-42"

    def failing_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=502, json={"error": "Bad Gateway"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(failing_handler)) as client:
        adapter = EmailChannelAdapter(api_key="test-key", client=client)
        with pytest.raises(EmailDeliveryError):
            await adapter.send_message(
                OutboundMessage(
                    channel="email",
                    recipient_identifier="bob@example.com",
                    content="Hello",
                )
            )
