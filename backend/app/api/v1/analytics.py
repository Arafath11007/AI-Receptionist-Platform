from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_tenant_id, require_roles
from app.core.errors import AppError
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.booking import Booking
from app.models.inbox import Conversation, Customer, Escalation
from app.models.tenancy import User

router = APIRouter(tags=["analytics"])


class AnalyticsSummaryResponse(BaseModel):
    total_conversations: int
    ai_resolution_rate: float
    escalation_count: int
    confirmed_bookings: int
    pending_sync_bookings: int


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    actor_user_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    metadata_json: dict[str, Any]
    created_at: datetime


class AuditEventListResponse(BaseModel):
    items: list[AuditEventOut]
    total: int
    limit: int
    offset: int


class CustomerExportProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    full_name: str | None
    phone: str | None
    email: str | None
    external_ids_json: dict[str, Any]
    consent_status: str
    created_at: datetime


class CustomerExportConversation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    channel: str
    status: str
    ai_paused: bool
    last_message_at: datetime
    created_at: datetime


class CustomerExportBooking(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID
    resource_id: UUID
    start_at: datetime
    end_at: datetime
    status: str
    notes: str | None
    created_at: datetime


class CustomerExportResponse(BaseModel):
    customer: CustomerExportProfile
    conversations: list[CustomerExportConversation]
    bookings: list[CustomerExportBooking]


@router.get("/analytics/summary", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnalyticsSummaryResponse:
    """Return tenant-scoped KPI summary for conversations, escalations, and bookings."""
    total_conversations = (
        await db.scalar(
            select(func.count(Conversation.id)).where(Conversation.tenant_id == tenant_id)
        )
        or 0
    )

    escalation_count = (
        await db.scalar(
            select(func.count(Escalation.id)).where(Escalation.tenant_id == tenant_id)
        )
        or 0
    )

    escalated_conversations = (
        await db.scalar(
            select(func.count(func.distinct(Escalation.conversation_id))).where(
                Escalation.tenant_id == tenant_id
            )
        )
        or 0
    )

    if total_conversations > 0:
        resolved_by_ai = max(0, total_conversations - escalated_conversations)
        ai_resolution_rate = round(resolved_by_ai / total_conversations, 4)
    else:
        ai_resolution_rate = 0.0

    confirmed_bookings = (
        await db.scalar(
            select(func.count(Booking.id)).where(
                Booking.tenant_id == tenant_id,
                Booking.status == "confirmed",
            )
        )
        or 0
    )

    pending_sync_bookings = (
        await db.scalar(
            select(func.count(Booking.id)).where(
                Booking.tenant_id == tenant_id,
                Booking.status == "pending_sync",
            )
        )
        or 0
    )

    return AnalyticsSummaryResponse(
        total_conversations=total_conversations,
        ai_resolution_rate=ai_resolution_rate,
        escalation_count=escalation_count,
        confirmed_bookings=confirmed_bookings,
        pending_sync_bookings=pending_sync_bookings,
    )


@router.get("/audit-events", response_model=AuditEventListResponse)
async def list_audit_events(
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> AuditEventListResponse:
    """List tenant-scoped audit events (restricted to owner and admin roles)."""
    tenant_id = current_user.tenant_id

    total = (
        await db.scalar(
            select(func.count(AuditEvent.id)).where(AuditEvent.tenant_id == tenant_id)
        )
        or 0
    )

    result = await db.execute(
        select(AuditEvent)
        .where(AuditEvent.tenant_id == tenant_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    events = result.scalars().all()

    return AuditEventListResponse(
        items=[AuditEventOut.model_validate(event) for event in events],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/customers/{customer_id}/export", response_model=CustomerExportResponse)
async def export_customer_data(
    customer_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerExportResponse:
    """Export tenant-scoped customer profile, conversations, and bookings (DPDP/GDPR)."""
    customer_result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == tenant_id,
        )
    )
    customer = customer_result.scalar_one_or_none()
    if customer is None:
        raise AppError(
            status_code=404,
            code="CUSTOMER_NOT_FOUND",
            message="Customer not found.",
        )

    conv_result = await db.execute(
        select(Conversation)
        .where(
            Conversation.customer_id == customer_id,
            Conversation.tenant_id == tenant_id,
        )
        .order_by(Conversation.created_at.asc())
    )
    conversations = conv_result.scalars().all()

    booking_result = await db.execute(
        select(Booking)
        .where(
            Booking.customer_id == customer_id,
            Booking.tenant_id == tenant_id,
        )
        .order_by(Booking.start_at.asc())
    )
    bookings = booking_result.scalars().all()

    return CustomerExportResponse(
        customer=CustomerExportProfile.model_validate(customer),
        conversations=[CustomerExportConversation.model_validate(c) for c in conversations],
        bookings=[CustomerExportBooking.model_validate(b) for b in bookings],
    )
