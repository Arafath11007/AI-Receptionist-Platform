import calendar
import contextlib
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_tenant_id
from app.core.errors import AppError
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.booking import (
    Booking,
    Resource,
    ResourceException,
    ResourceSchedule,
    Service,
    ServiceResource,
    WaitlistEntry,
)
from app.models.tenancy import Branch
from app.models.inbox import Customer
from app.services.booking.engine import generate_available_slots, has_overlap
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
    customer_name: str | None = Field(default=None, max_length=255)
    customer_email: str | None = Field(default=None, max_length=320)
    customer_phone: str | None = Field(default=None, max_length=64)
    notes: str | None = None


class BookingResponse(BaseModel):
    """Booking representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    branch_id: UUID | None
    customer_id: UUID | None
    customer_name: str | None = None
    service_id: UUID
    resource_id: UUID
    start_at: datetime
    end_at: datetime
    status: str
    sync_status: str
    external_event_id: str | None
    notes: str | None
    recurrence_group_id: UUID | None = None
    recurrence_rule: str | None = None
    created_at: datetime


class BookingUpdateRequest(BaseModel):
    """Payload for updating a booking."""

    status: Literal["confirmed", "cancelled", "completed", "no_show", "pending_sync"] | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    resource_id: UUID | None = None
    notes: str | None = None


class AvailabilityResponse(BaseModel):
    """Availability check response."""

    resource_id: UUID
    start_at: datetime
    end_at: datetime
    available: bool
    reason: str | None = None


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
    bookings = (await db.execute(stmt)).scalars().all()
    customer_ids = {b.customer_id for b in bookings if b.customer_id is not None}
    customer_map: dict[UUID, str | None] = {}
    if customer_ids:
        cust_rows = (
            await db.execute(
                select(Customer.id, Customer.full_name).where(
                    Customer.id.in_(customer_ids),
                    Customer.tenant_id == tenant_id,
                )
            )
        ).all()
        customer_map = {cid: cname for cid, cname in cust_rows}

    responses: list[BookingResponse] = []
    for b in bookings:
        resp = BookingResponse.model_validate(b)
        resp.customer_name = customer_map.get(b.customer_id) if b.customer_id else None
        responses.append(resp)
    return responses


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

    overlap_count = sum(
        1 for b in existing_bookings if has_overlap([b], payload.start_at, end_at)
    )
    max_capacity = resource.max_concurrent_bookings or 1
    if overlap_count >= max_capacity:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="BOOKING_OVERLAP",
            message="Requested time slot overlaps with an existing booking",
        )

    customer_id = payload.customer_id
    customer_name: str | None = payload.customer_name.strip() if payload.customer_name else None
    if customer_id is None and not customer_name:
        raise AppError(
            status_code=422,
            code="CUSTOMER_REQUIRED",
            message="Either customer_id or customer_name is required.",
        )
    if customer_id is None and customer_name:
        normalized_email = (
            payload.customer_email.strip().lower() if payload.customer_email else None
        )
        normalized_phone = (
            payload.customer_phone.strip() if payload.customer_phone else None
        )
        existing_customer: Customer | None = None
        if normalized_email or normalized_phone:
            match_conditions = []
            if normalized_email:
                match_conditions.append(Customer.email == normalized_email)
            if normalized_phone:
                match_conditions.append(Customer.phone == normalized_phone)
            existing_customer_result = await db.execute(
                select(Customer)
                .where(Customer.tenant_id == tenant_id, or_(*match_conditions))
                .limit(1)
            )
            existing_customer = existing_customer_result.scalar_one_or_none()

        if existing_customer is not None:
            customer_id = existing_customer.id
            if not existing_customer.full_name and customer_name:
                existing_customer.full_name = customer_name
            if not existing_customer.email and normalized_email:
                existing_customer.email = normalized_email
            if not existing_customer.phone and normalized_phone:
                existing_customer.phone = normalized_phone
        else:
            new_customer = Customer(
                tenant_id=tenant_id,
                full_name=customer_name,
                email=normalized_email,
                phone=normalized_phone,
            )
            db.add(new_customer)
            await db.flush()
            customer_id = new_customer.id

    booking = Booking(
        tenant_id=tenant_id,
        branch_id=payload.branch_id,
        customer_id=customer_id,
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
        booking.sync_status = "synced"
    except ConnectorError:
        booking.status = "pending_sync"
        booking.sync_status = "failed"

    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            action="booking.created",
            resource_type="booking",
            resource_id=str(booking.id),
            metadata_json={
                "status": booking.status,
                "sync_status": booking.sync_status,
                "resource_id": str(booking.resource_id),
                "service_id": str(booking.service_id),
            },
        )
    )

    await db.commit()
    await db.refresh(booking)
    return BookingResponse.model_validate(booking)


@router.get("/bookings/availability", response_model=AvailabilityResponse)
async def check_booking_availability(
    resource_id: UUID,
    start_at: datetime,
    end_at: datetime,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    connector: Annotated[BaseConnector, Depends(get_calendar_connector)],
) -> AvailabilityResponse:
    """Check whether a resource is available for the requested time window."""
    if start_at >= end_at:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_TIME_RANGE",
            message="start_at must be strictly before end_at",
        )

    res_result = await db.execute(
        select(Resource).where(
            Resource.id == resource_id,
            Resource.tenant_id == tenant_id,
        )
    )
    if res_result.scalar_one_or_none() is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="RESOURCE_NOT_FOUND",
            message="Resource not found",
        )

    existing_result = await db.execute(
        select(Booking).where(
            Booking.tenant_id == tenant_id,
            Booking.resource_id == resource_id,
            Booking.status != "cancelled",
        )
    )
    if has_overlap(existing_result.scalars().all(), start_at, end_at):
        return AvailabilityResponse(
            resource_id=resource_id,
            start_at=start_at,
            end_at=end_at,
            available=False,
            reason="Overlaps with an existing booking",
        )

    try:
        external_available = await connector.check_availability(resource_id, start_at, end_at)
    except ConnectorError:
        return AvailabilityResponse(
            resource_id=resource_id,
            start_at=start_at,
            end_at=end_at,
            available=True,
            reason="External calendar check unavailable; local schedule is free",
        )

    if not external_available:
        return AvailabilityResponse(
            resource_id=resource_id,
            start_at=start_at,
            end_at=end_at,
            available=False,
            reason="Busy in external calendar",
        )

    return AvailabilityResponse(
        resource_id=resource_id,
        start_at=start_at,
        end_at=end_at,
        available=True,
    )


class TimeSlotResponse(BaseModel):
    """Available booking slot."""

    start_at: datetime
    end_at: datetime


@router.get("/bookings/slots", response_model=list[TimeSlotResponse])
async def get_booking_slots(
    service_id: UUID,
    resource_id: UUID,
    target_date: Annotated[date, Query(alias="date")],
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TimeSlotResponse]:
    """Generate available booking slots for a service, resource, and date."""
    service = (
        await db.execute(select(Service).where(Service.id == service_id, Service.tenant_id == tenant_id))
    ).scalar_one_or_none()
    if service is None:
        raise AppError(status_code=404, code="SERVICE_NOT_FOUND", message="Service not found.")

    resource = (
        await db.execute(select(Resource).where(Resource.id == resource_id, Resource.tenant_id == tenant_id))
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(status_code=404, code="RESOURCE_NOT_FOUND", message="Resource not found.")
    if not resource.is_active or not service.is_active:
        return []

    tz_name = "UTC"
    if resource.branch_id is not None:
        branch = (
            await db.execute(select(Branch).where(Branch.id == resource.branch_id, Branch.tenant_id == tenant_id))
        ).scalar_one_or_none()
        if branch is not None and branch.timezone:
            tz_name = branch.timezone

    schedules = (
        await db.execute(
            select(ResourceSchedule).where(
                ResourceSchedule.resource_id == resource_id,
                ResourceSchedule.tenant_id == tenant_id,
            )
        )
    ).scalars().all()

    day_start = datetime.combine(target_date, time.min) - timedelta(days=1)
    day_end = datetime.combine(target_date, time.max) + timedelta(days=1)

    exceptions = (
        await db.execute(
            select(ResourceException).where(
                ResourceException.resource_id == resource_id,
                ResourceException.tenant_id == tenant_id,
                ResourceException.end_at > day_start,
                ResourceException.start_at < day_end,
            )
        )
    ).scalars().all()

    existing_bookings = (
        await db.execute(
            select(Booking).where(
                Booking.resource_id == resource_id,
                Booking.tenant_id == tenant_id,
                Booking.end_at > day_start,
                Booking.start_at < day_end,
            )
        )
    ).scalars().all()

    sr_override = (
        await db.execute(
            select(ServiceResource).where(
                ServiceResource.service_id == service_id,
                ServiceResource.resource_id == resource_id,
                ServiceResource.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()

    slots = generate_available_slots(
        resource=resource,
        service=service,
        target_date=target_date,
        timezone=tz_name,
        schedules=schedules,
        exceptions=exceptions,
        existing_bookings=existing_bookings,
        service_resource_override=sr_override,
    )
    return [TimeSlotResponse(start_at=s.start_at, end_at=s.end_at) for s in slots]


class WaitlistEntryResponse(BaseModel):
    """Waitlist entry representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    customer_id: UUID | None
    customer_name: str
    customer_email: str | None
    customer_phone: str | None
    service_id: UUID
    resource_id: UUID | None
    preferred_date: date
    status: str
    created_at: datetime


