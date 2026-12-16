from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.revocation import is_token_revoked
from app.core.security import decode_token
from app.db.session import get_db
from app.models.tenancy import User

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


def get_tenant_id(current_user: Annotated[User, Depends(get_current_user)]) -> UUID:
    """Extract the authenticated user's tenant_id for tenant-scoped queries."""
    return current_user.tenant_id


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
