# Product & Engineering Roadmap — AI Receptionist Platform

**Planning Horizon:** MVP (10–14 week hypothesis) → V1 (Hardening & Scale) → V2 (Voice & Operations Expansion)  
**Aligned with:** PRD v1.1

---

## 1. Release Phases Overview

| Phase | Focus | Key Exit Criteria |
| :--- | :--- | :--- |
| **MVP (Stages 0–5)** | Core SaaS foundation, WhatsApp/SMS/Email, AI knowledge & guardrails, native booking + Google Calendar, Unified Inbox, Pilot Hardening. | Pilot businesses complete end-to-end enquiry, booking, and handover workflows with verified tenant isolation and acceptable unit economics. |
| **V1 (Post-MVP)** | Multi-branch operations, additional CRM/calendar connectors, advanced analytics, automated reminders, billing & usage enforcement. | Production-grade multi-location support, automated subscription/overage billing, and expanded connector ecosystem. |
| **V2 (Expansion)** | AI Voice Receptionist, industry packs, visual workflow builder, partner/white-label capabilities. | Live inbound/outbound voice handling on the same core conversation/booking domain; verticalized industry templates. |

---

## 2. MVP Epics & User Stories

### Epic 1: Platform Foundation & Tenancy (Stage 1)
*Covers: FR-001, FR-002, FR-003, FR-025, FR-029*
- **US-1.1:** As a Business Owner, I can register a tenant account and complete onboarding (business name, industry, timezone, operating hours, holidays).
- **US-1.2:** As a Tenant Admin, I can invite staff and assign roles (Owner, Branch Manager, Receptionist, Practitioner) with server-enforced permissions.
- **US-1.3:** As a Platform Admin, I can verify strict tenant isolation so Tenant A can never access Tenant B's data, caches, or search indexes (`AC-01`).
- **US-1.4:** As a Tenant Admin, I can view an immutable audit log of consequential actions (bookings, takeovers, permission/integration changes) (`AC-09`).

### Epic 2: Omnichannel Messaging & AI Orchestration (Stage 2)
*Covers: FR-006, FR-007, FR-008, FR-009, FR-010, FR-011, FR-012, FR-024*
- **US-2.1:** As a Customer, I can message a business via WhatsApp, SMS, or Email and receive grounded answers based on tenant-approved FAQs and documents (`AC-03`).
- **US-2.2:** As a System, I process inbound webhooks idempotently so duplicate provider deliveries never create duplicate messages or bookings (`AC-02`).
- **US-2.3:** As a Tenant Admin, I can configure AI tone, supported languages, boundaries, and upload/manage knowledge base items.
- **US-2.4:** As a System, I respect customer opt-in/opt-out preferences and channel template rules (`AC-08`), and escalate low-confidence or policy-sensitive queries to staff.

### Epic 3: Booking Engine & Calendar Integration (Stage 3)
*Covers: FR-004, FR-005, FR-016, FR-017, FR-018, FR-019, FR-020, FR-021*
- **US-3.1:** As a Tenant Admin, I can configure services (duration, buffers, rules) and bookable resources (staff, rooms, equipment).
- **US-3.2:** As a Customer, I can request, confirm, reschedule, or cancel a booking in my timezone (`AC-11`), with explicit confirmation required before creation (`AC-05`).
- **US-3.3:** As a System, I prevent double-booking using transactional locking when concurrent requests target the same slot (`AC-04`).
- **US-3.4:** As a Tenant Admin, I can connect Google Calendar, choose a source-of-truth mode (`native`, `external`, `hybrid`), and see sync failures clearly surfaced to staff (`AC-06`).

### Epic 4: Front Desk Operations & Unified Inbox (Stage 4)
*Covers: FR-013, FR-014, FR-015, FR-022, FR-023, FR-027*
- **US-4.1:** As a Receptionist, I can view, search, filter, assign, and tag customer conversations across WhatsApp, SMS, and Email in a Unified Inbox.
- **US-4.2:** As a Receptionist, I can take over a conversation from AI, which immediately pauses automated replies until I explicitly resume AI or close the thread (`AC-07`).
- **US-4.3:** As a Staff Member, I can view customer profiles, consent history, and past interactions, and receive notifications for escalations and bookings.

### Epic 5: Pilot Hardening & Operations (Stage 5)
*Covers: FR-026, FR-028, FR-030*
- **US-5.1:** As a Platform Admin, I can monitor channel-provider webhook/API health and surface outages (`AC-10`).
- **US-5.2:** As a Tenant Admin, I can export tenant data and trigger retention/deletion workflows (`AC-12`).
- **US-5.3:** As a Platform Admin, I can meter per-tenant usage (messages, AI tokens) to validate pilot unit economics.

---

## 3. Prioritized Implementation Checklist

### P0 — Must Have (MVP Core)
- [ ] **Discovery (Stage 0):** Select pilot industry, 2–3 design partners, and initial WhatsApp/SMS/Email providers.
- [ ] **Foundation:** FastAPI modular monolith, PostgreSQL + Alembic, Redis, Docker CI/CD, Tenant/User/RBAC models, cross-tenant isolation tests.
- [ ] **Channels:** Common channel adapter contract; WhatsApp, SMS, and Email inbound/outbound adapters with webhook signature verification & idempotency.
- [ ] **AI Layer:** Tenant-scoped `pgvector` + FTS knowledge retrieval, tool allowlist (`search_business_knowledge`, `check_availability`, `create_booking`, `request_human_handover`), guardrails.
- [ ] **Booking Engine:** Services, resources, availability calculation, transactional double-booking lock, Google Calendar connector, source-of-truth enforcement.
- [ ] **Frontend (Vue 3 / Nuxt 3):** Onboarding wizard, Unified Inbox (WebSockets/SSE), Human Takeover controls, Booking & Customer views.
- [ ] **Audit & Compliance:** `AuditEvent` logging, consent/opt-out enforcement, data deletion/retention workflows.

### P1 — Should Have (MVP Polish / V1)
- [ ] Multi-branch setup with branch-scoped staff and operating hours (`FR-003`).
- [ ] Scheduled booking reminders with configurable timing (`FR-023`).
- [ ] Usage metering (`FR-026`), reporting dashboards (`FR-027`), and data export (`FR-028`).
- [ ] Provider health dashboard & automated outage alerting (`FR-030`).
- [ ] Subscription billing, plan limits, and overage enforcement.

### P2 — Later (V2 Expansion)
- [ ] **Voice Receptionist:** Inbound call routing, real-time speech-to-text/TTS, call transfer, transcripts, and voice minute metering.
- [ ] **Additional Connectors:** Industry-specific PMS, CRM, and scheduling integrations.
- [ ] **Industry Packs:** Preconfigured templates, prompts, and workflows for healthcare, salons, automotive, hospitality, and real estate.
- [ ] **Advanced Automation:** Visual workflow builder, cohort analytics, and partner/white-label support.
