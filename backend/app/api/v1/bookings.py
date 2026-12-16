import contextlib
from datetime import datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_tenant_id
from app.core.errors import AppError
from app.db.session import get_db
from app.models.booking import Booking, Resource, Service
from app.services.booking.engine import has_overlap
from app.services.connectors.base import (
    BaseConnector,
    ConnectorError,
    MockCalendarConnector,
)

router = APIRouter(tags=["bookings"])


def get_calendar_connector() -> BaseConnector:
    """Dependency returning the active calendar connector."""
    return MockCalendarConnector()


class ServiceCreateRequest(BaseModel):
    """Payload for creating a bookable service."""

    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    duration_minutes: int = Field(gt=0, le=1440)
    price_cents: int = Field(default=0, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    is_active: bool = True


class ServiceResponse(BaseModel):
    """Service representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    duration_minutes: int
    price_cents: int
    currency: str
    is_active: bool
    created_at: datetime


class ResourceCreateRequest(BaseModel):
    """Payload for creating a bookable resource."""

    name: str = Field(min_length=1, max_length=255)
    branch_id: UUID | None = None
    resource_type: Literal["staff", "room", "equipment"] = "staff"
    is_active: bool = True


class ResourceResponse(BaseModel):
    """Resource representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    branch_id: UUID | None
    name: str
    resource_type: str
    is_active: bool
    created_at: datetime


class BookingCreateRequest(BaseModel):
    """Payload for creating a booking."""

    service_id: UUID
    resource_id: UUID
    start_at: datetime
    end_at: datetime | None = None
    branch_id: UUID | None = None
    customer_id: UUID | None = None
    notes: str | None = None


class BookingResponse(BaseModel):
    """Booking representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    branch_id: UUID | None
    customer_id: UUID | None
    service_id: UUID
    resource_id: UUID
    start_at: datetime
    end_at: datetime
    status: str
    external_event_id: str | None
    notes: str | None
    created_at: datetime


@router.get("/catalogue/services", response_model=list[ServiceResponse])
async def list_services(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ServiceResponse]:
    """List all services belonging to the current tenant."""
    result = await db.execute(
        select(Service)
        .where(Service.tenant_id == tenant_id)
        .order_by(Service.created_at.desc())
    )
    return [ServiceResponse.model_validate(s) for s in result.scalars().all()]


@router.post(
    "/catalogue/services",
    response_model=ServiceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_service(
    payload: ServiceCreateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ServiceResponse:
    """Create a new bookable service for the current tenant."""
    service = Service(
        tenant_id=tenant_id,
        name=payload.name,
        description=payload.description,
        duration_minutes=payload.duration_minutes,
        price_cents=payload.price_cents,
        currency=payload.currency,
        is_active=payload.is_active,
    )
    db.add(service)
    await db.commit()
    await db.refresh(service)
    return ServiceResponse.model_validate(service)


@router.get("/catalogue/resources", response_model=list[ResourceResponse])
async def list_resources(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ResourceResponse]:
    """List all resources belonging to the current tenant."""
    result = await db.execute(
        select(Resource)
        .where(Resource.tenant_id == tenant_id)
        .order_by(Resource.created_at.desc())
    )
    return [ResourceResponse.model_validate(r) for r in result.scalars().all()]


@router.post(
    "/catalogue/resources",
    response_model=ResourceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_resource(
    payload: ResourceCreateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResourceResponse:
    """Create a new bookable resource for the current tenant."""
    resource = Resource(
        tenant_id=tenant_id,
        branch_id=payload.branch_id,
        name=payload.name,
        resource_type=payload.resource_type,
        is_active=payload.is_active,
    )
    db.add(resource)
    await db.commit()
    await db.refresh(resource)
    return ResourceResponse.model_validate(resource)


@router.get("/bookings", response_model=list[BookingResponse])
async def list_bookings(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    booking_status: Annotated[str | None, Query(alias="status")] = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> list[BookingResponse]:
    """List tenant-scoped bookings with optional status and date range filters."""
    stmt = select(Booking).where(Booking.tenant_id == tenant_id)
    if booking_status is not None:
        stmt = stmt.where(Booking.status == booking_status)
    if from_date is not None:
        stmt = stmt.where(Booking.start_at >= from_date)
    if to_date is not None:
        stmt = stmt.where(Booking.end_at <= to_date)

    stmt = stmt.order_by(Booking.start_at.asc())
    result = await db.execute(stmt)
    return [BookingResponse.model_validate(b) for b in result.scalars().all()]


@router.post(
    "/bookings",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_booking(
    payload: BookingCreateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    connector: Annotated[BaseConnector, Depends(get_calendar_connector)],
) -> BookingResponse:
    """Create a booking after deterministic overlap check and external calendar sync."""
    svc_result = await db.execute(
        select(Service).where(
            Service.id == payload.service_id,
            Service.tenant_id == tenant_id,
        )
    )
    service = svc_result.scalar_one_or_none()
    if service is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="SERVICE_NOT_FOUND",
            message="Service not found",
        )

    res_result = await db.execute(
        select(Resource).where(
            Resource.id == payload.resource_id,
            Resource.tenant_id == tenant_id,
        )
    )
    resource = res_result.scalar_one_or_none()
    if resource is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="RESOURCE_NOT_FOUND",
            message="Resource not found",
        )

    end_at = payload.end_at or (
        payload.start_at + timedelta(minutes=service.duration_minutes)
    )
    if payload.start_at >= end_at:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_TIME_RANGE",
            message="start_at must be strictly before end_at",
        )

    existing_result = await db.execute(
        select(Booking).where(
            Booking.tenant_id == tenant_id,
            Booking.resource_id == payload.resource_id,
            Booking.status != "cancelled",
        )
    )
    existing_bookings = existing_result.scalars().all()

    if has_overlap(existing_bookings, payload.start_at, end_at):
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="BOOKING_OVERLAP",
            message="Requested time slot overlaps with an existing booking",
        )

    booking = Booking(
        tenant_id=tenant_id,
        branch_id=payload.branch_id,
        customer_id=payload.customer_id,
        service_id=payload.service_id,
        resource_id=payload.resource_id,
        start_at=payload.start_at,
        end_at=end_at,
        status="confirmed",
        notes=payload.notes,
    )
    db.add(booking)
    await db.flush()

    try:
        external_id = await connector.create_event(
            booking_id=booking.id,
            resource_id=booking.resource_id,
            start_at=booking.start_at,
            end_at=booking.end_at,
            summary=service.name,
        )
        booking.external_event_id = external_id
        booking.status = "confirmed"
    except ConnectorError:
        booking.status = "pending_sync"

    await db.commit()
    await db.refresh(booking)
    return BookingResponse.model_validate(booking)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
async def cancel_booking(
    booking_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    connector: Annotated[BaseConnector, Depends(get_calendar_connector)],
) -> BookingResponse:
    """Cancel a tenant-scoped booking and its external calendar event if synced."""
    result = await db.execute(
        select(Booking).where(
            Booking.id == booking_id,
            Booking.tenant_id == tenant_id,
        )
    )
    booking = result.scalar_one_or_none()
    if booking is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="BOOKING_NOT_FOUND",
            message="Booking not found",
        )

    if booking.external_event_id:
        with contextlib.suppress(ConnectorError):
            await connector.cancel_event(booking.external_event_id)

    booking.status = "cancelled"
    await db.commit()
    await db.refresh(booking)
    return BookingResponse.model_validate(booking)
