import contextlib
import re
from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import bearer_scheme, get_current_user
from app.core.errors import AppError
from app.core.rate_limit import rate_limit_dependency
from app.core.revocation import is_token_revoked, revoke_token
from app.core.security import (
    _create_token,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.tenancy import Branch, BusinessProfile, Tenant, User
from app.services.channels.email import send_smtp_email

router = APIRouter(prefix="/auth", tags=["auth"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "tenant"


class RegisterRequest(BaseModel):
    """Payload for registering a new tenant and owner user."""

    tenant_name: str = Field(min_length=2, max_length=255)
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    branch_name: str = Field(default="Main Branch", min_length=1, max_length=255)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)


class LoginRequest(BaseModel):
    """Payload for user login."""

    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    """Payload for refreshing an access token."""

    refresh_token: str = Field(min_length=1)


class ForgotPasswordRequest(BaseModel):
    """Payload for requesting a password reset link."""

    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ResetPasswordRequest(BaseModel):
    """Payload for resetting a user's password with a reset token."""

    token: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class AcceptInviteRequest(BaseModel):
    """Payload for accepting a staff invite and setting initial credentials."""

    token: str = Field(min_length=1)
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    """JWT token pair response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    """Authenticated user representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool


class AuthResponse(TokenResponse):
    """Authentication response including tokens and user details."""

    user: UserResponse


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_dependency(limit=5, window_seconds=60))],
)
async def register(
    payload: RegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    """Register a new tenant, default branch, business profile, and owner user."""
    existing_user = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing_user.scalar_one_or_none() is not None:
        raise AppError(
            status_code=409,
            code="EMAIL_ALREADY_EXISTS",
            message="A user with this email already exists.",
        )

    base_slug = _slugify(payload.tenant_name)
    slug = base_slug
    existing_slug = await db.execute(select(Tenant).where(Tenant.slug == slug))
    if existing_slug.scalar_one_or_none() is not None:
        slug = f"{base_slug}-{str(hash(payload.email))[-4:]}"

    tenant = Tenant(name=payload.tenant_name, slug=slug)
    db.add(tenant)
    await db.flush()

    branch = Branch(
        tenant_id=tenant.id,
        name=payload.branch_name,
        timezone=payload.timezone,
        is_default=True,
    )
    profile = BusinessProfile(tenant_id=tenant.id)
    user = User(
        tenant_id=tenant.id,
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role="owner",
        is_active=True,
    )
    db.add_all([branch, profile, user])
    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(
        subject=user.id,
        tenant_id=tenant.id,
        role=user.role,
    )
    refresh_token = create_refresh_token(
        subject=user.id,
        tenant_id=tenant.id,
        role=user.role,
    )

    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_dependency(limit=10, window_seconds=60))],
)
async def login(
    payload: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    """Authenticate an existing user with email and password."""
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AppError(
            status_code=401,
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
        )

    if not user.is_active:
        raise AppError(
            status_code=401,
            code="INACTIVE_USER",
            message="User account is inactive.",
        )

    access_token = create_access_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )
    refresh_token = create_refresh_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )

    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: Annotated[User, Depends(get_current_user)]) -> UserResponse:
    """Return the currently authenticated user."""
    return UserResponse.model_validate(current_user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(
    payload: RefreshRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    """Exchange a valid refresh token for a new access and refresh token pair."""
    try:
        claims = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = UUID(claims["sub"])
    except (ValueError, KeyError) as exc:
        raise AppError(
            status_code=401,
            code="INVALID_TOKEN",
            message="Invalid or expired refresh token.",
        ) from exc

    jti = claims.get("jti")
    if jti and await is_token_revoked(str(jti)):
        raise AppError(
            status_code=401,
            code="TOKEN_REVOKED",
            message="Refresh token has been revoked.",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="User not found or inactive.",
        )

    access_token = create_access_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )
    refresh_token = create_refresh_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/logout")
async def logout(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> dict[str, str]:
    """Revoke the caller's JWT if provided and return ok."""
    if credentials and credentials.credentials:
        try:
            claims = decode_token(credentials.credentials, expected_type=None)
            jti = claims.get("jti")
            exp = claims.get("exp")
            if jti and exp:
                await revoke_token(str(jti), int(exp))
        except (ValueError, TypeError):
            pass
    return {"status": "ok"}


def _decode_purpose_token(token: str, expected_type: str) -> UUID:
    """Decode a purpose-scoped JWT and return the subject user UUID."""
    try:
        claims = decode_token(token, expected_type=expected_type)
        return UUID(claims["sub"])
    except (ValueError, KeyError) as exc:
        raise AppError(
            status_code=400,
            code="INVALID_TOKEN",
            message="Invalid or expired token.",
        ) from exc


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    """Request a password reset token without revealing whether the email exists."""
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if user is not None and user.is_active:
        reset_token = _create_token(
            subject=user.id,
            tenant_id=user.tenant_id,
            role=user.role,
            token_type="password_reset",
            expires_delta=timedelta(hours=1),
        )
        with contextlib.suppress(Exception):
            await send_smtp_email(
                to_email=user.email,
                subject="Reset your password",
                body=(
                    "Use this link to reset your password: "
                    f"http://localhost:3001/reset-password?token={reset_token}"
                ),
            )
    return {"status": "ok", "message": "If an account exists, a reset link has been sent."}


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    """Reset a user's password using a valid password_reset token."""
    user_id = _decode_purpose_token(payload.token, "password_reset")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise AppError(
            status_code=400,
            code="INVALID_TOKEN",
            message="Invalid or expired token.",
        )

    user.hashed_password = hash_password(payload.new_password)
    db.add(
        AuditEvent(
            tenant_id=user.tenant_id,
            actor_user_id=user.id,
            action="user.password_reset",
            resource_type="user",
            resource_id=str(user.id),
        )
    )
    await db.commit()
    return {"status": "ok"}


@router.post("/accept-invite", response_model=AuthResponse)
async def accept_invite(
    payload: AcceptInviteRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    """Accept a staff invite token, activate the user, and return auth tokens."""
    user_id = _decode_purpose_token(payload.token, "staff_invite")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise AppError(
            status_code=400,
            code="INVALID_TOKEN",
            message="Invalid or expired token.",
        )

    user.full_name = payload.full_name
    user.hashed_password = hash_password(payload.password)
    user.is_active = True
    db.add(
        AuditEvent(
            tenant_id=user.tenant_id,
            actor_user_id=user.id,
            action="user.invite_accepted",
            resource_type="user",
            resource_id=str(user.id),
        )
    )
    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )
    refresh_token = create_refresh_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )
    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )
