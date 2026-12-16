# Phase 2 Security Review — AIReceptionistPlatform

**Scope:** Phase 2 Backend (`backend/app/`) & Frontend (`frontend/stores/`) security controls  
**Status:** Reviewed against current implementation

---

## 1. JWT `jti` Revocation Architecture & Redis Fail-Open Behavior

### Current Implementation
- **Token Generation (`backend/app/core/security.py`):** Every issued JWT includes a unique `jti` claim (`uuid4().hex`) alongside `sub`, `tenant_id`, `role`, `type`, `iat`, and `exp`.
- **Revocation Store (`backend/app/core/revocation.py`):**
  - `revoke_token(jti, exp)` computes `ttl = int(exp - time.time())` and, if positive, stores `revoked_jti:{jti}` in Redis via `SETEX` with that TTL so keys expire automatically when the token would have expired.
  - `is_token_revoked(jti)` checks `EXISTS revoked_jti:{jti}` in Redis.
  - Called during `get_current_user` (`backend/app/core/deps.py`) on every authenticated request, and during logout (`backend/app/api/v1/auth.py`).
- **Fail-Open Behavior:** Both `revoke_token` and `is_token_revoked` wrap Redis calls in `try ... except Exception`, log a warning (`"Redis unavailable during ...; failing open"`), and return `False` (not revoked).

### Security Assessment & Recommendations
- **Trade-off:** Failing open preserves API availability during transient Redis outages, but means a logged-out or compromised token remains valid until `exp` if Redis is unreachable.
- **Recommendations:**
  - Keep access token lifetimes short (e.g., 15 minutes) to bound the fail-open exposure window.
  - Monitor Redis availability and alert on `"failing open"` log events.
  - Reuse a shared `aioredis.Redis` connection pool rather than creating and closing a client per request (`_get_redis_client()`).

---

## 2. Cookie & Session Strategy (`frontdesk_access_token`)

### Current Implementation
- **Frontend Store (`frontend/stores/auth.ts`):**
  - Stores the JWT in a Nuxt `useCookie('frontdesk_access_token', { sameSite: 'lax', default: () => null })` and mirrors it into reactive state (`accessToken`).
  - Because `useCookie` is written client-side in `setSession()`, the cookie is **not `httpOnly`** and is readable by JavaScript (required for the current client-side `Authorization: Bearer <token>` header injection).
- **Backend Auth (`backend/app/api/v1/auth.py`):** Returns `access_token` in the JSON response body; `get_current_user` (`backend/app/core/deps.py`) reads `HTTPBearer` from the `Authorization` header.

### Security Assessment & Recommendations
- **XSS Risk:** A non-`httpOnly` cookie is accessible to `document.cookie` if an XSS vulnerability occurs.
- **Production `httpOnly` / BFF Considerations:**
  - Move token storage to an `httpOnly; Secure; SameSite=Lax` cookie set by a Backend-for-Frontend (BFF) or Nitro server route (`/api/auth/login`, `/api/auth/refresh`, `/api/auth/logout`), so browser JavaScript never touches the raw JWT.
  - When using cookie-based auth on state-changing endpoints, pair `SameSite=Lax` with CSRF protection (e.g., double-submit token or custom header verification).

---

## 3. Redis-Backed Rate Limiting on `/auth/*` and `/webhooks/*`

### Current Implementation
- **Rate Limiter (`backend/app/core/rate_limit.py`):**
  - `rate_limit_dependency(limit, window_seconds)` implements a Redis-backed fixed-window counter keyed by `rate_limit:{request.url.path}:{client_ip}`.
  - Uses `INCR` + `EXPIRE` on first hit, returning `HTTP 429 Too Many Requests` with a `Retry-After` header when `count > limit`.
  - Fails open if Redis is unavailable.
