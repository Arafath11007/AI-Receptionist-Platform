from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit_dependency
from app.db.base import utcnow
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.inbox import Conversation, Customer, Escalation, Message
from app.models.tenancy import ChannelConnection
from app.services.ai.booking_tools import (
    check_availability_tool,
    create_booking_tool,
    extract_booking_params,
    is_availability_intent,
    is_confirm_booking_intent,
    parse_target_date,
)
from app.services.ai.orchestrator import AIOrchestrator
from app.services.channels.base import ChannelAdapter, ChannelType, MockChannelAdapter

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

SUPPORTED_CHANNELS: set[str] = {"whatsapp", "sms", "email", "web"}
OPT_OUT_KEYWORDS: set[str] = {"STOP", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}
OPT_IN_KEYWORDS: set[str] = {"START", "SUBSCRIBE", "YES", "UNSTOP"}
ESCALATION_TRIGGERS: tuple[str, ...] = (
    "human",
    "agent",
    "representative",
    "speak to a person",
    "talk to human",
    "escalate",
    "manager",
    "supervisor",
    "operator",
)


class WebhookIngestResponse(BaseModel):
    """Response returned after processing an inbound channel webhook."""

    status: str = "ok"
    channel: str
    ingested: int
    duplicates: int


def get_channel_adapter(channel: ChannelType) -> ChannelAdapter:
    """Resolve the channel adapter for the requested channel."""
    return MockChannelAdapter(channel=channel)


def _extract_whatsapp_phone_number_id(payload: dict[str, Any]) -> str | None:
    """Extract metadata.phone_number_id from a Meta WhatsApp webhook payload."""
    entries = payload.get("entry")
    if not isinstance(entries, list) or not entries:
        return None
    first_entry = entries[0]
    if not isinstance(first_entry, dict):
        return None
    changes = first_entry.get("changes")
    if not isinstance(changes, list) or not changes:
        return None
    first_change = changes[0]
    if not isinstance(first_change, dict):
        return None
    value = first_change.get("value")
    if not isinstance(value, dict):
        return None
    metadata = value.get("metadata")
    if not isinstance(metadata, dict):
        return None
    phone_number_id = metadata.get("phone_number_id")
    return str(phone_number_id) if phone_number_id else None


@router.get("/whatsapp", status_code=status.HTTP_200_OK)
async def verify_whatsapp_webhook(
    hub_mode: Annotated[str | None, Query(alias="hub.mode")] = None,
    hub_verify_token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
    hub_challenge: Annotated[str | None, Query(alias="hub.challenge")] = None,
) -> PlainTextResponse:
    """Handle Meta WhatsApp webhook verification challenge."""
    settings = get_settings()
    if (
        hub_mode == "subscribe"
        and settings.WHATSAPP_VERIFY_TOKEN
        and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN
    ):
        return PlainTextResponse(content=hub_challenge or "", status_code=status.HTTP_200_OK)
    raise AppError(
        status_code=403,
        code="INVALID_VERIFY_TOKEN",
        message="WhatsApp webhook verification failed.",
    )


