from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_tenant_id, require_roles
from app.core.errors import AppError
from app.core.security import hash_password
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.booking import Booking
from app.models.inbox import Conversation
from app.models.knowledge import KnowledgeItem
from app.models.tenancy import Branch, BusinessProfile, ChannelConnection, Tenant, User

router = APIRouter(prefix="/tenants", tags=["tenants"])


def _record_audit_event(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    actor_user_id: UUID,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> None:
    """Stage an immutable audit event in the current database transaction."""
    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=metadata_json or {},
        )
    )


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

    await db.flush()
    _record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="tenant.profile.updated",
        resource_type="business_profile",
        resource_id=str(profile.id),
        metadata_json={"updated_fields": sorted(update_data.keys())},
    )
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
    await db.flush()
    _record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="tenant.branch.created",
        resource_type="branch",
        resource_id=str(branch.id),
        metadata_json={
            "name": branch.name,
            "timezone": branch.timezone,
            "is_default": branch.is_default,
        },
    )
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


class TenantUserResponse(BaseModel):
    """Tenant staff/user representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TenantUserCreateRequest(BaseModel):
    """Payload for inviting/creating a staff user in the current tenant."""

    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(min_length=1, max_length=255)
    role: Literal["owner", "admin", "staff"] = "staff"
    password: str = Field(min_length=8, max_length=128)


class TenantUserUpdateRequest(BaseModel):
    """Payload for updating a tenant user's role or active status."""

    role: Literal["owner", "admin", "staff"] | None = None
    is_active: bool | None = None


@router.get("/me/users", response_model=list[TenantUserResponse])
async def list_my_users(
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TenantUserResponse]:
    """List all users belonging to the current tenant (owner/admin only)."""
    result = await db.execute(
        select(User)
        .where(User.tenant_id == current_user.tenant_id)
        .order_by(User.created_at.asc())
    )
    users = result.scalars().all()
    return [TenantUserResponse.model_validate(user) for user in users]


@router.post(
    "/me/users",
    response_model=TenantUserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_my_user(
    payload: TenantUserCreateRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenantUserResponse:
    """Create/invite a staff user for the current tenant (owner/admin only)."""
    email = payload.email.strip().lower()
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise AppError(
            status_code=409,
            code="EMAIL_ALREADY_EXISTS",
            message="A user with this email already exists.",
        )

    user = User(
        tenant_id=current_user.tenant_id,
        email=email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    _record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="tenant.user.created",
        resource_type="user",
        resource_id=str(user.id),
        metadata_json={"email": user.email, "role": user.role},
    )
    await db.commit()
    await db.refresh(user)
    return TenantUserResponse.model_validate(user)


@router.patch("/me/users/{user_id}", response_model=TenantUserResponse)
async def update_my_user(
    user_id: UUID,
    payload: TenantUserUpdateRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenantUserResponse:
    """Update a tenant user's role or active status (owner/admin only)."""
    result = await db.execute(
        select(User).where(User.id == user_id, User.tenant_id == current_user.tenant_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise AppError(
            status_code=404,
            code="USER_NOT_FOUND",
            message="User not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)

    if update_data:
        _record_audit_event(
            db,
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="tenant.user.updated",
            resource_type="user",
            resource_id=str(user.id),
            metadata_json=update_data,
        )

    await db.commit()
    await db.refresh(user)
    return TenantUserResponse.model_validate(user)


_VALID_CHANNELS = ("whatsapp", "sms", "email")
_SECRET_KEYS = {"access_token", "auth_token", "smtp_password", "api_key"}
_DEV_ONLY_KEYS = {"openwa_url"}


def _mask_config(config: dict[str, Any], *, include_dev: bool = True) -> dict[str, Any]:
    masked: dict[str, Any] = {}
    for k, v in (config or {}).items():
        if not include_dev and k in _DEV_ONLY_KEYS:
            continue
        if k in _SECRET_KEYS and isinstance(v, str) and v:
            masked[k] = f"****{v[-4:]}" if len(v) > 4 else "****"
        else:
            masked[k] = v
    return masked


class ChannelConnectionResponse(BaseModel):
    """Serialized channel provider connection with masked secrets."""

    channel: str
    is_enabled: bool
    config: dict[str, Any] = Field(default_factory=dict)


class ChannelConnectionUpdateRequest(BaseModel):
    """Payload for updating a channel provider connection."""

    is_enabled: bool = False
    config: dict[str, Any] = Field(default_factory=dict)


@router.get("/me/channels", response_model=list[ChannelConnectionResponse])
async def list_my_channels(
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ChannelConnectionResponse]:
    """List all messaging channel configurations for the current tenant."""
    rows = (
        await db.execute(
            select(ChannelConnection).where(ChannelConnection.tenant_id == current_user.tenant_id)
        )
    ).scalars().all()
    by_channel = {r.channel: r for r in rows}
    result: list[ChannelConnectionResponse] = []
    include_dev = current_user.role == "super_admin"
    for ch in _VALID_CHANNELS:
        conn = by_channel.get(ch)
        result.append(
            ChannelConnectionResponse(
                channel=ch,
                is_enabled=conn.is_enabled if conn else False,
                config=_mask_config(conn.config_json, include_dev=include_dev) if conn else {},
            )
        )
    return result


@router.put("/me/channels/{channel}", response_model=ChannelConnectionResponse)
async def update_my_channel(
    channel: str,
    payload: ChannelConnectionUpdateRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChannelConnectionResponse:
    """Create or update a messaging channel configuration (owner/admin only)."""
    if channel not in _VALID_CHANNELS:
        raise AppError(
            status_code=400,
            code="INVALID_CHANNEL",
            message=f"Channel must be one of: {', '.join(_VALID_CHANNELS)}.",
        )

    conn = (
        await db.execute(
            select(ChannelConnection).where(
                ChannelConnection.tenant_id == current_user.tenant_id,
                ChannelConnection.channel == channel,
            )
        )
    ).scalar_one_or_none()

    is_super_admin = current_user.role == "super_admin"
    existing_cfg = dict(conn.config_json) if conn else {}
    new_cfg: dict[str, Any] = {}
    for k, v in (payload.config or {}).items():
        if k in _DEV_ONLY_KEYS and not is_super_admin:
            if v is not None and v != "":
                raise AppError(
                    status_code=403,
                    code="FORBIDDEN",
                    message="Developer mode settings can only be modified by a super admin.",
                )
            continue
        if k in _SECRET_KEYS and isinstance(v, str) and v.startswith("****"):
            if k in existing_cfg:
                new_cfg[k] = existing_cfg[k]
        elif v is not None and v != "":
            new_cfg[k] = v
    if not is_super_admin:
        for dev_key in _DEV_ONLY_KEYS:
            if dev_key in existing_cfg:
                new_cfg[dev_key] = existing_cfg[dev_key]

    if conn is None:
        conn = ChannelConnection(
            tenant_id=current_user.tenant_id,
            channel=channel,
            is_enabled=payload.is_enabled,
            config_json=new_cfg,
        )
        db.add(conn)
    else:
        conn.is_enabled = payload.is_enabled
        conn.config_json = new_cfg

    await db.flush()
    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="tenant.channel.updated",
            resource_type="channel_connection",
            resource_id=str(conn.id),
            metadata_json={"channel": channel, "is_enabled": payload.is_enabled},
        )
    )
    await db.commit()
    return ChannelConnectionResponse(
        channel=conn.channel,
        is_enabled=conn.is_enabled,
        config=_mask_config(conn.config_json, include_dev=is_super_admin),
    )
