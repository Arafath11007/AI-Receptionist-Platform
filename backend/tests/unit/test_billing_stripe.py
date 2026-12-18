import hashlib
import hmac
import json
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.billing import router as billing_router
from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.errors import register_error_handlers
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.tenancy import Tenant


class _FakeResult:
    def __init__(self, item):
        self._item = item

    def scalar_one_or_none(self):
        return self._item


class _FakeDB:
    def __init__(self, tenant: Tenant) -> None:
        self.tenant = tenant
        self.audit_events: list[AuditEvent] = []
        self.committed = False

    async def execute(self, stmt):
        return _FakeResult(self.tenant)

    def add(self, obj) -> None:
        if isinstance(obj, AuditEvent):
            obj.id = uuid4()
            self.audit_events.append(obj)

    async def commit(self) -> None:
        self.committed = True


def _build_test_app(fake_db: _FakeDB, current_user) -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(billing_router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: current_user
    app.dependency_overrides[get_db] = lambda: fake_db
    return app


def test_list_plans() -> None:
    tenant = Tenant(id=uuid4(), name="Acme", slug="acme", plan="starter", status="active")
    owner = SimpleNamespace(id=uuid4(), tenant_id=tenant.id, role="owner", is_active=True)
    app = _build_test_app(_FakeDB(tenant), owner)

    with TestClient(app) as client:
        res = client.get("/api/v1/billing/plans")
        assert res.status_code == 200
        plans = res.json()
        assert len(plans) == 3
        by_id = {p["id"]: p for p in plans}
        assert by_id["starter"]["price_monthly"] == 0
        assert by_id["pro"]["price_monthly"] == 49
        assert by_id["enterprise"]["price_monthly"] == 199
        assert "limits" in by_id["starter"]


def test_get_subscription() -> None:
    tenant = Tenant(id=uuid4(), name="Acme", slug="acme", plan="pro", status="active")
    owner = SimpleNamespace(id=uuid4(), tenant_id=tenant.id, role="owner", is_active=True)
    app = _build_test_app(_FakeDB(tenant), owner)

    with TestClient(app) as client:
        res = client.get("/api/v1/billing/subscription")
        assert res.status_code == 200
        assert res.json() == {"plan": "pro", "status": "active"}


def test_checkout_sandbox_and_audit(monkeypatch) -> None:
    monkeypatch.setenv("STRIPE_SECRET_KEY", "")
    get_settings.cache_clear()

    tenant = Tenant(id=uuid4(), name="Acme", slug="acme", plan="starter", status="active")
    owner = SimpleNamespace(id=uuid4(), tenant_id=tenant.id, role="owner", is_active=True)
    fake_db = _FakeDB(tenant)
    app = _build_test_app(fake_db, owner)

    with TestClient(app) as client:
        res = client.post("/api/v1/billing/checkout", json={"plan": "pro"})
        assert res.status_code == 200
        body = res.json()
        assert body["plan"] == "pro"
        assert "sandbox" in body["checkout_url"]
        assert tenant.plan == "pro"
        assert fake_db.committed is True
        assert len(fake_db.audit_events) == 1
        assert fake_db.audit_events[0].action == "billing.checkout_initiated"


def test_webhook_happy_path_and_invalid_signature(monkeypatch) -> None:
    secret = "whsec_test_secret"
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", secret)
    get_settings.cache_clear()

    tenant = Tenant(id=uuid4(), name="Acme", slug="acme", plan="starter", status="trialing")
    owner = SimpleNamespace(id=uuid4(), tenant_id=tenant.id, role="owner", is_active=True)
    fake_db = _FakeDB(tenant)
    app = _build_test_app(fake_db, owner)

    payload = json.dumps(
        {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "metadata": {"tenant_id": str(tenant.id), "plan": "enterprise"},
                }
            },
        }
    ).encode("utf-8")

    timestamp = "1700000000"
    sig = hmac.new(
        secret.encode("utf-8"),
        f"{timestamp}.{payload.decode('utf-8')}".encode(),
        hashlib.sha256,
    ).hexdigest()

    with TestClient(app) as client:
        # Invalid signature -> 400 INVALID_SIGNATURE
        bad_res = client.post(
            "/api/v1/billing/webhook",
            content=payload,
            headers={"Stripe-Signature": f"t={timestamp},v1=deadbeef"},
        )
        assert bad_res.status_code == 400
        assert bad_res.json()["error"]["code"] == "INVALID_SIGNATURE"

        # Valid signature -> updates tenant plan & status + audit
        ok_res = client.post(
            "/api/v1/billing/webhook",
            content=payload,
            headers={"Stripe-Signature": f"t={timestamp},v1={sig}"},
        )
        assert ok_res.status_code == 200
        assert ok_res.json() == {"received": True}
        assert tenant.plan == "enterprise"
        assert tenant.status == "active"
        assert len(fake_db.audit_events) == 1
        assert fake_db.audit_events[0].action == "billing.subscription_updated"

        # Subscription deleted -> reverts to starter
        del_payload = json.dumps(
            {
                "type": "customer.subscription.deleted",
                "data": {"object": {"metadata": {"tenant_id": str(tenant.id)}}},
            }
        ).encode("utf-8")
        del_sig = hmac.new(
            secret.encode("utf-8"),
            f"{timestamp}.{del_payload.decode('utf-8')}".encode(),
            hashlib.sha256,
        ).hexdigest()
        del_res = client.post(
            "/api/v1/billing/webhook",
            content=del_payload,
            headers={"Stripe-Signature": f"t={timestamp},v1={del_sig}"},
        )
        assert del_res.status_code == 200
        assert tenant.plan == "starter"
        assert len(fake_db.audit_events) == 2

    get_settings.cache_clear()