@router.post(
    "/{channel}",
    response_model=WebhookIngestResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit_dependency(limit=60, window_seconds=60))],
)
async def ingest_webhook(
    channel: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-ID")] = None,
) -> WebhookIngestResponse:
    """Ingest inbound channel webhook events idempotently by provider_message_id."""
    if channel not in SUPPORTED_CHANNELS:
        raise AppError(
            status_code=400,
            code="UNSUPPORTED_CHANNEL",
            message=f"Unsupported channel '{channel}'.",
        )

    raw_body = await request.body()
    adapter = get_channel_adapter(channel)  # type: ignore[arg-type]

    if not adapter.verify_signature(dict(request.headers), raw_body):
        raise AppError(
            status_code=401,
            code="INVALID_WEBHOOK_SIGNATURE",
            message="Webhook signature verification failed.",
        )

    try:
        payload: dict[str, Any] = await request.json()
    except ValueError as exc:
        raise AppError(
            status_code=400,
            code="INVALID_JSON",
            message="Webhook body must be valid JSON.",
        ) from exc

    tenant_id: UUID | None = None
    if channel == "whatsapp":
        phone_number_id = _extract_whatsapp_phone_number_id(payload)
        if phone_number_id is not None:
            conn_result = await db.execute(
                select(ChannelConnection.tenant_id).where(
                    ChannelConnection.channel == "whatsapp",
                    ChannelConnection.is_enabled.is_(True),
                    ChannelConnection.config_json["phone_number_id"].astext == phone_number_id,
                )
            )
            tenant_id = conn_result.scalar_one_or_none()

    if tenant_id is None:
        raw_tenant_id = x_tenant_id or payload.get("tenant_id")
        if not raw_tenant_id:
            raise AppError(
                status_code=400,
                code="MISSING_TENANT_ID",
                message="Tenant ID must be provided via X-Tenant-ID header or payload.",
            )

        try:
            tenant_id = UUID(str(raw_tenant_id))
        except ValueError as exc:
            raise AppError(
                status_code=400,
                code="INVALID_TENANT_ID",
                message="Invalid tenant_id format.",
            ) from exc

    inbound_messages = adapter.parse_webhook(payload)
    ingested = 0
    duplicates = 0
    now = utcnow()

    for inbound in inbound_messages:
        existing_msg = await db.execute(
            select(Message.id).where(Message.provider_message_id == inbound.provider_message_id)
        )
        if existing_msg.scalar_one_or_none() is not None:
            duplicates += 1
            continue

        customer = await _get_or_create_customer(
            db=db,
            tenant_id=tenant_id,
            channel=channel,
            identifier=inbound.sender_identifier,
            full_name=inbound.sender_name,
        )
        conversation = await _get_or_create_conversation(
            db=db,
            tenant_id=tenant_id,
            customer_id=customer.id,
            channel=channel,
            timestamp=inbound.timestamp or now,
        )

        message = Message(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            sender_type="customer",
            sender_id=customer.id,
            content=inbound.content,
            provider_message_id=inbound.provider_message_id,
            metadata_json=inbound.metadata,
        )
        db.add(message)
        conversation.last_message_at = inbound.timestamp or now

        await _handle_consent_keywords(
            db=db,
            tenant_id=tenant_id,
            customer=customer,
            conversation=conversation,
            channel=channel,
            content=inbound.content,
            provider_message_id=inbound.provider_message_id,
        )
        await _handle_escalation_trigger(
            db=db,
            tenant_id=tenant_id,
            conversation=conversation,
            channel=channel,
            content=inbound.content,
            provider_message_id=inbound.provider_message_id,
        )

        if channel == "whatsapp" and not conversation.ai_paused:
            await _handle_whatsapp_ai_reply(
                db=db,
                tenant_id=tenant_id,
                customer=customer,
                conversation=conversation,
                content=inbound.content,
            )

        ingested += 1

    await db.commit()
    return WebhookIngestResponse(
        channel=channel,
        ingested=ingested,
        duplicates=duplicates,
    )


async def _get_or_create_customer(
    *,
    db: AsyncSession,
    tenant_id: UUID,
    channel: str,
    identifier: str,
    full_name: str | None,
) -> Customer:
    if channel == "email":
        stmt = select(Customer).where(
            Customer.tenant_id == tenant_id,
            Customer.email == identifier,
        )
    else:
        stmt = select(Customer).where(
            Customer.tenant_id == tenant_id,
            Customer.phone == identifier,
        )

    result = await db.execute(stmt)
    customer = result.scalar_one_or_none()
    if customer is not None:
        return customer

    customer = Customer(
        tenant_id=tenant_id,
        full_name=full_name,
        email=identifier if channel == "email" else None,
        phone=identifier if channel != "email" else None,
        external_ids_json={channel: identifier},
    )
    db.add(customer)
    await db.flush()
    return customer


async def _get_or_create_conversation(
    *,
    db: AsyncSession,
    tenant_id: UUID,
    customer_id: UUID,
    channel: str,
    timestamp: Any,
) -> Conversation:
    result = await db.execute(
        select(Conversation)
        .where(
            Conversation.tenant_id == tenant_id,
            Conversation.customer_id == customer_id,
            Conversation.channel == channel,
            Conversation.status.in_(["open", "escalated"]),
        )
        .order_by(Conversation.created_at.desc())
    )
    conversation = result.scalar_one_or_none()
    if conversation is not None:
        return conversation

    conversation = Conversation(
        tenant_id=tenant_id,
        customer_id=customer_id,
        channel=channel,
        status="open",
        ai_paused=False,
        last_message_at=timestamp,
    )
    db.add(conversation)
    await db.flush()
    return conversation


