# System Architecture — AI Receptionist & Front Desk Management Platform

**Status:** Baseline Architecture (aligned with PRD v1.1)  
**Target Market:** Multi-industry service businesses (clinics, salons, automotive, hospitality, education, real estate, professional services)  
**Initial Channels:** WhatsApp, SMS, Email (Voice reserved for future phase)

---

## 1. Architecture Overview & Principles

The platform is a **multi-tenant SaaS application** designed as a **Python-first modular monolith** with clear internal domain boundaries. It separates deterministic business logic (booking, permissions, billing, audit) from probabilistic AI orchestration (intent classification, knowledge retrieval, tool proposal).

### Core Architectural Principles
- **Modular Monolith First:** Deploy core backend capabilities as a single FastAPI application with strict internal module boundaries. Extract services (e.g., AI runtime, channel gateway) only when scale, latency, or team ownership justifies it.
- **Channel-Independent Core:** Customer context, conversation state, and workflow execution persist across WhatsApp, SMS, and Email behind a common channel adapter contract.
- **Deterministic Execution & Safe AI:** AI models interpret language and propose actions via registered tools; deterministic backend domain services validate permissions, business rules, and execute writes. AI never has direct database or arbitrary external API access.
- **Tenant Isolation by Design:** Strict tenant scoping enforced at the API, service, cache, retrieval index, and database layers.
- **System-of-Record Clarity:** Explicit booking source-of-truth modes (`native`, `external`, `hybrid`) prevent silent schedule conflicts.
- **Asynchronous & Idempotent:** Acknowledge inbound webhooks immediately; process AI inference, notifications, and external syncs asynchronously via Redis-backed queues using idempotency keys.

```mermaid
flowchart TB
    subgraph Clients["Clients & Channels"]
        WA["WhatsApp Business API"]
        SMS["SMS Provider"]
        Email["Email (IMAP/SMTP/Webhook)"]
        Web["Staff & Admin Web App (Vue 3 / Nuxt 3)"]
    end

    subgraph Edge["API & Gateway Layer"]
        FastAPI["FastAPI Modular Monolith (REST + WebSockets/SSE)"]
        Adapters["Channel Adapters (Signature Verification, Normalization)"]
    end

    subgraph Core["Domain & Orchestration Modules"]
        Tenancy["Tenancy, Auth & RBAC"]
        Conv["Conversations & Unified Inbox"]
        AI["AI Orchestration (RAG, Tool Router, Guardrails)"]
        Booking["Booking Engine (Availability, Locks, Sync)"]
        Notif["Notifications & Escalations"]
        Billing["Usage Metering & Audit"]
    end

    subgraph Async["Background Workers"]
        Workers["Redis-Backed Job Workers (Webhooks, Reminders, Indexing, Sync)"]
    end

    subgraph Data["Data & Storage Layer"]
        PG[("PostgreSQL + pgvector")]
        Redis[("Redis (Cache & Queue)")]
        S3[("S3-Compatible Object Storage")]
    end

    subgraph External["External Systems"]
        LLM["LLM Providers"]
        GCal["Google Calendar & Future Connectors"]
    end

    WA & SMS & Email --> Adapters --> FastAPI
    Web <--> FastAPI
    FastAPI --> Tenancy & Conv & Booking & Notif & Billing
    Conv <--> AI
    AI <--> LLM
    Booking <--> GCal
    FastAPI --> Workers
    Workers --> PG & Redis & S3 & GCal & Adapters
    Tenancy & Conv & AI & Booking & Notif & Billing --> PG & Redis
```

---

## 2. Recommended Technology Stack

| Layer | Technology | Rationale |
| :--- | :--- | :--- |
| **Frontend** | **Vue 3 / Nuxt 3** | Responsive tenant dashboard, unified inbox, onboarding, and staff workspace. |
| **Primary Backend** | **Python + FastAPI** | Python-first modular monolith for core SaaS workflows, typed contracts, and async I/O. |
| **AI Orchestration** | **Python (evaluate LangGraph or Pydantic AI)** | Isolated behind internal interfaces; chosen based on workflow complexity, tool control, and observability. |
| **ORM & Migrations** | **SQLAlchemy + Alembic** | Typed persistence layer and controlled, reviewable schema migrations. |
| **Database** | **PostgreSQL + pgvector** | Transactional source of truth for all core entities; full-text search + tenant-scoped vector retrieval. |
| **Cache & Queue** | **Redis + Background Workers** | Durable job semantics, bounded retries, dead-letter handling, and idempotent consumers. |
| **Realtime Updates** | **WebSockets / Server-Sent Events (SSE)** | Live inbox updates, assignment changes, and booking status without coupling UI to provider callbacks. |
| **Object Storage** | **S3-Compatible Storage** | Private buckets for attachments, knowledge documents, and exports with encryption and lifecycle policies. |
| **Deployment** | **Docker + CI/CD** | Containerized services, separate environments, secrets vault, and automated test suites. |
| **Future Performance** | **Rust (deferred)** | Only introduce if profiling proves a specific high-throughput or latency-critical bottleneck. |

---

## 3. Core Components & Module Boundaries

1. **Web Application (`frontend`):** Tenant onboarding, business/branch configuration, knowledge base management, unified inbox, customer profiles, booking calendar, and analytics.
2. **Primary Application Backend (`api`):**
   - **Tenancy & Auth:** Tenant registration, RBAC (Platform Admin, Business Owner, Branch Manager, Receptionist, Practitioner), branch scoping.
   - **Customers & Conversations:** Identity resolution across channels, consent/opt-out tracking, conversation threading, assignment, and human takeover state.
   - **Booking Domain:** Service catalogue, resource/staff schedules, buffer/holiday rules, availability calculation, transactional double-booking prevention, and source-of-truth enforcement.
   - **Audit & Billing:** Immutable `AuditEvent` logging for consequential writes and `UsageRecord` metering (messages, AI tokens, future voice minutes).
