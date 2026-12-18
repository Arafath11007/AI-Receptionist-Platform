# AI Receptionist Platform — Complete User Stories & Status

> **Document Owner:** Project Manager, Software Architect, Strategist & QA Tester  
> **Last Updated:** 2026-12-18  
> **Scope:** Full platform overview across all user roles, modules, completed features, and pending items.

---

## 1. User Roles Overview

| Role | Scope | Primary Responsibilities |
| :--- | :--- | :--- |
| **Super Admin (`super_admin`)** | Platform-wide | Manage all tenants, system health, fixed/system roles, and inspect ("view as") any tenant's workspace. |
| **Tenant Owner (`owner`)** | Single Tenant (All Branches) | Full control over business profile, branches, team, custom roles/permissions, billing/usage, and all operational modules. |
| **Tenant Admin (`admin`)** | Single Tenant (All Branches) | Manage branches, staff, custom roles/permissions, services/resources, knowledge base, and daily operations. |
| **Staff / Custom Role (`staff`, e.g., `receptionist`)** | Tenant / Assigned Branch(es) | Operate Unified Inbox, Bookings, Customers, and Escalations according to module CRUD permissions (`view`, `create`, `edit`, `delete`). |
| **End Customer / Patient** | External (WhatsApp, SMS, Email) | Message the business, ask questions grounded in the Knowledge Base, book/reschedule/cancel appointments, and manage opt-in/opt-out consent. |

---

## 2. Epic 1: Platform Foundation, Tenancy & Multi-Branch RBAC

### Super Admin
- **US-1.1 — Platform Tenant Directory** *(Done)*: As a Super Admin, I land on `/admin` to view, search, and manage all tenants (plan, status, health).
- **US-1.2 — Tenant Inspection ("View As Tenant")** *(Done)*: As a Super Admin, I can click **Inspect** on any tenant row to switch my active context (`X-Tenant-Id` + persistent amber banner) and view/operate that tenant's modules, with an **Exit Tenant** button to return to `/admin`.
- **US-1.3 — Fixed/System Role Management** *(Done)*: As a Super Admin, I can create and manage fixed system roles (`is_system=True`) that cannot be edited or deleted by tenant users.

### Tenant Owner & Admin
- **US-1.4 — Tenant Registration & Onboarding** *(Done)*: As a Business Owner, I can register a tenant, log in, and complete onboarding (business name, industry, tone, greeting, default branch, timezone).
- **US-1.5 — Business Profile & Branches** *(Done)*: As an Owner/Admin, I can update my business profile (`PATCH /tenants/me/profile`) and create/manage multiple branches (`GET/POST /tenants/me/branches`) in `/settings`.
- **US-1.6 — Team & Branch Access Management** *(Done)*: As an Owner/Admin, I can invite staff (`POST /tenants/me/users`), update their role/active status (`PATCH /tenants/me/users/{id}`), and assign them to **All Branches** or specific branches (`PATCH /users/{id}/access`).
- **US-1.7 — Custom Roles & CRUD Permission Matrix** *(Done)*: As an Owner/Admin, I can create custom roles (e.g., `Receptionist`) and configure per-module `View`, `Create`, `Edit`, `Delete` permissions across `Inbox`, `Bookings`, `Customers`, `Knowledge`, `Catalogue`, `Analytics`, and `Settings`.
- **US-1.8 — Immutable Audit Trail** *(Done)*: As an Owner/Admin, all consequential mutations (profile, branches, users, roles, bookings, knowledge, consent, Super Admin inspection) are recorded as `AuditEvent`s and viewable in `/settings` and `/audit-events`.

- **US-1.9 — Password Reset & Email Invite Links** *(Done)*: Self-service forgot-password/reset-password flow and staff invite acceptance via signed JWT tokens.

---

## 3. Epic 2: Multi-Domain Booking Engine & Catalogue

### Tenant Owner / Admin / Staff
- **US-2.1 — Services & Resources Configuration** *(Done)*: In **Settings → Services** (`/catalogue/services`) and **Settings → Resources** (`/catalogue/resources`), I can create, edit, activate/deactivate, and delete services (duration, buffers, price) and resources (doctors, stylists, rooms, equipment).
- **US-2.2 — Resource Weekly Schedules** *(Done)*: On active resources, I can open **Configure Schedule** to set weekly working hours (`Mon`–`Sun`, open/closed toggles, start/end times, *"Copy Monday to weekdays"*).
- **US-2.3 — Resource Time-Off & Exceptions** *(Done)*: Inside **Configure Schedule**, I can add and delete date-specific time-off/exception blocks (`GET/POST/DELETE /catalogue/resources/{id}/exceptions`).
- **US-2.4 — Progressive Slot-Based Booking** *(Done)*: In `/bookings`, I can create a booking by picking **Existing Customer** (or entering name, email, phone) → **Service** → **Resource** → **Date & Clickable Time Slot Pills** (`GET /bookings/slots`).
- **US-2.5 — Booking Lifecycle Actions** *(Done)*: I can **Confirm**, **Complete** (with confirmation dialog), mark **No-Show**, **Reschedule** (via live slot picker), **Cancel** (requiring a cancellation reason; blocked on completed bookings), and **Retry Sync** on failed calendar syncs.
- **US-2.6 — Booking Search & Filters** *(Done)*: I can filter bookings by status, date, resource, and search by patient/customer name, service, resource, or notes.