@router.get("/bookings/waitlist", response_model=list[WaitlistEntryResponse])
async def list_waitlist_entries(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[WaitlistEntryResponse]:
    """List waitlist entries for the current tenant."""
    result = await db.execute(
        select(WaitlistEntry)
        .where(WaitlistEntry.tenant_id == tenant_id)
        .order_by(WaitlistEntry.preferred_date.asc(), WaitlistEntry.created_at.asc())
    )
    return [WaitlistEntryResponse.model_validate(entry) for entry in result.scalars().all()]


@router.get("/bookings/{booking_id}", response_model=BookingResponse)
async def get_booking(
    booking_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BookingResponse:
    """Retrieve a single tenant-scoped booking."""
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
    return BookingResponse.model_validate(booking)


@router.patch("/bookings/{booking_id}", response_model=BookingResponse)
async def update_booking(
    booking_id: UUID,
    payload: BookingUpdateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BookingResponse:
    """Update a tenant-scoped booking with overlap protection and audit logging."""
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

    new_start = payload.start_at if payload.start_at is not None else booking.start_at
    new_end = payload.end_at if payload.end_at is not None else booking.end_at
    new_resource_id = (
        payload.resource_id if payload.resource_id is not None else booking.resource_id
    )

    if new_start >= new_end:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_TIME_RANGE",
            message="start_at must be strictly before end_at",
        )

    if (
        payload.start_at is not None
        or payload.end_at is not None
        or payload.resource_id is not None
    ):
        existing_result = await db.execute(
            select(Booking).where(
                Booking.tenant_id == tenant_id,
                Booking.resource_id == new_resource_id,
                Booking.status != "cancelled",
                Booking.id != booking.id,
            )
        )
        if has_overlap(existing_result.scalars().all(), new_start, new_end):
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="BOOKING_OVERLAP",
                message="Requested time slot overlaps with an existing booking",
            )

    old_status = booking.status
    booking.start_at = new_start
    booking.end_at = new_end
    booking.resource_id = new_resource_id
    if payload.notes is not None:
        booking.notes = payload.notes
    if payload.status is not None:
        booking.status = payload.status

    if payload.status is not None and payload.status != old_status:
        db.add(
            AuditEvent(
                tenant_id=tenant_id,
                action="booking.status_updated",
                resource_type="booking",
                resource_id=str(booking.id),
                metadata_json={"old_status": old_status, "new_status": booking.status},
            )
        )

    await db.commit()
    await db.refresh(booking)
    return BookingResponse.model_validate(booking)


@router.post("/bookings/{booking_id}/retry-sync", response_model=BookingResponse)
async def retry_booking_sync(
    booking_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    connector: Annotated[BaseConnector, Depends(get_calendar_connector)],
) -> BookingResponse:
    """Retry external calendar synchronization for a booking."""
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

    if booking.status == "cancelled":
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="BOOKING_CANCELLED",
            message="Cannot sync a cancelled booking",
        )

    svc_result = await db.execute(
        select(Service).where(
            Service.id == booking.service_id,
            Service.tenant_id == tenant_id,
        )
    )
    service = svc_result.scalar_one_or_none()
    summary = service.name if service is not None else "Booking"

    try:
        external_id = await connector.create_event(
            booking_id=booking.id,
            resource_id=booking.resource_id,
            start_at=booking.start_at,
            end_at=booking.end_at,
            summary=summary,
        )
        booking.external_event_id = external_id
        booking.sync_status = "synced"
        if booking.status == "pending_sync":
            booking.status = "confirmed"
    except ConnectorError:
        booking.sync_status = "failed"

    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            action="booking.sync_retried",
            resource_type="booking",
            resource_id=str(booking.id),
            metadata_json={
                "sync_status": booking.sync_status,
                "external_event_id": booking.external_event_id,
            },
        )
    )

    await db.commit()
    await db.refresh(booking)
    return BookingResponse.model_validate(booking)


