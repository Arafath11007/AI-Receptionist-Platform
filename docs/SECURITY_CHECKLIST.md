# Security & Compliance Checklist

This document tracks security controls, multi-tenant isolation, and data privacy compliance for the AI Receptionist Platform.

---

## 1. Authentication, JWT & RBAC
- [x] **Password Hashing**: Passwords hashed with `bcrypt` (`app/core/security.py`); plaintext passwords are never stored or logged.
- [x] **JWT Tokens**: Signed with `HS256` using `JWT_SECRET_KEY`; separate access and refresh token flows (`/api/v1/auth/login`, `/refresh`).
- [x] **Role Hierarchy**: Enforced via FastAPI dependencies (`app/core/deps.py`): `super_admin` > `owner` > `admin` > `staff`.
- [ ] **Production Secret Rotation**: Replace default `JWT_SECRET_KEY` (`change-me-in-production`) with a 64-byte hex secret in staging/production.
- [ ] **Token Revocation / `httpOnly` Cookies** *(Recommended Hardening)*: Consider Redis-backed JWT blacklist on `/logout` and `httpOnly` cookie storage for browser sessions.

## 2. Multi-Tenant Isolation
- [x] **Tenant Scoping**: Every tenant-owned resource (`branches`, `conversations`, `messages`, `knowledge`, `services`, `resources`, `bookings`, `customers`, `audit_events`) is scoped by `tenant_id` derived from the authenticated user's JWT/DB record—never from untrusted client body parameters.
- [x] **Super Admin Boundary**: Cross-tenant endpoints (`/api/v1/admin/tenants`) are strictly gated to `super_admin` role.
- [x] **WebSocket Auth**: `WS /api/v1/ws/inbox` validates auth context before subscribing to tenant-scoped channels.

## 3. Secrets Management
- [x] **`.gitignore` Protection**: `.env` files are excluded from version control; only `.env.example` with placeholder values is committed.
- [x] **Credential Encryption Key**: `ENCRYPTION_KEY` (32-byte base64) is reserved for encrypting third-party tenant credentials (WhatsApp, Twilio, Google Calendar OAuth tokens) at rest.
- [ ] **Secret Manager Integration**: Store `JWT_SECRET_KEY`, `ENCRYPTION_KEY`, `GEMINI_API_KEY`, and DB credentials in cloud secret manager (AWS Secrets Manager / GCP Secret Manager / Vault) for production.

## 4. Webhook Security (HMAC & Verification)
- [x] **Webhook Endpoint**: `/api/v1/webhooks/{channel}` routes inbound messages to channel adapters.
- [ ] **HMAC Signature Verification in Production**: Ensure `X-Hub-Signature-256` (Meta WhatsApp) and `X-Twilio-Signature` (Twilio SMS) are strictly validated against production app secrets before processing payloads.

## 5. Rate Limiting & Abuse Prevention
- [x] **AI Guardrails**: `check_guardrails` and `validate_tool_call` prevent prompt-injection tool abuse and restrict execution to `ALLOWED_TOOLS`.
- [x] **CORS Policy**: Configured via `CORS_ORIGINS` in `app/core/config.py`; restrict to exact production frontend origin(s).
- [ ] **API & Webhook Rate Limiting**: Configure edge/reverse-proxy rate limiting (e.g., Nginx `limit_req` or API Gateway) and Redis-backed per-tenant rate limits on `/api/v1/auth/login`, `/api/v1/ai/simulate`, and `/api/v1/webhooks/*`.

## 6. DPDP / GDPR Data Privacy & Auditability
- [x] **Customer Data Export**: `GET /api/v1/customers/{id}/export` exports customer profile, conversation history, and bookings in structured JSON (surfaced in `/customers/[id]`).
- [x] **Audit Trail**: Sensitive actions are recorded in `audit_events` and viewable via `/api/v1/audit-events` and `/settings`.
- [ ] **Data Retention & Erasure Policy**: Define automated retention windows and soft/hard-delete procedures for customer PII in production.
