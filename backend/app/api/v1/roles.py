from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_tenant_id, require_roles
from app.core.errors import AppError
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.tenancy import Branch, Role, User, UserBranch

router = APIRouter(tags=["roles"])

SYSTEM_ROLE_SLUGS = {"super_admin", "owner", "admin", "staff"}


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID | None
    name: str
    slug: str
    is_system: bool
    permissions_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class RoleCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    slug: str = Field(..., min_length=1, max_length=128)
    is_system: bool = False
    permissions_json: dict[str, Any] = Field(default_factory=dict)


class RoleUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    slug: str | None = Field(default=None, min_length=1, max_length=128)
    permissions_json: dict[str, Any] | None = None


class UserAccessUpdateRequest(BaseModel):
    role_id: UUID | None = None
    all_branches: bool | None = None
    branch_ids: list[UUID] | None = None


class UserAccessOut(BaseModel):
    user_id: UUID
    role: str
    role_id: UUID | None
    all_branches: bool
    branch_ids: list[UUID]


def _audit_event(
    *,
    tenant_id: UUID,
    actor_user_id: UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None,
    metadata_json: dict[str, Any] | None = None,
) -> AuditEvent:
    return AuditEvent(
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        metadata_json=metadata_json or {},
    )


@router.get("/roles", response_model=list[RoleOut])
async def list_roles(
    current_user: Annotated[User, Depends(get_current_user)],
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[RoleOut]:
    """List system roles and custom roles belonging to the active tenant."""
    _ = current_user
    result = await db.execute(
        select(Role)
        .where(or_(Role.is_system.is_(True), Role.tenant_id == tenant_id))
        .order_by(Role.is_system.desc(), Role.name.asc())
    )
    return [RoleOut.model_validate(role) for role in result.scalars().all()]


@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED)
async def create_role(
    payload: RoleCreateRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RoleOut:
    """Create a custom tenant role, or a system role when called by super_admin."""
    if payload.is_system and current_user.role != "super_admin":
        raise AppError(
            status_code=403,
            code="FORBIDDEN",
            message="Only super_admin can create system roles.",
        )

    # Reject system slug collisions for custom roles
    if not payload.is_system and payload.slug in SYSTEM_ROLE_SLUGS:
        raise AppError(
            status_code=409,
            code="ROLE_SLUG_CONFLICT",
            message=f"Slug '{payload.slug}' is reserved for system roles.",
        )

    existing_system = await db.execute(
        select(Role.id).where(Role.is_system.is_(True), Role.slug == payload.slug)
    )
    if existing_system.scalar_one_or_none() is not None:
        raise AppError(
            status_code=409,
            code="ROLE_SLUG_CONFLICT",
            message=f"System role with slug '{payload.slug}' already exists.",
        )

    target_tenant_id = None if payload.is_system else tenant_id
    if target_tenant_id is not None:
        existing_tenant_role = await db.execute(
            select(Role.id).where(Role.tenant_id == target_tenant_id, Role.slug == payload.slug)
        )
        if existing_tenant_role.scalar_one_or_none() is not None:
            raise AppError(
                status_code=409,
                code="ROLE_SLUG_CONFLICT",
                message=f"Role with slug '{payload.slug}' already exists in this tenant.",
            )

    role = Role(
        tenant_id=target_tenant_id,
        name=payload.name,
        slug=payload.slug,
        is_system=payload.is_system,
        permissions_json=payload.permissions_json,
    )
    db.add(role)
    await db.flush()

    db.add(
        _audit_event(
            tenant_id=tenant_id,
            actor_user_id=current_user.id,
            action="role.created",
            resource_type="role",
            resource_id=str(role.id),
            metadata_json={"name": role.name, "slug": role.slug, "is_system": role.is_system},
        )
    )
    await db.commit()
    await db.refresh(role)
    return RoleOut.model_validate(role)


@router.patch("/roles/{role_id}", response_model=RoleOut)
async def update_role(
    role_id: UUID,
    payload: RoleUpdateRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RoleOut:
    """Update a role's name, slug, or permissions_json."""
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if role is None:
        raise AppError(status_code=404, code="ROLE_NOT_FOUND", message="Role not found.")

    if role.is_system and current_user.role != "super_admin":
        raise AppError(
            status_code=403,
            code="FORBIDDEN",
            message="Only super_admin can modify system roles.",
        )

    if not role.is_system and current_user.role != "super_admin" and role.tenant_id != tenant_id:
        raise AppError(status_code=404, code="ROLE_NOT_FOUND", message="Role not found.")

    if payload.slug is not None and payload.slug != role.slug:
        if not role.is_system and payload.slug in SYSTEM_ROLE_SLUGS:
            raise AppError(
                status_code=409,
                code="ROLE_SLUG_CONFLICT",
                message=f"Slug '{payload.slug}' is reserved for system roles.",
            )
        conflict_stmt = select(Role.id).where(Role.slug == payload.slug, Role.id != role.id)
        if role.tenant_id is not None:
            conflict_stmt = conflict_stmt.where(
                or_(Role.is_system.is_(True), Role.tenant_id == role.tenant_id)
            )
        conflict = await db.execute(conflict_stmt)
        if conflict.scalar_one_or_none() is not None:
            raise AppError(
                status_code=409,
                code="ROLE_SLUG_CONFLICT",
                message=f"Role with slug '{payload.slug}' already exists.",
            )
        role.slug = payload.slug

    if payload.name is not None:
        role.name = payload.name
    if payload.permissions_json is not None:
        role.permissions_json = payload.permissions_json

    db.add(
        _audit_event(
            tenant_id=tenant_id,
            actor_user_id=current_user.id,
            action="role.updated",
            resource_type="role",
            resource_id=str(role.id),
            metadata_json={"name": role.name, "slug": role.slug},
        )
    )
    await db.commit()
    await db.refresh(role)
    return RoleOut.model_validate(role)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    role_id: UUID,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a custom role if no users are assigned to it."""
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if role is None:
        raise AppError(status_code=404, code="ROLE_NOT_FOUND", message="Role not found.")

    if role.is_system and current_user.role != "super_admin":
        raise AppError(
            status_code=403,
            code="FORBIDDEN",
            message="Only super_admin can delete system roles.",
        )

    if not role.is_system and current_user.role != "super_admin" and role.tenant_id != tenant_id:
        raise AppError(status_code=404, code="ROLE_NOT_FOUND", message="Role not found.")

    assigned_count_result = await db.execute(
        select(func.count(User.id)).where(User.role_id == role.id)
    )
    if (assigned_count_result.scalar_one() or 0) > 0:
        raise AppError(
            status_code=409,
            code="ROLE_IN_USE",
            message="Cannot delete role while users are assigned to it.",
        )

    db.add(
        _audit_event(
            tenant_id=tenant_id,
            actor_user_id=current_user.id,
            action="role.deleted",
            resource_type="role",
            resource_id=str(role.id),
            metadata_json={"name": role.name, "slug": role.slug},
        )
    )
    await db.delete(role)
    await db.commit()


@router.patch("/users/{user_id}/access", response_model=UserAccessOut)
async def update_user_access(
    user_id: UUID,
    payload: UserAccessUpdateRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserAccessOut:
    """Update a user's assigned role_id (syncing User.role) and branch access."""
    user_result = await db.execute(
        select(User).where(User.id == user_id, User.tenant_id == tenant_id)
    )
    target_user = user_result.scalar_one_or_none()
    if target_user is None:
        raise AppError(status_code=404, code="USER_NOT_FOUND", message="User not found.")

    fields_set = payload.model_fields_set

    if "role_id" in fields_set:
        if payload.role_id is None:
            target_user.role_id = None
        else:
            role_result = await db.execute(
                select(Role).where(
                    Role.id == payload.role_id,
                    or_(Role.is_system.is_(True), Role.tenant_id == tenant_id),
                )
            )
            role_obj = role_result.scalar_one_or_none()
            if role_obj is None:
                raise AppError(status_code=404, code="ROLE_NOT_FOUND", message="Role not found.")
            target_user.role_id = role_obj.id
            target_user.role = role_obj.slug if role_obj.slug in SYSTEM_ROLE_SLUGS else "staff"

    if "all_branches" in fields_set and payload.all_branches is not None:
        target_user.all_branches = payload.all_branches

    if "branch_ids" in fields_set and payload.branch_ids is not None:
        unique_branch_ids = list(dict.fromkeys(payload.branch_ids))
        if unique_branch_ids:
            valid_branches_result = await db.execute(
                select(Branch.id).where(
                    Branch.tenant_id == tenant_id,
                    Branch.id.in_(unique_branch_ids),
                )
            )
            valid_ids = set(valid_branches_result.scalars().all())
            if len(valid_ids) != len(unique_branch_ids):
                raise AppError(
                    status_code=400,
                    code="INVALID_BRANCH_IDS",
                    message="One or more branch_ids do not belong to this tenant.",
                )

        await db.execute(delete(UserBranch).where(UserBranch.user_id == target_user.id))
        for branch_id in unique_branch_ids:
            db.add(UserBranch(user_id=target_user.id, branch_id=branch_id))

    await db.flush()

    branch_rows = await db.execute(
        select(UserBranch.branch_id).where(UserBranch.user_id == target_user.id)
    )
    current_branch_ids = list(branch_rows.scalars().all())

    db.add(
        _audit_event(
            tenant_id=tenant_id,
            actor_user_id=current_user.id,
            action="user.access_updated",
            resource_type="user",
            resource_id=str(target_user.id),
            metadata_json={
                "role": target_user.role,
                "role_id": str(target_user.role_id) if target_user.role_id else None,
                "all_branches": target_user.all_branches,
                "branch_ids": [str(bid) for bid in current_branch_ids],
            },
        )
    )
    await db.commit()
    await db.refresh(target_user)

    return UserAccessOut(
        user_id=target_user.id,
        role=target_user.role,
        role_id=target_user.role_id,
        all_branches=target_user.all_branches,
        branch_ids=current_branch_ids,
    )
