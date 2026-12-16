# Production Readiness & 26-Point MVP Acceptance Checklist

This checklist tracks all 26 MVP acceptance criteria across architecture, backend, frontend, security, and operations. Items are marked honestly based on current repository verification vs. external-credential or staging blockers.

**Legend:**
- `[x]` **Verified** — Implemented and verified in local/CI checks.
- `[ ]` **Blocked / Pending Staging** — Requires external credentials, live staging infrastructure, or final test run.

---

## 1. Infrastructure & Deployment (1–5)
- [x] **1. Containerized DB & Cache**: `docker-compose.yml` provisions `pgvector/pgvector:pg16` and `redis:7-alpine` with healthchecks.
- [x] **2. Database Schema & Migrations**: Alembic `0001_initial_schema.py` creates all core tables (`tenancy`, `inbox`, `knowledge`, `booking`, `audit`).
- [x] **3. Idempotent Seeding**: `app/db/seed.py` seeds demo tenant, users, services, resources, and knowledge chunks idempotently.
- [x] **4. Health Check Endpoint**: `GET /api/v1/health` returns `200 OK` with service name and version.
- [ ] **5. Production TLS & Reverse Proxy**: *Blocked (Staging)* — Requires staging domain, TLS certificates, and WebSocket-enabled reverse proxy.

## 2. Authentication, RBAC & Multi-Tenancy (6–10)
- [x] **6. Password Hashing & JWT**: `bcrypt` password hashing and JWT access/refresh tokens implemented in `app/core/security.py`.
- [x] **7. Auth Endpoints**: `/api/v1/auth/register`, `/login`, `/me`, `/refresh`, `/logout` implemented.
- [x] **8. Role-Based Access Control**: Role hierarchy (`super_admin` > `owner` > `admin` > `staff`) enforced via `app/core/deps.py`.
- [x] **9. Tenant Isolation**: All tenant-scoped queries filter by `tenant_id` from authenticated user context.
- [x] **10. Tenant & Admin Management**: `/api/v1/tenants/me/*` (profile, branches, usage) and `/api/v1/admin/tenants` (`super_admin`) implemented.

## 3. Unified Inbox, Channels & Real-Time (11–14)
- [x] **11. Unified Inbox & Escalations**: `/api/v1/inbox/*` supports conversations, messages, `takeover`, `resume-ai`, and escalations.
- [x] **12. WebSocket Real-Time Updates**: `WS /api/v1/ws/inbox` broadcasts live conversation/message events via `app/services/realtime.py`.
- [x] **13. Channel Adapters**: `MockChannelAdapter`, `WhatsAppAdapter`, and `TwilioSMSAdapter` implemented.
- [ ] **14. Live WhatsApp / Twilio Webhooks**: *Blocked (External Credentials)* — Requires Meta WhatsApp Business API & Twilio production tokens and public webhook URL.

## 4. AI Engine, Knowledge Base & Guardrails (15–18)
- [x] **15. Guardrails & Tool Validation**: `check_guardrails`, `ALLOWED_TOOLS`, and `validate_tool_call` enforce safe AI behavior.
- [x] **16. RAG & Embeddings**: `rank_chunks` and `embed_text` power `/api/v1/knowledge` and `/api/v1/ai/simulate`.
- [x] **17. Deterministic Fallback**: `LLMClient` falls back to deterministic responses when `GEMINI_API_KEY` is unset.
- [ ] **18. Live Gemini API Verification**: *Blocked (External Credentials)* — Requires production `GEMINI_API_KEY` in staging to verify live LLM latency and token usage.

## 5. Deterministic Booking Engine & Calendar Sync (19–21)
- [x] **19. Double-Booking Prevention**: `has_overlap` interval check returns `409 Conflict` on overlapping bookings.
- [x] **20. Catalogue & Booking APIs**: `/api/v1/catalogue/services`, `/api/v1/catalogue/resources`, and `/api/v1/bookings` implemented.
- [ ] **21. Live Google Calendar Sync**: *Blocked (External Credentials)* — `GoogleCalendarConnector` implemented with `pending_sync` fallback; requires Google OAuth2 client credentials in staging.

## 6. Analytics, Audit, Compliance & Testing (22–26)
- [x] **22. Analytics & Audit Trail**: `/api/v1/analytics/summary` and `/api/v1/audit-events` implemented and surfaced in UI.
- [x] **23. DPDP / GDPR Customer Export**: `/api/v1/customers/{id}/export` implemented and accessible from `/customers/[id]`.
- [x] **24. Frontend Build & Typecheck**: Nuxt 3 + Vue 3 + Pinia app builds cleanly and passes `nuxi typecheck`.
- [x] **25. Backend Unit Tests**: `36 passed` in `pytest tests/unit -q`.
- [ ] **26. Full Integration & E2E Suite**: *Blocked (Pending Run)* — `RUN_INTEGRATION_TESTS=1 pytest tests/integration` and `npx playwright test` need final execution against live PostgreSQL and running servers, plus 7 minor `ruff` lint cleanups.