async def _handle_consent_keywords(
    *,
    db: AsyncSession,
    tenant_id: UUID,
    customer: Customer,
    conversation: Conversation,
    channel: str,
    content: str,
    provider_message_id: str,
) -> None:
    """Update customer consent_status and record AuditEvent for STOP/START keywords."""
    normalized = content.strip().upper()
    if normalized in OPT_OUT_KEYWORDS:
        customer.consent_status = "opted_out"
        conversation.ai_paused = True
        action = "customer.opted_out"
    elif normalized in OPT_IN_KEYWORDS:
        customer.consent_status = "opted_in"
        action = "customer.opted_in"
    else:
        return

    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor_user_id=None,
            action=action,
            resource_type="customer",
            resource_id=str(customer.id),
            metadata_json={
                "channel": channel,
                "keyword": normalized,
                "provider_message_id": provider_message_id,
            },
        )
    )


async def _handle_escalation_trigger(
    *,
    db: AsyncSession,
    tenant_id: UUID,
    conversation: Conversation,
    channel: str,
    content: str,
    provider_message_id: str,
) -> None:
    """Record an Escalation and AuditEvent when an inbound message requests human handover."""
    lowered = content.strip().lower()
    matched_trigger = next((t for t in ESCALATION_TRIGGERS if t in lowered), None)
    if matched_trigger is None:
        return

    conversation.status = "escalated"
    conversation.ai_paused = True

    existing_esc = await db.execute(
        select(Escalation.id).where(
            Escalation.conversation_id == conversation.id,
            Escalation.status == "open",
        )
    )
    if existing_esc.scalar_one_or_none() is None:
        db.add(
            Escalation(
                tenant_id=tenant_id,
                conversation_id=conversation.id,
                reason=(
                    f"Customer requested human handover via {channel} "
                    f"(trigger: {matched_trigger})"
                ),
                priority="high",
                status="open",
            )
        )

    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor_user_id=None,
            action="conversation.escalated",
            resource_type="conversation",
            resource_id=str(conversation.id),
            metadata_json={
                "channel": channel,
                "trigger": matched_trigger,
                "provider_message_id": provider_message_id,
            },
        )
    )


async def _handle_whatsapp_ai_reply(
    *,
    db: AsyncSession,
    tenant_id: UUID,
    customer: Customer,
    conversation: Conversation,
    content: str,
) -> None:
    """Generate and persist an AI reply for inbound WhatsApp messages, wiring booking tools."""
    snippets: list[str] = []
    extra_tool_calls: list[dict[str, Any]] = []

    if is_confirm_booking_intent(content):
        params = extract_booking_params(content)
        if params is not None:
            booking_result = await create_booking_tool(
                db=db,
                tenant_id=tenant_id,
                service_id=params["service_id"],
                resource_id=params["resource_id"],
                start_at=params["start_at"],
                customer_id=customer.id,
            )
            extra_tool_calls.append({"tool": "create_booking", **booking_result})
            if "booking_id" in booking_result:
                snippets.append(
                    f"Booking confirmed: ID {booking_result['booking_id']} "
                    f"at {booking_result['start_at']}."
                )
            else:
                error_code = booking_result.get("error", "unknown_error")
                snippets.append(
                    f"Booking could not be completed: {error_code}."
                )
    elif is_availability_intent(content):
        target_date = parse_target_date(content) or utcnow().date()
        slots = await check_availability_tool(db=db, tenant_id=tenant_id, target_date=target_date)
        extra_tool_calls.append(
            {
                "tool": "check_availability",
                "date": target_date.isoformat(),
                "slots": slots,
            }
        )
        if slots:
            slot_summary = ", ".join(
                f"{s['service_name']} with {s['resource_name']} at {s['start_at']}"
                for s in slots[:5]
            )
            snippets.append(f"Available slots on {target_date.isoformat()}: {slot_summary}.")
        else:
            snippets.append(f"No available slots found on {target_date.isoformat()}.")

    ai_response = AIOrchestrator().process_message(
        tenant_id=tenant_id,
        conversation_id=conversation.id,
        user_message=content,
        knowledge_snippets=snippets,
        extra_tool_calls=extra_tool_calls,
    )
    db.add(
        Message(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            sender_type="ai",
            sender_id=None,
            content=ai_response.reply_text,
            metadata_json={
                "should_escalate": ai_response.should_escalate,
                "tool_calls": ai_response.tool_calls,
                "citations": ai_response.citations,
            },
        )
    )