class BookingCancelRequest(BaseModel):
    """Payload for cancelling a booking."""

    reason: str = Field(min_length=1, max_length=500)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
async def cancel_booking(
    booking_id: UUID,
    payload: BookingCancelRequest,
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
    if booking.status == "completed":
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="BOOKING_ALREADY_COMPLETED",
            message="Completed bookings cannot be cancelled.",
        )

    reason = payload.reason.strip()
    if not reason:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="CANCELLATION_REASON_REQUIRED",
            message="A cancellation reason is required.",
        )
    booking.notes = f"{booking.notes}\nCancelled: {reason}".strip() if booking.notes else f"Cancelled: {reason}"

    if booking.external_event_id:
        with contextlib.suppress(ConnectorError):
            await connector.cancel_event(booking.external_event_id)

    old_status = booking.status
    booking.status = "cancelled"
    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            action="booking.status_updated",
            resource_type="booking",
            resource_id=str(booking.id),
            metadata_json={"old_status": old_status, "new_status": "cancelled"},
        )
    )
    await db.commit()
    await db.refresh(booking)
    return BookingResponse.model_validate(booking)


class ResourceScheduleItemSchema(BaseModel):
    """Single weekly schedule window for a resource."""

    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    is_available: bool = True
    is_open: bool | None = None


