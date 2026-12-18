from collections.abc import Callable, Coroutine
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.revocation import is_token_revoked
from app.core.security import decode_token
from app.db.session import get_db
from app.models.tenancy import Role, Tenant, User, UserBranch

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Resolve and validate the current authenticated user from the Bearer JWT."""
    if credentials is None or not credentials.credentials:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Authentication credentials were not provided.",
        )

    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = UUID(str(payload["sub"]))
        token_tenant_id = UUID(str(payload["tenant_id"]))
    except (ValueError, KeyError) as exc:
        raise AppError(
            status_code=401,
            code="INVALID_TOKEN",
            message="Invalid or expired authentication token.",
        ) from exc

    jti = payload.get("jti")
    if jti and await is_token_revoked(str(jti)):
        raise AppError(
            status_code=401,
            code="TOKEN_REVOKED",
            message="Authentication token has been revoked.",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active or user.tenant_id != token_tenant_id:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="User account is inactive or invalid.",
        )

    return user


async def get_tenant_id(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-Id")] = None,
) -> UUID:
    """Resolve the active tenant_id, allowing super_admin X-Tenant-Id override."""
    if x_tenant_id is None:
        return current_user.tenant_id

    if current_user.role != "super_admin":
        raise AppError(
            status_code=403,
            code="FORBIDDEN",
            message="Tenant context override is restricted to super_admin.",
        )

    try:
        target_tenant_id = UUID(x_tenant_id)
    except ValueError as exc:
        raise AppError(
            status_code=400,
            code="INVALID_TENANT_ID",
            message="Invalid X-Tenant-Id header.",
        ) from exc

    result = await db.execute(select(Tenant.id).where(Tenant.id == target_tenant_id))
    if result.scalar_one_or_none() is None:
        raise AppError(
            status_code=404,
            code="TENANT_NOT_FOUND",
            message="Tenant not found.",
        )

    return target_tenant_id


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Return a dependency that enforces the user has one of the allowed roles."""

    def _role_checker(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if current_user.role == "super_admin":
            return current_user
        if current_user.role not in allowed_roles:
            raise AppError(
                status_code=403,
                code="FORBIDDEN",
                message="You do not have permission to perform this action.",
            )
        return current_user

    return _role_checker


def _has_permission(permissions_json: dict[str, Any], module: str, action: str) -> bool:
    """Evaluate whether a permissions_json mapping grants module:action."""
    wildcard_perms = permissions_json.get("*")
    if isinstance(wildcard_perms, list) and ("*" in wildcard_perms or action in wildcard_perms):
        return True
    if isinstance(wildcard_perms, dict) and (wildcard_perms.get("*") or wildcard_perms.get(action)):
        return True

    module_perms = permissions_json.get(module)
    if isinstance(module_perms, list):
        return action in module_perms or "*" in module_perms
    if isinstance(module_perms, dict):
        return bool(module_perms.get(action) or module_perms.get("*"))
    return False


def require_permission(
    module: str, action: str
) -> Callable[..., Coroutine[Any, Any, User]]:
    """Return a dependency that enforces module:action permission for the current user."""

    async def _permission_checker(
        current_user: Annotated[User, Depends(get_current_user)],
        db: Annotated[AsyncSession, Depends(get_db)],
    ) -> User:
        if current_user.role in {"super_admin", "owner", "admin"}:
            return current_user

        if current_user.role_id is None:
            raise AppError(
                status_code=403,
                code="FORBIDDEN",
                message=f"Missing permission: {module}:{action}.",
            )

        result = await db.execute(select(Role).where(Role.id == current_user.role_id))
        role_obj = result.scalar_one_or_none()
        if role_obj is None or not _has_permission(role_obj.permissions_json or {}, module, action):
            raise AppError(
                status_code=403,
                code="FORBIDDEN",
                message=f"Missing permission: {module}:{action}.",
            )

        return current_user

    return _permission_checker


async def get_allowed_branch_ids(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[UUID] | None:
    """Return allowed branch UUIDs for the user, or None if unrestricted."""
    if current_user.role in {"super_admin", "owner", "admin"} or current_user.all_branches:
        return None

    result = await db.execute(
        select(UserBranch.branch_id).where(UserBranch.user_id == current_user.id)
    )
    return list(result.scalars().all())
