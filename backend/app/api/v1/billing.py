import hashlib
import hmac
import json
from typing import Annotated, Any, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import require_roles
from app.core.errors import AppError
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.tenancy import Tenant, User

router = APIRouter(prefix="/billing", tags=["billing"])

PLANS: list[dict[str, Any]] = [
    {
        "id": "starter",
        "name": "Starter",
        "price_monthly": 0,
        "limits": {"branches": 1, "users": 2, "messages_per_month": 500},
    },
    {
        "id": "pro",
        "name": "Pro",
        "price_monthly": 49,
        "limits": {"branches": 5, "users": 15, "messages_per_month": 10000},
    },
    {
        "id": "enterprise",
        "name": "Enterprise",
        "price_monthly": 199,
        "limits": {"branches": -1, "users": -1, "messages_per_month": -1},
    },
]


class CheckoutRequest(BaseModel):
    plan: Literal["starter", "pro", "enterprise"]


class CheckoutResponse(BaseModel):
    checkout_url: str
    plan: str


class SubscriptionResponse(BaseModel):
    plan: str
    status: str


def _verify_stripe_signature(raw_body: bytes, sig_header: str | None, secret: str) -> None:
    """Verify Stripe-Signature HMAC-SHA256 header."""
    if not sig_header:
        raise AppError(
            status_code=400,
            code="INVALID_SIGNATURE",
            message="Missing Stripe-Signature header",
        )

    parts: dict[str, str] = {}
    for item in sig_header.split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            parts[k.strip()] = v.strip()

    timestamp = parts.get("t")
    signature = parts.get("v1")
    if not timestamp or not signature:
        raise AppError(
            status_code=400,
            code="INVALID_SIGNATURE",
            message="Malformed Stripe-Signature header",
        )

    signed_payload = f"{timestamp}.{raw_body.decode('utf-8')}"
    expected = hmac.new(
        secret.encode("utf-8"),
        signed_payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, signature):
        raise AppError(
            status_code=400,
            code="INVALID_SIGNATURE",
            message="Invalid Stripe webhook signature",
        )


@router.get("/plans")
async def list_plans() -> list[dict[str, Any]]:
    """Return available subscription plans and their limits."""
    return PLANS


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SubscriptionResponse:
    """Return current tenant subscription plan and status."""
    result = await db.execute(select(Tenant).where(Tenant.id == current_user.tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise AppError(status_code=404, code="TENANT_NOT_FOUND", message="Tenant not found")
    return SubscriptionResponse(plan=tenant.plan, status=tenant.status)


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout_session(
    payload: CheckoutRequest,
    current_user: Annotated[User, Depends(require_roles("owner", "admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CheckoutResponse:
    """Create a Stripe Checkout Session or update tenant plan in sandbox mode."""
    settings = get_settings()
    result = await db.execute(select(Tenant).where(Tenant.id == current_user.tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise AppError(status_code=404, code="TENANT_NOT_FOUND", message="Tenant not found")

    if settings.STRIPE_SECRET_KEY:
        price_map = {
            "pro": settings.STRIPE_PRICE_PRO,
            "enterprise": settings.STRIPE_PRICE_ENTERPRISE,
        }
        price_id = price_map.get(payload.plan, "")
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.stripe.com/v1/checkout/sessions",
                headers={"Authorization": f"Bearer {settings.STRIPE_SECRET_KEY}"},
                data={
                    "mode": "subscription",
                    "line_items[0][price]": price_id,
                    "line_items[0][quantity]": "1",
                    "metadata[tenant_id]": str(current_user.tenant_id),
                    "metadata[plan]": payload.plan,
                    "success_url": "https://app.example.com/billing?status=success",
                    "cancel_url": "https://app.example.com/billing?status=cancel",
                },
            )
            resp.raise_for_status()
            checkout_url = resp.json()["url"]
    else:
        tenant.plan = payload.plan
        checkout_url = (
            f"https://checkout.stripe.com/sandbox?plan={payload.plan}"
            f"&tenant_id={current_user.tenant_id}"
        )

    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="billing.checkout_initiated",
            resource_type="tenant",
            resource_id=str(current_user.tenant_id),
            metadata_json={"plan": payload.plan, "sandbox": not bool(settings.STRIPE_SECRET_KEY)},
        )
    )
    await db.commit()

    return CheckoutResponse(checkout_url=checkout_url, plan=payload.plan)


@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, bool]:
    """Handle Stripe webhook events for subscription lifecycle updates."""
    settings = get_settings()
    raw_body = await request.body()

    if settings.STRIPE_WEBHOOK_SECRET:
        _verify_stripe_signature(
            raw_body,
            request.headers.get("Stripe-Signature"),
            settings.STRIPE_WEBHOOK_SECRET,
        )

    event = json.loads(raw_body)
    event_type = event.get("type", "")
    obj = event.get("data", {}).get("object", {})
    metadata = obj.get("metadata", {})
    tenant_id_str = metadata.get("tenant_id")

    if tenant_id_str and event_type in {
        "checkout.session.completed",
        "customer.subscription.deleted",
    }:
        tenant_id = UUID(tenant_id_str)
        result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()
        if tenant is not None:
            if event_type == "checkout.session.completed":
                new_plan = metadata.get("plan", tenant.plan)
                tenant.plan = new_plan
                tenant.status = "active"
                audit_meta = {"event_type": event_type, "plan": new_plan, "status": "active"}
            else:
                tenant.plan = "starter"
                audit_meta = {"event_type": event_type, "plan": "starter"}

            db.add(
                AuditEvent(
                    tenant_id=tenant.id,
                    actor_user_id=None,
                    action="billing.subscription_updated",
                    resource_type="tenant",
                    resource_id=str(tenant.id),
                    metadata_json=audit_meta,
                )
            )
            await db.commit()

    return {"received": True}