- **Applied Routes:**
  - `POST /api/v1/auth/register`: `limit=5, window_seconds=60` (`backend/app/api/v1/auth.py`)
  - `POST /api/v1/auth/login`: `limit=10, window_seconds=60` (`backend/app/api/v1/auth.py`)
  - `POST /api/v1/webhooks/{channel}` (`backend/app/api/v1/webhooks.py`): **No `rate_limit_dependency` is currently attached.**

### Security Assessment & Recommendations
- **Gap — `/webhooks/*` Unprotected:** While `ingest_webhook` verifies channel signatures (`adapter.verify_signature`), an attacker can still flood the endpoint with invalid-signature requests, consuming CPU/DB resources. Add `rate_limit_dependency` (e.g., `limit=120, window_seconds=60` keyed by IP or `X-Tenant-ID`) to `POST /webhooks/{channel}`.
- **Proxy IP Handling:** `request.client.host` will reflect the reverse proxy IP in production unless `X-Forwarded-For` / `Forwarded` is parsed by Uvicorn (`--proxy-headers`) or trusted proxy middleware.
- **Fixed-Window Boundary:** Fixed windows can allow 2× burst at window boundaries; consider sliding-window or token-bucket in Phase 3 if stricter smoothing is needed.

---

## 4. Structured Logging & PII Redaction

### Current Implementation
- **Logging (`backend/app/`):** Modules (`core/rate_limit.py`, `core/revocation.py`, `services/channels/*`, `services/connectors/google_calendar.py`, `workers/tasks.py`) use Python's standard `logging.getLogger(__name__)` with unstructured string formatting.
- **PII Redaction:** There is currently **no centralized structured logging configuration or PII redaction filter** in `backend/app/core/`.

### Security Assessment & Recommendations
- **Risk:** Unstructured logs risk leaking caller phone numbers, email addresses, message bodies, or JWTs into log aggregators.
- **Recommendations:**
  - Configure JSON structured logging (e.g., `structlog` or `python-json-logger`) with a `correlation_id` / `request_id` and `tenant_id` context processor.
  - Add a centralized redaction filter/processor that masks sensitive keys (`authorization`, `password`, `token`, `phone`, `email`, `secret`) and regex-matches bearer tokens/emails/phone numbers before emission.

---

## 5. Multi-Tenant Isolation & RBAC Verification Summary

### Multi-Tenant Isolation
- **Token & DB Binding (`backend/app/core/deps.py`):** `get_current_user` extracts `token_tenant_id` from the JWT and verifies `user.tenant_id == token_tenant_id` against the database record, rejecting mismatches with `401 UNAUTHORIZED`.
- **Query Scoping:** `get_tenant_id` provides the authenticated user's `tenant_id` to route handlers (`bookings.py`, `inbox.py`, `knowledge.py`, `analytics.py`, `tenants.py`), which filter SQLAlchemy queries with `.where(Model.tenant_id == tenant_id)`.
- **WebSockets (`backend/app/api/v1/ws.py`, `backend/app/services/realtime.py`):** Connections and broadcasts are partitioned by `tenant_id`.
- **Webhooks (`backend/app/api/v1/webhooks.py`):** Resolves `tenant_id` from `X-Tenant-ID` header or payload and validates UUID format.

### RBAC Enforcement
- **Role Dependency (`backend/app/core/deps.py`):** `require_roles(*allowed_roles)` checks `current_user.role in allowed_roles` (with `super_admin` bypass) and raises `403 FORBIDDEN` otherwise.
- **Test Coverage:** Verified by unit tests in `backend/tests/unit/test_auth_rbac.py`, `backend/tests/unit/test_analytics_audit.py`, and `backend/tests/unit/test_inbox_handover.py`.

---

## Actionable Next Steps
1. **Attach `rate_limit_dependency`** to `POST /api/v1/webhooks/{channel}` in `backend/app/api/v1/webhooks.py`.
2. **Add centralized structured logging + PII redaction** in `backend/app/core/` before production deployment.
3. **Plan BFF / `httpOnly` cookie migration** for `frontdesk_access_token` in `frontend/stores/auth.ts` to eliminate client-side JWT exposure.
