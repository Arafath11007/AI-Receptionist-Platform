from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import require_roles
from app.core.errors import AppError
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.tenancy import Tenant, User

router = APIRouter(prefix="/admin", tags=["admin"])


class AdminTenantResponse(BaseModel):
    """Tenant summary for super-admin listing."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    plan: str
    status: str
    created_at: datetime


class AdminTenantUpdateRequest(BaseModel):
    """Payload for super-admin tenant plan/status updates."""

    plan: str | None = None
    status: Literal["active", "suspended", "trial"] | None = None


class AdminSystemHealthResponse(BaseModel):
    """System and provider health status for super-admin operations."""

    status: Literal["ok", "degraded"]
    database: Literal["ok", "error"]
    redis: Literal["configured", "unconfigured"]
    llm_provider: Literal["configured", "unconfigured"]
    checked_at: datetime


@router.get("/tenants", response_model=list[AdminTenantResponse])
async def list_all_tenants(
    _current_user: Annotated[User, Depends(require_roles("super_admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AdminTenantResponse]:
    """List all tenants (super_admin only)."""
    result = await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))
    tenants = result.scalars().all()
    return [AdminTenantResponse.model_validate(tenant) for tenant in tenants]


@router.patch("/tenants/{tenant_id}", response_model=AdminTenantResponse)
async def update_tenant_admin(
    tenant_id: UUID,
    payload: AdminTenantUpdateRequest,
    _current_user: Annotated[User, Depends(require_roles("super_admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminTenantResponse:
    """Update a tenant's plan or status (super_admin only)."""
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise AppError(
            status_code=404,
            code="TENANT_NOT_FOUND",
            message="Tenant not found.",
        )

    if payload.plan is not None:
        tenant.plan = payload.plan
    if payload.status is not None:
        tenant.status = payload.status

    await db.commit()
    await db.refresh(tenant)
    return AdminTenantResponse.model_validate(tenant)


@router.post("/tenants/{tenant_id}/context", response_model=AdminTenantResponse)
async def enter_tenant_context(
    tenant_id: UUID,
    current_user: Annotated[User, Depends(require_roles("super_admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminTenantResponse:
    """Record super-admin entry into a target tenant's inspection context."""
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise AppError(
            status_code=404,
            code="TENANT_NOT_FOUND",
            message="Tenant not found.",
        )

    db.add(
        AuditEvent(
            tenant_id=tenant.id,
            actor_user_id=current_user.id,
            action="super_admin.tenant_context.enter",
            resource_type="tenant",
            resource_id=str(tenant_id),
        )
    )
    await db.commit()
    return AdminTenantResponse.model_validate(tenant)


@router.delete("/tenants/context")
async def exit_tenant_context(
    current_user: Annotated[User, Depends(require_roles("super_admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    """Record super-admin exit from tenant inspection context."""
    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="super_admin.tenant_context.exit",
            resource_type="tenant",
            resource_id=None,
        )
    )
    await db.commit()
    return {"status": "ok"}


@router.get("/health", response_model=AdminSystemHealthResponse)
async def get_system_health(
    _current_user: Annotated[User, Depends(require_roles("super_admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminSystemHealthResponse:
    """Return database and external provider configuration health (super_admin only)."""
    db_status: Literal["ok", "error"] = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    settings = get_settings()
    redis_status: Literal["configured", "unconfigured"] = (
        "configured" if bool(getattr(settings, "redis_url", None)) else "unconfigured"
    )
    llm_status: Literal["configured", "unconfigured"] = (
        "configured"
        if bool(getattr(settings, "openai_api_key", None))
        else "unconfigured"
    )

    overall_status: Literal["ok", "degraded"] = "ok" if db_status == "ok" else "degraded"
    return AdminSystemHealthResponse(
        status=overall_status,
        database=db_status,
        redis=redis_status,
        llm_provider=llm_status,
        checked_at=datetime.now(UTC),
    )
