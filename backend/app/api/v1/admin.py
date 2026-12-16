from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.db.session import get_db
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


@router.get("/tenants", response_model=list[AdminTenantResponse])
async def list_all_tenants(
    _current_user: Annotated[User, Depends(require_roles("super_admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AdminTenantResponse]:
    """List all tenants (super_admin only)."""
    result = await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))
    tenants = result.scalars().all()
    return [AdminTenantResponse.model_validate(tenant) for tenant in tenants]