### Pending (Epic 2)
- **US-2.7 — Live Google Calendar OAuth** *(Done)*: OAuth2 connect/callback/status/disconnect flow (`/integrations/google-calendar/*`) storing tokens in `ChannelConnection` with `AuditEvent` logging and Settings UI.
- **US-2.8 — Recurring, Group & Waitlist Bookings (Phase C)** *(Done)*: Series appointments (`POST /bookings/recurring`), group capacity (`max_concurrent_bookings`), and waitlist management (`/bookings/waitlist`).
- **US-2.9 — Automated Booking Reminders** *(Done)*: Idempotent 24h/2h reminder worker (`dispatch_booking_reminders`) respecting opt-out consent, plus manual **Remind** action (`POST /bookings/{id}/send-reminder`).

---

## 4. Epic 3: Customer / Patient CRM

### Tenant Owner / Admin / Staff
- **US-3.1 — Customer Directory & Search** *(Done)*: In `/customers`, I can view all customers/patients, search by name, phone, or email, filter by `consent_status`, and create new customers.
- **US-3.2 — Automatic Duplicate Detection** *(Done)*: Creating a booking with an existing email or phone automatically links to the existing `Customer` record instead of creating a duplicate.
- **US-3.3 — Customer Profile, Edit & History** *(Done)*: In `/customers/[id]`, I can edit customer details (`PATCH /customers/{id}`), update consent (`opted_in` / `opted_out` / `unknown`), view **Booking History** (with date & time) and **Conversation History**, view **Consent & Activity History** (`AuditEvent`s), **Book Appointment** directly, and **Export Customer Data** (`GET /customers/{id}/export`).

- **US-3.4 — Customer Tags & Internal Notes** *(Done)*: Dedicated tags and internal staff notes on customer profiles, with tag filtering in `/customers`.

---

## 5. Epic 4: Knowledge Base & AI Receptionist

### Tenant Owner / Admin
- **US-4.1 — Knowledge Base Management** *(Done)*: In `/ai/knowledge`, I can create, edit, filter, and delete `FAQ`, `Document`, and `URL` knowledge items (`draft` / `active` / `archived`).
- **US-4.2 — PDF, DOCX & Text Document Upload** *(Done)*: When adding a `Document`, I can upload `.pdf`, `.docx`, `.txt`, `.md`, `.csv`, or `.json` files (`POST /knowledge/upload`), which are parsed server-side, chunked, and embedded into `pgvector` using Gemini `text-embedding-004`.
- **US-4.3 — AI Instructions & Live Sandbox** *(Done)*: In `/ai/instructions`, I can configure tone, greeting, and escalation email, and test prompts live in the **AI Sandbox** (`POST /ai/simulate`) powered by Gemini `gemini-2.5-flash` + RAG + guardrails.
- **US-4.4 — AI Conversational Booking (Phase B)** *(Done)*: When a user asks about availability or confirms a booking in `/ai/simulate` or `/knowledge/query`, the AI automatically invokes `check_availability` (`generate_available_slots`) and `create_booking` tools.

---

## 6. Epic 5: Omnichannel Messaging, Unified Inbox & Escalations

### End Customer & Staff
- **US-5.1 — Omnichannel Webhook Ingestion** *(Done)*: Inbound WhatsApp, SMS, and Email webhooks (`/webhooks/{channel}`) verify signatures, deduplicate by `provider_message_id`, handle `STOP`/`START` opt-out/opt-in keywords, and trigger escalations on human-handover keywords.
- **US-5.2 — Real-Time Unified Inbox** *(Done)*: In `/inbox`, staff can view/search/filter conversations, receive real-time updates via WebSocket (`/ws/inbox`), send replies, assign staff, **Take Over** (pause AI), and **Resume AI**.
- **US-5.3 — Escalation Queue** *(Done)*: In `/escalations`, staff can view open escalations, jump into the conversation, take over, and resolve escalations.

- **US-5.4 — Live Provider Credentials UI** *(Done)*: Per-tenant UI in `/settings` (`GET/PUT /tenants/me/channels/{channel}`) to configure live WhatsApp Cloud API, Twilio SMS, and SMTP/SendGrid credentials with secret masking.

---

## 7. Epic 6: Analytics, Usage Metering & Operations

### Tenant Owner / Admin & Super Admin
- **US-6.1 — Live Dashboard & Analytics** *(Done)*: `/` and `/analytics` display live KPIs (`total_conversations`, `ai_resolution_rate`, `escalation_count`, `confirmed_bookings`), usage metering (`GET /analytics/usage`), and analytics export (`GET /analytics/export`).
- **US-6.2 — System Health Monitoring** *(Done)*: Super Admins can view live API, database, Redis, and LLM provider health (`GET /admin/health`) in `/admin`.

- **US-6.3 — Subscription Billing & Stripe Integration** *(Done)*: Plan catalog, subscription status, Stripe Checkout session + sandbox fallback (`/billing/*`), webhook signature verification, and Settings upgrade UI.