class ResourceScheduleUpdateRequest(BaseModel):
    """Payload for replacing a resource's weekly schedule."""

    schedules: list[ResourceScheduleItemSchema]


class TimeSlotResponse(BaseModel):
    """Available booking slot."""

    start_at: datetime
    end_at: datetime


@router.get("/catalogue/resources/{resource_id}/schedule", response_model=list[ResourceScheduleItemSchema])
async def get_resource_schedule(
    resource_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ResourceScheduleItemSchema]:
    """Return the weekly recurring schedule for a resource."""
    resource = (
        await db.execute(
            select(Resource).where(Resource.id == resource_id, Resource.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(status_code=404, code="RESOURCE_NOT_FOUND", message="Resource not found.")
    if not resource.is_active:
        raise AppError(
            status_code=400,
            code="RESOURCE_INACTIVE",
            message="Cannot update schedule for an inactive resource.",
        )

    rows = (
        await db.execute(
            select(ResourceSchedule)
            .where(ResourceSchedule.resource_id == resource_id, ResourceSchedule.tenant_id == tenant_id)
            .order_by(ResourceSchedule.day_of_week.asc(), ResourceSchedule.start_time.asc())
        )
    ).scalars().all()
    return [
        ResourceScheduleItemSchema(
            day_of_week=r.day_of_week,
            start_time=r.start_time,
            end_time=r.end_time,
            is_available=r.is_available,
            is_open=r.is_available,
        )
        for r in rows
    ]


@router.put("/catalogue/resources/{resource_id}/schedule", response_model=list[ResourceScheduleItemSchema])
async def update_resource_schedule(
    resource_id: UUID,
    payload: ResourceScheduleUpdateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ResourceScheduleItemSchema]:
    """Replace the weekly recurring schedule for a resource."""
    resource = (
        await db.execute(
            select(Resource).where(Resource.id == resource_id, Resource.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(status_code=404, code="RESOURCE_NOT_FOUND", message="Resource not found.")
    if not resource.is_active:
        raise AppError(
            status_code=400,
            code="RESOURCE_INACTIVE",
            message="Cannot update schedule for an inactive resource.",
        )

    for item in payload.schedules:
        effective_available = item.is_open if item.is_open is not None else item.is_available
        if effective_available and item.start_time >= item.end_time:
            raise AppError(
                status_code=400,
                code="INVALID_SCHEDULE_WINDOW",
                message="start_time must be before end_time.",
            )

    await db.execute(
        delete(ResourceSchedule).where(
            ResourceSchedule.resource_id == resource_id,
            ResourceSchedule.tenant_id == tenant_id,
        )
    )
    saved_items: list[ResourceScheduleItemSchema] = []
    for item in payload.schedules:
        effective_available = item.is_open if item.is_open is not None else item.is_available
        db.add(
            ResourceSchedule(
                tenant_id=tenant_id,
                resource_id=resource_id,
                day_of_week=item.day_of_week,
                start_time=item.start_time,
                end_time=item.end_time,
                is_available=effective_available,
            )
        )
        saved_items.append(
            ResourceScheduleItemSchema(
                day_of_week=item.day_of_week,
                start_time=item.start_time,
                end_time=item.end_time,
                is_available=effective_available,
                is_open=effective_available,
            )
        )
    await db.commit()
    return saved_items


class ServiceUpdateRequest(BaseModel):
    """Payload for updating a bookable service."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    buffer_before_minutes: int | None = Field(default=None, ge=0, le=240)
    buffer_after_minutes: int | None = Field(default=None, ge=0, le=240)
    slot_step_minutes: int | None = Field(default=None, ge=5, le=240)
    price_cents: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    is_active: bool | None = None
    active: bool | None = None


class ResourceUpdateRequest(BaseModel):
    """Payload for updating a bookable resource."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    resource_type: str | None = Field(default=None, min_length=1, max_length=32)
    branch_id: UUID | None = None
    max_concurrent_bookings: int | None = Field(default=None, ge=1, le=100)
    is_active: bool | None = None
    active: bool | None = None


@router.patch("/catalogue/services/{service_id}", response_model=ServiceResponse)
async def update_service(
    service_id: UUID,
    payload: ServiceUpdateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ServiceResponse:
    """Update a tenant-scoped bookable service."""
    service = (
        await db.execute(select(Service).where(Service.id == service_id, Service.tenant_id == tenant_id))
    ).scalar_one_or_none()
    if service is None:
        raise AppError(status_code=404, code="SERVICE_NOT_FOUND", message="Service not found.")

    data = payload.model_dump(exclude_unset=True)
    if "active" in data and "is_active" not in data:
        data["is_active"] = data.pop("active")
    else:
        data.pop("active", None)

    for key, value in data.items():
        setattr(service, key, value)

    await db.commit()
    await db.refresh(service)
    return ServiceResponse.model_validate(service)


@router.delete("/catalogue/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(
    service_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a tenant-scoped bookable service."""
    service = (
        await db.execute(select(Service).where(Service.id == service_id, Service.tenant_id == tenant_id))
    ).scalar_one_or_none()
    if service is None:
        raise AppError(status_code=404, code="SERVICE_NOT_FOUND", message="Service not found.")

    await db.delete(service)
    await db.commit()


@router.patch("/catalogue/resources/{resource_id}", response_model=ResourceResponse)
async def update_resource(
    resource_id: UUID,
    payload: ResourceUpdateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResourceResponse:
    """Update a tenant-scoped bookable resource."""
    resource = (
        await db.execute(select(Resource).where(Resource.id == resource_id, Resource.tenant_id == tenant_id))
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(status_code=404, code="RESOURCE_NOT_FOUND", message="Resource not found.")
    if not resource.is_active or not service.is_active:
        return []

    data = payload.model_dump(exclude_unset=True)
    if "active" in data and "is_active" not in data:
        data["is_active"] = data.pop("active")
    else:
        data.pop("active", None)

    for key, value in data.items():
        setattr(resource, key, value)

    await db.commit()
    await db.refresh(resource)
    return ResourceResponse.model_validate(resource)


@router.delete("/catalogue/resources/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(
    resource_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a tenant-scoped bookable resource."""
    resource = (
        await db.execute(select(Resource).where(Resource.id == resource_id, Resource.tenant_id == tenant_id))
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(status_code=404, code="RESOURCE_NOT_FOUND", message="Resource not found.")
    if not resource.is_active or not service.is_active:
        return []

    await db.delete(resource)
    await db.commit()


class ResourceExceptionResponse(BaseModel):
    """Resource availability exception or time-off entry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    start_at: datetime
    end_at: datetime
    is_available: bool
    reason: str | None = None


class ResourceExceptionCreateRequest(BaseModel):
    """Create a resource availability exception or time-off entry."""

    start_at: datetime
    end_at: datetime
    is_available: bool = False
    reason: str | None = Field(default=None, max_length=255)


@router.get(
    "/catalogue/resources/{resource_id}/exceptions",
    response_model=list[ResourceExceptionResponse],
)
async def list_resource_exceptions(
    resource_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ResourceExceptionResponse]:
    """Return availability exceptions / time-off entries for a resource ordered by start_at."""
    resource = (
        await db.execute(
            select(Resource).where(Resource.id == resource_id, Resource.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(status_code=404, code="RESOURCE_NOT_FOUND", message="Resource not found.")

    rows = (
        await db.execute(
            select(ResourceException)
            .where(
                ResourceException.resource_id == resource_id,
                ResourceException.tenant_id == tenant_id,
            )
            .order_by(ResourceException.start_at.asc())
        )
    ).scalars().all()
    return [ResourceExceptionResponse.model_validate(row) for row in rows]


@router.post(
    "/catalogue/resources/{resource_id}/exceptions",
    response_model=ResourceExceptionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_resource_exception(
    resource_id: UUID,
    payload: ResourceExceptionCreateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResourceExceptionResponse:
    """Create a date-specific availability exception or time-off entry for a resource."""
    if payload.start_at >= payload.end_at:
        raise AppError(
            status_code=400,
            code="INVALID_EXCEPTION_WINDOW",
            message="start_at must be before end_at.",
        )

    resource = (
        await db.execute(
            select(Resource).where(Resource.id == resource_id, Resource.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(status_code=404, code="RESOURCE_NOT_FOUND", message="Resource not found.")

    exc = ResourceException(
        tenant_id=tenant_id,
        resource_id=resource_id,
        start_at=payload.start_at,
        end_at=payload.end_at,
        is_available=payload.is_available,
        reason=payload.reason,
    )
    db.add(exc)
    await db.commit()
    await db.refresh(exc)
    return ResourceExceptionResponse.model_validate(exc)


@router.delete(
    "/catalogue/resources/{resource_id}/exceptions/{exception_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_resource_exception(
    resource_id: UUID,
    exception_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a resource availability exception or time-off entry."""
    exc = (
        await db.execute(
            select(ResourceException).where(
                ResourceException.id == exception_id,
                ResourceException.resource_id == resource_id,
                ResourceException.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if exc is None:
        raise AppError(
            status_code=404,
            code="EXCEPTION_NOT_FOUND",
            message="Resource exception not found.",
        )

    await db.delete(exc)
    await db.commit()


@router.post("/bookings/{booking_id}/send-reminder", status_code=status.HTTP_200_OK)
async def send_booking_reminder(
    booking_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    """Manually trigger a reminder for a tenant-scoped booking and record an audit event."""
    booking = (
        await db.execute(
            select(Booking).where(Booking.id == booking_id, Booking.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    if booking is None:
        raise AppError(status_code=404, code="BOOKING_NOT_FOUND", message="Booking not found.")

    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            action="booking.reminder_sent",
            resource_type="booking",
            resource_id=str(booking.id),
            metadata_json={"booking_id": str(booking.id)},
        )
    )
    await db.commit()
    return {"status": "ok", "booking_id": str(booking.id)}


class RecurringBookingCreateRequest(BaseModel):
    """Payload for creating a recurring booking series."""

    service_id: UUID
    resource_id: UUID
    start_at: datetime
    end_at: datetime | None = None
    frequency: Literal["weekly", "biweekly", "monthly"]
    occurrences: int = Field(ge=2, le=12)
    customer_id: UUID | None = None
    customer_name: str | None = None
    customer_email: str | None = None
    customer_phone: str | None = None
    notes: str | None = None


class WaitlistEntryCreateRequest(BaseModel):
    """Payload for adding a customer to the booking waitlist."""

    customer_id: UUID | None = None
    customer_name: str = Field(min_length=1, max_length=255)
    customer_email: str | None = Field(default=None, max_length=255)
    customer_phone: str | None = Field(default=None, max_length=64)
    service_id: UUID
    resource_id: UUID | None = None
    preferred_date: date


def _add_months(dt: datetime, months: int) -> datetime:
    """Advance a datetime by a number of calendar months, clamping day to month end."""
    month_index = dt.month - 1 + months
    year = dt.year + month_index // 12
    month = month_index % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def _advance_occurrence(dt: datetime, frequency: str, index: int) -> datetime:
    """Compute the start/end datetime for occurrence `index` (0-based)."""
    if index == 0:
        return dt
    if frequency == "weekly":
        return dt + timedelta(weeks=index)
    if frequency == "biweekly":
        return dt + timedelta(weeks=2 * index)
    return _add_months(dt, index)


@router.post(
    "/bookings/recurring",
    response_model=list[BookingResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_recurring_bookings(
    payload: RecurringBookingCreateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[BookingResponse]:
    """Create a series of recurring bookings linked by recurrence_group_id."""
    service = (
        await db.execute(
            select(Service).where(
                Service.id == payload.service_id,
                Service.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if service is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="SERVICE_NOT_FOUND",
            message="Service not found",
        )

    resource = (
        await db.execute(
            select(Resource).where(
                Resource.id == payload.resource_id,
                Resource.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="RESOURCE_NOT_FOUND",
            message="Resource not found",
        )

    base_end_at = payload.end_at or (
        payload.start_at + timedelta(minutes=service.duration_minutes)
    )
    if payload.start_at >= base_end_at:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_TIME_RANGE",
            message="start_at must be strictly before end_at",
        )

    customer_id = payload.customer_id
    customer_name = payload.customer_name.strip() if payload.customer_name else None
    if customer_id is None and not customer_name:
        raise AppError(
            status_code=422,
            code="CUSTOMER_REQUIRED",
            message="Either customer_id or customer_name is required.",
        )

    existing_bookings = (
        await db.execute(
            select(Booking).where(
                Booking.tenant_id == tenant_id,
                Booking.resource_id == payload.resource_id,
                Booking.status != "cancelled",
            )
        )
    ).scalars().all()
    max_capacity = resource.max_concurrent_bookings or 1

    duration = base_end_at - payload.start_at
    recurrence_group_id = uuid4()
    created_bookings: list[Booking] = []

    for idx in range(payload.occurrences):
        occ_start = _advance_occurrence(payload.start_at, payload.frequency, idx)
        occ_end = occ_start + duration
        overlap_count = sum(
            1 for b in existing_bookings if has_overlap([b], occ_start, occ_end)
        )
        if overlap_count >= max_capacity:
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="BOOKING_OVERLAP",
                message="Requested time slot overlaps with an existing booking",
            )
        booking = Booking(
            tenant_id=tenant_id,
            branch_id=resource.branch_id,
            customer_id=customer_id,
            service_id=payload.service_id,
            resource_id=payload.resource_id,
            start_at=occ_start,
            end_at=occ_end,
            status="confirmed",
            sync_status="pending",
            notes=payload.notes,
            recurrence_group_id=recurrence_group_id,
            recurrence_rule=payload.frequency,
        )
        db.add(booking)
        created_bookings.append(booking)

    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            action="booking.recurring_created",
            resource_type="booking",
            resource_id=str(recurrence_group_id),
            metadata_json={
                "recurrence_group_id": str(recurrence_group_id),
                "frequency": payload.frequency,
                "occurrences": payload.occurrences,
            },
        )
    )
    await db.commit()
    for booking in created_bookings:
        await db.refresh(booking)

    return [BookingResponse.model_validate(b) for b in created_bookings]


@router.post(
    "/bookings/waitlist",
    response_model=WaitlistEntryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_waitlist_entry(
    payload: WaitlistEntryCreateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WaitlistEntryResponse:
    """Add a customer to the booking waitlist."""
    entry = WaitlistEntry(
        tenant_id=tenant_id,
        customer_id=payload.customer_id,
        customer_name=payload.customer_name.strip(),
        customer_email=payload.customer_email.strip().lower() if payload.customer_email else None,
        customer_phone=payload.customer_phone.strip() if payload.customer_phone else None,
        service_id=payload.service_id,
        resource_id=payload.resource_id,
        preferred_date=payload.preferred_date,
        status="waiting",
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return WaitlistEntryResponse.model_validate(entry)


@router.delete("/bookings/waitlist/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_waitlist_entry(
    entry_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Remove a waitlist entry belonging to the current tenant."""
    entry = (
        await db.execute(
            select(WaitlistEntry).where(
                WaitlistEntry.id == entry_id,
                WaitlistEntry.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if entry is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="WAITLIST_ENTRY_NOT_FOUND",
            message="Waitlist entry not found.",
        )
    await db.delete(entry)
    await db.commit()
