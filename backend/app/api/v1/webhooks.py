from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.base import utcnow
from app.db.session import get_db
from app.models.inbox import Conversation, Customer, Message
from app.services.channels.base import ChannelAdapter, ChannelType, MockChannelAdapter

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

SUPPORTED_CHANNELS: set[str] = {"whatsapp", "sms", "email", "web"}


class WebhookIngestResponse(BaseModel):
    """Response returned after processing an inbound channel webhook."""

    status: str = "ok"
    channel: str
    ingested: int
    duplicates: int


def get_channel_adapter(channel: ChannelType) -> ChannelAdapter:
    """Resolve the channel adapter for the requested channel."""
    return MockChannelAdapter(channel=channel)


@router.post(
    "/{channel}",
    response_model=WebhookIngestResponse,
    status_code=status.HTTP_200_OK,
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
