from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from urllib.parse import urlencode
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Query
from jose import jwt
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import require_roles
from app.core.errors import AppError
from app.core.security import decode_token
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.tenancy import ChannelConnection, User

router = APIRouter(prefix="/integrations/google-calendar", tags=["integrations"])

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar"


class GoogleCalendarAuthUrlResponse(BaseModel):
    auth_url: str


class GoogleCalendarCallbackResponse(BaseModel):
    status: str
    channel: str


class GoogleCalendarStatusResponse(BaseModel):
    connected: bool
    calendar_id: str | None = None


class GoogleCalendarDisconnectResponse(BaseModel):
    status: str


def _build_oauth_state_token(user_id: UUID, tenant_id: UUID) -> str:
    """Create a short-lived signed JWT for Google OAuth state validation."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "type": "google_oauth_state",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


async def _get_google_calendar_connection(
    db: AsyncSession,
    tenant_id: UUID,
) -> ChannelConnection | None:
    """Fetch the google_calendar ChannelConnection for a tenant if it exists."""
    result = await db.execute(
        select(ChannelConnection).where(
            ChannelConnection.tenant_id == tenant_id,
            ChannelConnection.channel == "google_calendar",
        )
    )
    return result.scalar_one_or_none()


@router.get("/auth-url", response_model=GoogleCalendarAuthUrlResponse)
async def get_google_calendar_auth_url(
    current_user: Annotated[User, Depends(require_roles("owner", "admin", "super_admin"))],
) -> GoogleCalendarAuthUrlResponse:
    """Generate a Google OAuth2 authorization URL with a signed state JWT."""
    settings = get_settings()
    state = _build_oauth_state_token(current_user.id, current_user.tenant_id)
    params = urlencode(
        {
            "client_id": settings.GOOGLE_CLIENT_ID or "sandbox-client-id",
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": GOOGLE_CALENDAR_SCOPE,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
    )
    return GoogleCalendarAuthUrlResponse(auth_url=f"{GOOGLE_AUTH_URL}?{params}")


@router.get("/callback", response_model=GoogleCalendarCallbackResponse)
async def google_calendar_callback(
    db: Annotated[AsyncSession, Depends(get_db)],
    code: str = Query(..., min_length=1),
    state: str = Query(..., min_length=1),
) -> GoogleCalendarCallbackResponse:
    """Handle Google OAuth2 callback, exchange code for tokens, and persist connection."""
    try:
        state_payload = decode_token(state, expected_type="google_oauth_state")
        tenant_id = UUID(str(state_payload["tenant_id"]))
        actor_user_id = UUID(str(state_payload["sub"]))
    except (ValueError, KeyError) as exc:
        raise AppError(
            status_code=400,
            code="INVALID_STATE",
            message="Invalid or expired OAuth state token.",
        ) from exc

    settings = get_settings()
    token_data: dict[str, Any]
    if settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
        if resp.status_code != 200:
            raise AppError(
                status_code=400,
                code="OAUTH_TOKEN_EXCHANGE_FAILED",
                message="Failed to exchange authorization code with Google.",
            )
        token_data = resp.json()
    else:
        token_data = {
            "access_token": f"sandbox-access-{code}",
            "refresh_token": f"sandbox-refresh-{code}",
            "token_type": "Bearer",
            "scope": GOOGLE_CALENDAR_SCOPE,
        }

    config_json = {
        "access_token": token_data.get("access_token"),
        "refresh_token": token_data.get("refresh_token"),
        "token_type": token_data.get("token_type", "Bearer"),
        "scope": token_data.get("scope", GOOGLE_CALENDAR_SCOPE),
        "calendar_id": "primary",
    }

    conn = await _get_google_calendar_connection(db, tenant_id)
    if conn is None:
        conn = ChannelConnection(
            tenant_id=tenant_id,
            channel="google_calendar",
            is_enabled=True,
            config_json=config_json,
        )
        db.add(conn)
    else:
        conn.is_enabled = True
        conn.config_json = config_json

    await db.flush()
    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action="integration.google_calendar.connected",
            resource_type="channel_connection",
            resource_id=str(conn.id),
            metadata_json={"channel": "google_calendar"},
        )
    )
    await db.commit()

    return GoogleCalendarCallbackResponse(status="connected", channel="google_calendar")


@router.get("/status", response_model=GoogleCalendarStatusResponse)
async def get_google_calendar_status(
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GoogleCalendarStatusResponse:
    """Return whether Google Calendar is connected for the current tenant."""
    conn = await _get_google_calendar_connection(db, current_user.tenant_id)
    if conn is None or not conn.is_enabled:
        return GoogleCalendarStatusResponse(connected=False, calendar_id=None)

    config = conn.config_json or {}
    has_token = bool(config.get("access_token") or config.get("refresh_token"))
    return GoogleCalendarStatusResponse(
        connected=has_token,
        calendar_id=config.get("calendar_id") if has_token else None,
    )


@router.delete("", response_model=GoogleCalendarDisconnectResponse)
async def disconnect_google_calendar(
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GoogleCalendarDisconnectResponse:
    """Disable Google Calendar integration and clear stored OAuth tokens."""
    conn = await _get_google_calendar_connection(db, current_user.tenant_id)
    resource_id: str | None = None
    if conn is not None:
        conn.is_enabled = False
        conn.config_json = {}
        await db.flush()
        resource_id = str(conn.id)

    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="integration.google_calendar.disconnected",
            resource_type="channel_connection",
            resource_id=resource_id,
            metadata_json={"channel": "google_calendar"},
        )
    )
    await db.commit()

    return GoogleCalendarDisconnectResponse(status="disconnected")
