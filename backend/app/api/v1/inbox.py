from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_tenant_id
from app.core.errors import AppError
from app.db.base import utcnow
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.booking import Booking
from app.models.inbox import Conversation, Customer, Escalation, Message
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


class ConversationAssignRequest(BaseModel):
    """Payload for assigning or unassigning a conversation to a staff user."""

    assigned_user_id: UUID | None = None


class ConversationUpdateRequest(BaseModel):
    """Payload for updating conversation status, assignment, or AI pause state."""

    status: str | None = None
    assigned_user_id: UUID | None = None
    ai_paused: bool | None = None


class CustomerResponse(BaseModel):
    """Serialized customer profile."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    full_name: str | None
    phone: str | None
    email: str | None
    external_ids_json: dict[str, Any]
    consent_status: str
    tags: list[str] = Field(default_factory=list)
    internal_notes: str | None = None
    created_at: datetime

    @field_validator("tags", mode="before")
    @classmethod
    def _coerce_tags(cls, v: Any) -> list[str]:
        return list(v) if isinstance(v, list) else []


class CustomerBookingSummary(BaseModel):
    """Serialized booking summary for customer detail."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID
    resource_id: UUID
    start_at: datetime
    end_at: datetime
    status: str


class CustomerDetailResponse(CustomerResponse):
    """Serialized customer profile with conversation and booking history."""

    conversations: list[ConversationResponse] = Field(default_factory=list)
    bookings: list[CustomerBookingSummary] = Field(default_factory=list)


class CustomerConsentUpdateRequest(BaseModel):
    """Payload for updating a customer's consent status."""

    consent_status: str = Field(min_length=1, max_length=32)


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
    assigned_user_id: Annotated[UUID | None, Query()] = None,
    branch_id: Annotated[UUID | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
) -> list[ConversationResponse]:
    """List tenant-scoped conversations with optional filters and search."""
    stmt = select(Conversation).where(Conversation.tenant_id == tenant_id)
    if status_filter is not None:
        stmt = stmt.where(Conversation.status == status_filter)
    if channel is not None:
        stmt = stmt.where(Conversation.channel == channel)
    if ai_paused is not None:
        stmt = stmt.where(Conversation.ai_paused == ai_paused)
    if assigned_user_id is not None:
        stmt = stmt.where(Conversation.assigned_user_id == assigned_user_id)
    if branch_id is not None:
        stmt = stmt.where(Conversation.branch_id == branch_id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.join(Customer, Conversation.customer_id == Customer.id).where(
            or_(
                Customer.full_name.ilike(pattern),
                Customer.phone.ilike(pattern),
                Customer.email.ilike(pattern),
            )
        )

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


@router.get(
    "/inbox/conversations/{conversation_id}/messages",
    response_model=list[MessageResponse],
)
async def list_conversation_messages(
    conversation_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[MessageResponse]:
    """Return ordered messages for a tenant-scoped conversation."""
    conversation = await _get_tenant_conversation(db, conversation_id, tenant_id)
    msg_result = await db.execute(
        select(Message)
        .where(
            Message.conversation_id == conversation.id,
            Message.tenant_id == tenant_id,
        )
        .order_by(Message.created_at.asc())
    )
    return [MessageResponse.model_validate(m) for m in msg_result.scalars().all()]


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

    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="conversation.takeover",
            resource_type="conversation",
            resource_id=str(conversation.id),
            metadata_json={"assigned_user_id": str(current_user.id)},
        )
    )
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
    resolved_ids: list[str] = []
    for escalation in esc_result.scalars().all():
        escalation.status = "resolved"
        escalation.resolved_by = current_user.id
        escalation.resolved_at = now
        resolved_ids.append(str(escalation.id))
        db.add(
            AuditEvent(
                tenant_id=current_user.tenant_id,
                actor_user_id=current_user.id,
                action="escalation.resolved",
                resource_type="escalation",
                resource_id=str(escalation.id),
                metadata_json={
                    "conversation_id": str(conversation.id),
                    "via": "resume_ai",
                },
            )
        )

    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="conversation.resume_ai",
            resource_type="conversation",
            resource_id=str(conversation.id),
            metadata_json={"resolved_escalation_ids": resolved_ids},
        )
    )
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


@router.patch(
    "/inbox/conversations/{conversation_id}/assign",
    response_model=ConversationResponse,
)
async def assign_conversation(
    conversation_id: UUID,
    payload: ConversationAssignRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationResponse:
    """Assign or unassign a conversation to a staff user within the same tenant."""
    conversation = await _get_tenant_conversation(db, conversation_id, current_user.tenant_id)
    if payload.assigned_user_id is not None:
        user_result = await db.execute(
            select(User).where(
                User.id == payload.assigned_user_id,
                User.tenant_id == current_user.tenant_id,
            )
        )
        if user_result.scalar_one_or_none() is None:
            raise AppError(
                status_code=404,
                code="USER_NOT_FOUND",
                message="Assigned user not found in tenant.",
            )

    conversation.assigned_user_id = payload.assigned_user_id
    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="conversation.assigned",
            resource_type="conversation",
            resource_id=str(conversation.id),
            metadata_json={
                "assigned_user_id": (
                    str(payload.assigned_user_id) if payload.assigned_user_id else None
                )
            },
        )
    )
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


@router.patch(
    "/inbox/conversations/{conversation_id}",
    response_model=ConversationResponse,
)
async def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationResponse:
    """Update conversation status, assignment, or AI pause state."""
    conversation = await _get_tenant_conversation(db, conversation_id, current_user.tenant_id)
    if payload.status is not None:
        conversation.status = payload.status
    if payload.ai_paused is not None:
        conversation.ai_paused = payload.ai_paused
    if payload.assigned_user_id is not None:
        user_result = await db.execute(
            select(User).where(
                User.id == payload.assigned_user_id,
                User.tenant_id == current_user.tenant_id,
            )
        )
        if user_result.scalar_one_or_none() is None:
            raise AppError(
                status_code=404,
                code="USER_NOT_FOUND",
                message="Assigned user not found in tenant.",
            )
        conversation.assigned_user_id = payload.assigned_user_id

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
    status_filter: Annotated[str | None, Query(alias="status")] = None,
) -> list[EscalationResponse]:
    """List escalations for the current tenant (defaults to open and acknowledged)."""
    stmt = select(Escalation).where(Escalation.tenant_id == tenant_id)
    if status_filter is not None:
        stmt = stmt.where(Escalation.status == status_filter)
    else:
        stmt = stmt.where(Escalation.status.in_(["open", "acknowledged"]))
    result = await db.execute(stmt.order_by(Escalation.created_at.desc()))
    return [EscalationResponse.model_validate(esc) for esc in result.scalars().all()]


@router.post("/escalations/{escalation_id}/resolve", response_model=EscalationResponse)
async def resolve_escalation(
    escalation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EscalationResponse:
    """Resolve a tenant-scoped escalation and record an audit event."""
    result = await db.execute(
        select(Escalation).where(
            Escalation.id == escalation_id,
            Escalation.tenant_id == current_user.tenant_id,
        )
    )
    escalation = result.scalar_one_or_none()
    if escalation is None:
        raise AppError(
            status_code=404,
            code="ESCALATION_NOT_FOUND",
            message="Escalation not found.",
        )

    escalation.status = "resolved"
    escalation.resolved_by = current_user.id
    escalation.resolved_at = utcnow()
    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="escalation.resolved",
            resource_type="escalation",
            resource_id=str(escalation.id),
            metadata_json={"conversation_id": str(escalation.conversation_id)},
        )
    )
    await db.commit()
    await db.refresh(escalation)
    escalation_response = EscalationResponse.model_validate(escalation)
    await connection_manager.broadcast_to_tenant(
        current_user.tenant_id,
        {
            "type": "escalation.resolved",
            "escalation": escalation_response.model_dump(mode="json"),
        },
    )
    return escalation_response


@router.get("/inbox/customers/{customer_id}", response_model=CustomerDetailResponse)
async def get_customer(
    customer_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerDetailResponse:
    """Return a tenant-scoped customer profile, consent status, and conversation history."""
    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == tenant_id,
        )
    )
    customer = result.scalar_one_or_none()
    if customer is None:
        raise AppError(
            status_code=404,
            code="CUSTOMER_NOT_FOUND",
            message="Customer not found.",
        )

    conv_result = await db.execute(
        select(Conversation)
        .where(
            Conversation.customer_id == customer.id,
            Conversation.tenant_id == tenant_id,
        )
        .order_by(Conversation.last_message_at.desc())
    )
    conversations = conv_result.scalars().all()
    booking_result = await db.execute(
        select(Booking)
        .where(
            Booking.customer_id == customer.id,
            Booking.tenant_id == tenant_id,
        )
        .order_by(Booking.start_at.desc())
        .limit(20)
    )
    bookings = booking_result.scalars().all()
    return CustomerDetailResponse(
        **CustomerResponse.model_validate(customer).model_dump(),
        conversations=[ConversationResponse.model_validate(c) for c in conversations],
        bookings=[CustomerBookingSummary.model_validate(b) for b in bookings],
    )


@router.patch("/inbox/customers/{customer_id}/consent", response_model=CustomerResponse)
async def update_customer_consent(
    customer_id: UUID,
    payload: CustomerConsentUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerResponse:
    """Update a customer's consent status and record an audit event."""
    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == current_user.tenant_id,
        )
    )
    customer = result.scalar_one_or_none()
    if customer is None:
        raise AppError(
            status_code=404,
            code="CUSTOMER_NOT_FOUND",
            message="Customer not found.",
        )

    previous_status = customer.consent_status
    customer.consent_status = payload.consent_status
    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="customer.consent_updated",
            resource_type="customer",
            resource_id=str(customer.id),
            metadata_json={
                "previous_status": previous_status,
                "new_status": payload.consent_status,
            },
        )
    )
    await db.commit()
    await db.refresh(customer)
    return CustomerResponse.model_validate(customer)


def _normalize_tags(tags: list[str] | None) -> list[str]:
    if not tags:
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in tags:
        val = raw.strip()[:64]
        key = val.lower()
        if val and key not in seen:
            seen.add(key)
            cleaned.append(val)
        if len(cleaned) >= 20:
            break
    return cleaned


class CustomerCreateRequest(BaseModel):
    """Payload for creating a customer / patient."""

    full_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    email: str | None = Field(default=None, max_length=320)
    consent_status: Literal["opted_in", "opted_out", "unknown"] = "unknown"
    tags: list[str] = Field(default_factory=list)
    internal_notes: str | None = None


class CustomerUpdateRequest(BaseModel):
    """Payload for updating a customer / patient."""

    full_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    email: str | None = Field(default=None, max_length=320)
    consent_status: Literal["opted_in", "opted_out", "unknown"] | None = None
    tags: list[str] | None = None
    internal_notes: str | None = None


@router.get("/customers", response_model=list[CustomerResponse])
async def list_customers(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = None,
    consent_status: str | None = None,
    tag: str | None = None,
) -> list[CustomerResponse]:
    """List tenant-scoped customers with optional search and consent_status filter."""
    stmt = select(Customer).where(Customer.tenant_id == tenant_id)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Customer.full_name.ilike(pattern),
                Customer.phone.ilike(pattern),
                Customer.email.ilike(pattern),
            )
        )
    if consent_status and consent_status.strip():
        stmt = stmt.where(Customer.consent_status == consent_status.strip())
    stmt = stmt.order_by(Customer.created_at.desc())
    customers = (await db.execute(stmt)).scalars().all()
    if tag and tag.strip():
        target_tag = tag.strip().lower()
        customers = [
            c for c in customers if any(t.lower() == target_tag for t in (c.tags or []))
        ]
    return [CustomerResponse.model_validate(c) for c in customers]


@router.post("/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerResponse:
    """Create a new tenant-scoped customer / patient and record an audit event."""
    customer = Customer(
        tenant_id=current_user.tenant_id,
        full_name=payload.full_name.strip() if payload.full_name else None,
        phone=payload.phone.strip() if payload.phone else None,
        email=payload.email.strip().lower() if payload.email else None,
        external_ids_json={},
        consent_status=payload.consent_status,
        tags=_normalize_tags(payload.tags),
        internal_notes=payload.internal_notes.strip() if payload.internal_notes else None,
    )
    db.add(customer)
    await db.flush()
    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="customer.created",
            resource_type="customer",
            resource_id=str(customer.id),
            metadata_json={
                "full_name": customer.full_name,
                "consent_status": customer.consent_status,
            },
        )
    )
    await db.commit()
    await db.refresh(customer)
    return CustomerResponse.model_validate(customer)


@router.patch("/customers/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: UUID,
    payload: CustomerUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerResponse:
    """Update a tenant-scoped customer / patient and record an audit event."""
    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == current_user.tenant_id,
        )
    )
    customer = result.scalar_one_or_none()
    if customer is None:
        raise AppError(
            status_code=404,
            code="CUSTOMER_NOT_FOUND",
            message="Customer not found.",
        )

    fields_set = payload.model_fields_set
    if "full_name" in fields_set:
        customer.full_name = payload.full_name.strip() if payload.full_name else None
    if "phone" in fields_set:
        customer.phone = payload.phone.strip() if payload.phone else None
    if "email" in fields_set:
        customer.email = payload.email.strip().lower() if payload.email else None
    if "consent_status" in fields_set and payload.consent_status is not None:
        customer.consent_status = payload.consent_status
    if "tags" in fields_set and payload.tags is not None:
        customer.tags = _normalize_tags(payload.tags)
    if "internal_notes" in fields_set:
        customer.internal_notes = (
            payload.internal_notes.strip() if payload.internal_notes else None
        )

    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="customer.updated",
            resource_type="customer",
            resource_id=str(customer.id),
            metadata_json={"updated_fields": sorted(fields_set)},
        )
    )
    await db.commit()
    await db.refresh(customer)
    return CustomerResponse.model_validate(customer)
