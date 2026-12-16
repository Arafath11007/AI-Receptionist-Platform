from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_tenant_id
from app.core.errors import AppError
from app.db.base import utcnow
from app.db.session import get_db
from app.models.inbox import Conversation, Escalation, Message
from app.models.tenancy import User
from app.services.realtime import connection_manager

router = APIRouter(tags=["inbox"])


class MessageResponse(BaseModel):
    """Serialized conversation message."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    conversation_id: UUID
    sender_type: str
    sender_id: UUID | None
    content: str
    provider_message_id: str | None
    metadata_json: dict[str, Any]
    created_at: datetime


class ConversationResponse(BaseModel):
    """Serialized conversation summary."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    branch_id: UUID | None
    customer_id: UUID
    channel: str
    status: str
    ai_paused: bool
    assigned_user_id: UUID | None
    last_message_at: datetime
    created_at: datetime


class ConversationDetailResponse(ConversationResponse):
    """Serialized conversation with its ordered messages."""

    messages: list[MessageResponse] = Field(default_factory=list)


class StaffMessageCreateRequest(BaseModel):
    """Payload for a staff member replying to a conversation."""

    content: str = Field(min_length=1)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class EscalationResponse(BaseModel):
    """Serialized escalation record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    conversation_id: UUID
    reason: str
    priority: str
    status: str
    resolved_by: UUID | None
    created_at: datetime
    resolved_at: datetime | None


async def _get_tenant_conversation(
    db: AsyncSession,
    conversation_id: UUID,
    tenant_id: UUID,
) -> Conversation:
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.tenant_id == tenant_id,
        )
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise AppError(
            status_code=404,
            code="CONVERSATION_NOT_FOUND",
            message="Conversation not found.",
        )
    return conversation


@router.get("/inbox/conversations", response_model=list[ConversationResponse])
async def list_conversations(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    channel: Annotated[str | None, Query()] = None,
    ai_paused: Annotated[bool | None, Query()] = None,
) -> list[ConversationResponse]:
    """List tenant-scoped conversations with optional status, channel, and ai_paused filters."""
    stmt = select(Conversation).where(Conversation.tenant_id == tenant_id)
    if status_filter is not None:
        stmt = stmt.where(Conversation.status == status_filter)
    if channel is not None:
        stmt = stmt.where(Conversation.channel == channel)
    if ai_paused is not None:
        stmt = stmt.where(Conversation.ai_paused == ai_paused)

    stmt = stmt.order_by(Conversation.last_message_at.desc())
    result = await db.execute(stmt)
    conversations = result.scalars().all()
    return [ConversationResponse.model_validate(conv) for conv in conversations]


@router.get("/inbox/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationDetailResponse:
    """Return a single tenant-scoped conversation and its messages."""
    conversation = await _get_tenant_conversation(db, conversation_id, tenant_id)
    msg_result = await db.execute(
        select(Message)
        .where(
            Message.conversation_id == conversation.id,
            Message.tenant_id == tenant_id,
        )
        .order_by(Message.created_at.asc())
    )
    messages = msg_result.scalars().all()

    return ConversationDetailResponse(
        **ConversationResponse.model_validate(conversation).model_dump(),
        messages=[MessageResponse.model_validate(m) for m in messages],
    )


@router.post(
    "/inbox/conversations/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def send_staff_message(
    conversation_id: UUID,
    payload: StaffMessageCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    """Send a staff reply in a conversation, pausing AI and assigning the staff user."""
    conversation = await _get_tenant_conversation(db, conversation_id, current_user.tenant_id)
    now = utcnow()

    if not conversation.ai_paused:
        conversation.ai_paused = True
    if conversation.assigned_user_id is None:
        conversation.assigned_user_id = current_user.id
    conversation.last_message_at = now

    message = Message(
        tenant_id=current_user.tenant_id,
        conversation_id=conversation.id,
        sender_type="staff",
        sender_id=current_user.id,
        content=payload.content,
        metadata_json=payload.metadata_json,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    message_response = MessageResponse.model_validate(message)
    await connection_manager.broadcast_to_tenant(
        current_user.tenant_id,
        {
            "type": "message.created",
            "conversation_id": str(conversation.id),
            "message": message_response.model_dump(mode="json"),
        },
    )
    return message_response


@router.post(
    "/inbox/conversations/{conversation_id}/takeover",
    response_model=ConversationResponse,
)
async def takeover_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationResponse:
    """Pause AI automation and assign the conversation to the current staff user."""
    conversation = await _get_tenant_conversation(db, conversation_id, current_user.tenant_id)
    conversation.ai_paused = True
    conversation.assigned_user_id = current_user.id

    await db.commit()
    await db.refresh(conversation)
    conversation_response = ConversationResponse.model_validate(conversation)
    await connection_manager.broadcast_to_tenant(
        current_user.tenant_id,
        {
            "type": "conversation.updated",
            "conversation": conversation_response.model_dump(mode="json"),
        },
    )
    return conversation_response


@router.post(
    "/inbox/conversations/{conversation_id}/resume-ai",
    response_model=ConversationResponse,
)
async def resume_ai(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationResponse:
    """Resume AI automation for a conversation and resolve any open/acknowledged escalations."""
    conversation = await _get_tenant_conversation(db, conversation_id, current_user.tenant_id)
    conversation.ai_paused = False
    if conversation.status == "escalated":
        conversation.status = "open"

    esc_result = await db.execute(
        select(Escalation).where(
            Escalation.conversation_id == conversation.id,
            Escalation.tenant_id == current_user.tenant_id,
            Escalation.status.in_(["open", "acknowledged"]),
        )
    )
    now = utcnow()
    for escalation in esc_result.scalars().all():
        escalation.status = "resolved"
        escalation.resolved_by = current_user.id
        escalation.resolved_at = now

    await db.commit()
    await db.refresh(conversation)
    conversation_response = ConversationResponse.model_validate(conversation)
    await connection_manager.broadcast_to_tenant(
        current_user.tenant_id,
        {
            "type": "conversation.updated",
            "conversation": conversation_response.model_dump(mode="json"),
        },
    )
    return conversation_response


@router.get("/escalations", response_model=list[EscalationResponse])
async def list_escalations(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[EscalationResponse]:
    """List open and acknowledged escalations for the current tenant."""
    result = await db.execute(
        select(Escalation)
        .where(
            Escalation.tenant_id == tenant_id,
            Escalation.status.in_(["open", "acknowledged"]),
        )
        .order_by(Escalation.created_at.desc())
    )
    return [EscalationResponse.model_validate(esc) for esc in result.scalars().all()]