3. **AI Orchestration (`ai`):**
   - Intent classification, entity extraction, tenant-scoped RAG (`search_business_knowledge`), prompt assembly, and tool-call routing.
   - Multi-signal confidence evaluation (retrieval relevance, intent certainty, tool validation, policy sensitivity) to trigger human escalation.
4. **Channel Adapters & Gateway (`channels`):**
   - Unified adapter interface for inbound webhooks, signature validation, outbound messaging, delivery receipts, and template compliance (WhatsApp, SMS, Email).
   - Extensible interface reserved for future **Voice** channel (inbound routing, real-time speech, transcripts).
5. **Integration Framework (`integrations`):**
   - Versioned connector contracts (`get_customer`, `get_availability`, `create_booking`, `update_booking`, `cancel_booking`, `health_check`, `webhook_handler`).
   - Encrypted per-tenant credential storage (`IntegrationConnection`).
6. **Background Processing (`workers`):**
   - Asynchronous webhook processing, AI inference, scheduled reminders, knowledge document indexing, external calendar sync, and retry/dead-letter handling.

---

## 4. Core Data Flows

### 4.1 Inbound Message to AI Response
1. **Webhook Receipt:** Channel adapter receives provider webhook, validates signature, and persists the raw event with an **idempotency key** (preventing duplicate processing).
2. **Identity & Context:** Resolve channel endpoint to `Tenant` / `Branch` and match or create `Customer` and `Conversation`.
3. **Policy & State Check:** Verify customer consent/opt-out, channel window rules, and whether a human staff member has taken over (`human_takeover` state pauses AI).
4. **AI Orchestration:** Retrieve tenant-scoped knowledge (`pgvector` + FTS) and conversation history. LLM generates a response or proposes a registered tool call.
5. **Deterministic Validation:** Backend domain service validates any proposed tool call (e.g., `check_availability`, `create_booking`).
6. **Delivery & Escalation:** Send response via channel adapter and record delivery status. If confidence is low, policy-sensitive, or requested by the customer, trigger **Human Handover**.

### 4.2 Booking Request & Double-Booking Protection
1. AI identifies booking intent and collects required fields per tenant policy.
2. Booking engine calculates availability using business hours, service duration, buffers, holidays, and authoritative schedule (`native` or `external`).
3. Customer explicitly confirms a proposed slot (with timezone clearly stated).
4. **Transactional Lock:** Backend revalidates availability immediately before creation using database-level concurrency control (transactional locking + idempotency key) to prevent concurrent double-booking.
5. **External Sync:** If configured, sync to external calendar (e.g., Google Calendar). If external write fails, do **not** confirm as externally synced; surface failure to staff and retry safely.
6. **Confirmation & Reminders:** Send confirmation to customer, notify staff, schedule reminders, and write `AuditEvent`.

---

## 5. Third-Party Integrations

| Category | MVP Scope | Constraints & Architecture |
| :--- | :--- | :--- |
| **WhatsApp** | Official WhatsApp Business Platform / provider webhooks, templates, delivery receipts. | Enforce 24-hour messaging window, template approval, and opt-in rules. |
| **SMS** | Inbound/outbound SMS, sender ID, delivery status, opt-out handling. | Abstracted behind adapter to handle country-specific telecom/TRAI regulations. |
| **Email** | Inbound capture (connected mailbox or forwarding), outbound replies, threading. | Secure OAuth/SMTP credentials, SPF/DKIM/DMARC alignment, attachment policies. |
| **Calendars** | **Google Calendar** (first external connector). | Versioned connector contract; explicit read/write scopes and reconciliation. |
| **LLM Providers** | Provider-agnostic adapter in AI orchestration layer. | Redact/minimize PII in prompts; no training on customer data. |
| **Voice (Future)** | Reserved channel adapter & telephony integration. | Excluded from MVP; core conversation/booking domains remain channel-agnostic. |

---

## 6. Non-Functional Requirements (NFRs)

- **Security & Privacy:**
  - TLS in transit, encryption at rest, secrets vault for API keys and OAuth tokens.
  - Server-side RBAC enforcement on every endpoint; UI is never a security boundary.
  - PII minimization in LLM prompts and observability logs; tenant-isolated retrieval indexes, caches, and backups.
  - Support data export, retention schedules, and deletion workflows (DPDP Act / GDPR readiness).
- **Tenant Isolation:**
  - Enforced in application services and database constraints/policies; explicitly tested against cross-tenant reads, writes, searches, and exports.
- **Scalability & Performance:**
  - Fast webhook acknowledgement (<200ms target); offload AI inference and external APIs to Redis workers.
  - Independent horizontal scaling of API, background workers, and AI runtime.
- **Reliability & Fault Tolerance:**
  - Bounded retries with exponential backoff, dead-letter queues (DLQ), and idempotent consumers.
  - Provider health monitoring (`FR-030`) with graceful degradation during external outages.
- **Observability & Auditability:**
  - Centralized structured logs, metrics, traces, AI/tool outcome tracking, and immutable `AuditEvent` records for all consequential actions.
- **Localization & Accessibility:**
  - Tenant/branch timezone (with DST handling), locale, currency, and configurable AI languages; keyboard-navigable, responsive dashboard.
