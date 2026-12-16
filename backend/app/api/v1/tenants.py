from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_tenant_id, require_roles
from app.core.errors import AppError
from app.db.session import get_db
from app.models.booking import Booking
from app.models.inbox import Conversation
from app.models.knowledge import KnowledgeItem
from app.models.tenancy import Branch, BusinessProfile, Tenant, User

router = APIRouter(prefix="/tenants", tags=["tenants"])


class BusinessProfileResponse(BaseModel):
    """Business profile representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    industry: str | None
    greeting: str | None
    tone: str
    escalation_email: str | None
    business_hours_json: dict[str, Any]


class TenantResponse(BaseModel):
    """Tenant representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    plan: str
    status: str
    business_profile: BusinessProfileResponse | None = None


class BusinessProfileUpdateRequest(BaseModel):
    """Payload for updating the current tenant's business profile."""

    industry: str | None = Field(default=None, max_length=128)
    greeting: str | None = None
    tone: str | None = Field(default=None, max_length=64)
    escalation_email: str | None = Field(
        default=None, min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    business_hours_json: dict[str, Any] | None = None


@router.get("/me", response_model=TenantResponse)
async def get_my_tenant(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenantResponse:
    """Return the current authenticated user's tenant and business profile."""
    tenant_result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = tenant_result.scalar_one_or_none()
    if tenant is None:
        raise AppError(
            status_code=404,
            code="TENANT_NOT_FOUND",
            message="Tenant not found.",
        )

    profile_result = await db.execute(
        select(BusinessProfile).where(BusinessProfile.tenant_id == tenant_id)
    )
    profile = profile_result.scalar_one_or_none()

    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        slug=tenant.slug,
        plan=tenant.plan,
        status=tenant.status,
        business_profile=(
            BusinessProfileResponse.model_validate(profile) if profile is not None else None
        ),
    )


@router.patch("/me/profile", response_model=BusinessProfileResponse)
async def update_my_business_profile(
    payload: BusinessProfileUpdateRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BusinessProfileResponse:
    """Update the current tenant's business profile (owner/admin only)."""
    result = await db.execute(
        select(BusinessProfile).where(BusinessProfile.tenant_id == current_user.tenant_id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        profile = BusinessProfile(tenant_id=current_user.tenant_id)
        db.add(profile)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(profile, field, value)

    await db.commit()
    await db.refresh(profile)
    return BusinessProfileResponse.model_validate(profile)


class BranchResponse(BaseModel):
    """Branch representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    name: str
    timezone: str
    address: str | None
    is_default: bool
    created_at: datetime


class BranchCreateRequest(BaseModel):
    """Payload for creating a branch for the current tenant."""

    name: str = Field(min_length=1, max_length=255)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    address: str | None = None
    is_default: bool = False


class TenantUsageResponse(BaseModel):
    """Usage summary for the current tenant."""

    conversations_count: int
    bookings_count: int
    knowledge_items_count: int
    plan: str


@router.get("/me/branches", response_model=list[BranchResponse])
async def list_my_branches(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[BranchResponse]:
    """List all branches belonging to the current tenant."""
    result = await db.execute(
        select(Branch).where(Branch.tenant_id == tenant_id).order_by(Branch.created_at.asc())
    )
    branches = result.scalars().all()
    return [BranchResponse.model_validate(branch) for branch in branches]


@router.post(
    "/me/branches",
    response_model=BranchResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_my_branch(
    payload: BranchCreateRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BranchResponse:
    """Create a new branch for the current tenant (owner/admin only)."""
    branch = Branch(
        tenant_id=current_user.tenant_id,
        name=payload.name,
        timezone=payload.timezone,
        address=payload.address,
        is_default=payload.is_default,
    )
    db.add(branch)
    await db.commit()
    await db.refresh(branch)
    return BranchResponse.model_validate(branch)


@router.get("/me/usage", response_model=TenantUsageResponse)
async def get_my_usage(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenantUsageResponse:
    """Return usage summary for the current tenant."""
    tenant_result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = tenant_result.scalar_one_or_none()
    if tenant is None:
        raise AppError(
            status_code=404,
            code="TENANT_NOT_FOUND",
            message="Tenant not found.",
        )

    conversations_count = await db.scalar(
        select(func.count()).select_from(Conversation).where(Conversation.tenant_id == tenant_id)
    )
    bookings_count = await db.scalar(
        select(func.count()).select_from(Booking).where(Booking.tenant_id == tenant_id)
    )
    knowledge_items_count = await db.scalar(
        select(func.count())
        .select_from(KnowledgeItem)
        .where(KnowledgeItem.tenant_id == tenant_id)
    )

    return TenantUsageResponse(
        conversations_count=int(conversations_count or 0),
        bookings_count=int(bookings_count or 0),
        knowledge_items_count=int(knowledge_items_count or 0),
        plan=tenant.plan,
    )
