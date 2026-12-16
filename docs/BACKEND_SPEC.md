# Backend Architecture & Technical Specification
**Project:** AI Receptionist & Front Desk Management Platform  
**Version:** 1.0 (Aligned with PRD v1.1)  
**Target Stack:** Python 3.12+ · FastAPI · SQLAlchemy 2.0 (Async) · Alembic · PostgreSQL 16 + `pgvector` · Redis · S3-compatible Object Storage

---

## 1. Architecture Overview

The backend is designed as a **Python-first modular monolith** with strict domain boundaries. Core SaaS workflows, AI orchestration, channel adapters, and booking logic live in a single deployable FastAPI codebase initially, communicating through typed internal service interfaces.

### Logical Domain Modules
- `auth` — Authentication, JWT/session management, RBAC, and tenant context resolution.
- `tenancy` — Tenants, branches, business profiles, operating hours, holidays, and plans.
- `customers` — Customer profiles, channel identities, consent records, and interaction history.
- `conversations` — Unified inbox, conversation state machine, messages, assignments, and internal notes.
- `ai` — Intent classification, RAG retrieval (`pgvector` + FTS), prompt assembly, tool routing, and guardrails.
- `knowledge` — Knowledge items, document ingestion, chunking, and embedding lifecycle.
- `bookings` — Services, resources, availability calculation, transactional booking creation, and source-of-truth policies.
- `integrations` — Versioned connector framework (Google Calendar first), encrypted credentials, and sync/reconciliation.
- `channels` — Common adapter contract for WhatsApp, SMS, Email, and future Voice extensibility.
- `notifications` — Templated customer/staff alerts and scheduled reminders.
- `audit` — Immutable audit trail and usage metering.

---

## 2. Data Models & Database Schema (PostgreSQL + `pgvector`)

All tenant-owned tables include `tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` and are indexed on `tenant_id` (or composite `(tenant_id, ...)`). Timestamps use `TIMESTAMPTZ` in UTC.

### 2.1 Tenancy & Identity

#### `tenants`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` |
| `name` | `VARCHAR(255)` | `NOT NULL` |
| `slug` | `VARCHAR(100)` | `UNIQUE NOT NULL` |
| `status` | `VARCHAR(32)` | `NOT NULL DEFAULT 'active'` (`trial`, `active`, `suspended`, `cancelled`) |
| `plan_tier` | `VARCHAR(32)` | `NOT NULL DEFAULT 'starter'` (`starter`, `professional`, `business`, `enterprise`) |
| `booking_mode` | `VARCHAR(32)` | `NOT NULL DEFAULT 'native'` (`native`, `external`, `hybrid`) |
| `timezone` | `VARCHAR(64)` | `NOT NULL DEFAULT 'UTC'` (IANA timezone) |
| `locale` | `VARCHAR(16)` | `NOT NULL DEFAULT 'en-US'` |
| `currency` | `VARCHAR(8)` | `NOT NULL DEFAULT 'USD'` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

#### `branches`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `name` | `VARCHAR(255)` | `NOT NULL` |
| `timezone` | `VARCHAR(64)` | `NOT NULL` |
| `address` | `JSONB` | Structured address |
| `phone` | `VARCHAR(32)` | Nullable |
| `operating_hours` | `JSONB` | `NOT NULL` (weekly schedule) |
| `holidays` | `JSONB` | `NOT NULL DEFAULT '[]'` |
| `is_default` | `BOOLEAN` | `NOT NULL DEFAULT false` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Indexes:** `idx_branches_tenant` on `(tenant_id)`.

#### `users`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NULLABLE REFERENCES tenants(id) ON DELETE CASCADE` (`NULL` for platform admins) |
| `email` | `VARCHAR(255)` | `UNIQUE NOT NULL` |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` (Argon2id) |
| `full_name` | `VARCHAR(255)` | `NOT NULL` |
| `role` | `VARCHAR(32)` | `NOT NULL` (`platform_admin`, `tenant_admin`, `branch_manager`, `staff`, `practitioner`) |
| `branch_ids` | `UUID[]` | `NOT NULL DEFAULT '{}'` (scoped branch access) |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT true` |
| `last_login_at` | `TIMESTAMPTZ` | Nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Indexes:** `idx_users_tenant_role` on `(tenant_id, role)`.

#### `business_profiles`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `UNIQUE NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `industry` | `VARCHAR(64)` | `NOT NULL` |
| `description` | `TEXT` | Nullable |
| `ai_tone` | `VARCHAR(64)` | `NOT NULL DEFAULT 'professional'` |
| `ai_instructions` | `TEXT` | System prompt addendum / boundaries |
| `supported_languages` | `VARCHAR(16)[]` | `NOT NULL DEFAULT '{en}'` |
| `escalation_rules` | `JSONB` | `NOT NULL DEFAULT '{}'` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

---

### 2.2 Customers & Conversations

#### `customers`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `full_name` | `VARCHAR(255)` | Nullable |
| `email` | `VARCHAR(255)` | Nullable |
| `phone_e164` | `VARCHAR(32)` | Nullable |
| `whatsapp_id` | `VARCHAR(64)` | Nullable |
| `preferred_channel` | `VARCHAR(16)` | `whatsapp`, `sms`, `email` |
| `preferred_language` | `VARCHAR(16)` | `DEFAULT 'en'` |
| `consent_records` | `JSONB` | `NOT NULL DEFAULT '{}'` (channel opt-in/out, timestamp, source) |
| `metadata` | `JSONB` | `NOT NULL DEFAULT '{}'` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Indexes:**
- `uq_customers_tenant_phone` UNIQUE on `(tenant_id, phone_e164) WHERE phone_e164 IS NOT NULL`
- `uq_customers_tenant_email` UNIQUE on `(tenant_id, email) WHERE email IS NOT NULL`
- `uq_customers_tenant_wa` UNIQUE on `(tenant_id, whatsapp_id) WHERE whatsapp_id IS NOT NULL`

#### `conversations`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `branch_id` | `UUID` | `NULLABLE REFERENCES branches(id) ON DELETE SET NULL` |
| `customer_id` | `UUID` | `NOT NULL REFERENCES customers(id) ON DELETE CASCADE` |
| `channel` | `VARCHAR(16)` | `NOT NULL` (`whatsapp`, `sms`, `email`, `voice`) |
| `status` | `VARCHAR(32)` | `NOT NULL DEFAULT 'open'` (`open`, `ai_active`, `human_takeover`, `waiting_customer`, `resolved`, `closed`) |
| `ai_paused` | `BOOLEAN` | `NOT NULL DEFAULT false` |
| `assigned_user_id` | `UUID` | `NULLABLE REFERENCES users(id) ON DELETE SET NULL` |
| `tags` | `VARCHAR(64)[]` | `NOT NULL DEFAULT '{}'` |
| `summary` | `TEXT` | AI-generated concise summary |
| `last_message_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Indexes:**
- `idx_conv_tenant_status_last` on `(tenant_id, status, last_message_at DESC)`
- `idx_conv_tenant_assigned` on `(tenant_id, assigned_user_id)`

#### `messages`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `conversation_id` | `UUID` | `NOT NULL REFERENCES conversations(id) ON DELETE CASCADE` |
| `direction` | `VARCHAR(16)` | `NOT NULL` (`inbound`, `outbound`, `internal_note`) |
| `sender_type` | `VARCHAR(16)` | `NOT NULL` (`customer`, `ai`, `staff`, `system`) |
| `sender_id` | `UUID` | Nullable (`user_id` or `customer_id`) |
| `content_text` | `TEXT` | Nullable |
| `attachments` | `JSONB` | `NOT NULL DEFAULT '[]'` (S3 object keys, MIME types) |
| `provider_message_id` | `VARCHAR(255)` | Nullable |
| `delivery_status` | `VARCHAR(32)` | `NOT NULL DEFAULT 'pending'` (`pending`, `sent`, `delivered`, `read`, `failed`) |
| `idempotency_key` | `VARCHAR(255)` | Nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Indexes:**
- `idx_msg_conv_created` on `(conversation_id, created_at ASC)`
- `uq_msg_tenant_idemp` UNIQUE on `(tenant_id, idempotency_key) WHERE idempotency_key IS NOT NULL`

#### `escalations`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `conversation_id` | `UUID` | `NOT NULL REFERENCES conversations(id) ON DELETE CASCADE` |
| `reason` | `VARCHAR(64)` | `NOT NULL` (`customer_request`, `low_confidence`, `policy_sensitive`, `tool_failure`, `urgent`) |
| `priority` | `VARCHAR(16)` | `NOT NULL DEFAULT 'normal'` (`low`, `normal`, `high`, `urgent`) |
| `status` | `VARCHAR(32)` | `NOT NULL DEFAULT 'open'` (`open`, `acknowledged`, `resolved`) |
| `assigned_user_id` | `UUID` | `NULLABLE REFERENCES users(id)` |
| `resolution_notes` | `TEXT` | Nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `resolved_at` | `TIMESTAMPTZ` | Nullable |

---

### 2.3 Services, Resources & Bookings

#### `services`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `name` | `VARCHAR(255)` | `NOT NULL` |
| `description` | `TEXT` | Nullable |
| `duration_minutes` | `INTEGER` | `NOT NULL` |
| `buffer_before_minutes` | `INTEGER` | `NOT NULL DEFAULT 0` |
| `buffer_after_minutes` | `INTEGER` | `NOT NULL DEFAULT 0` |
| `price_amount` | `NUMERIC(12,2)` | Nullable |
| `booking_rules` | `JSONB` | `NOT NULL DEFAULT '{}'` (advance notice, cancellation window) |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT true` |

#### `resources`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `branch_id` | `UUID` | `NULLABLE REFERENCES branches(id) ON DELETE SET NULL` |
| `user_id` | `UUID` | `NULLABLE REFERENCES users(id) ON DELETE SET NULL` |
| `name` | `VARCHAR(255)` | `NOT NULL` |
| `resource_type` | `VARCHAR(32)` | `NOT NULL` (`practitioner`, `staff`, `room`, `equipment`, `bay`) |
| `capacity` | `INTEGER` | `NOT NULL DEFAULT 1` |
| `schedule` | `JSONB` | `NOT NULL DEFAULT '{}'` |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT true` |

#### `bookings`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `branch_id` | `UUID` | `NULLABLE REFERENCES branches(id)` |
| `customer_id` | `UUID` | `NOT NULL REFERENCES customers(id)` |
| `service_id` | `UUID` | `NOT NULL REFERENCES services(id)` |
| `resource_id` | `UUID` | `NULLABLE REFERENCES resources(id)` |
| `conversation_id` | `UUID` | `NULLABLE REFERENCES conversations(id)` |
| `start_time` | `TIMESTAMPTZ` | `NOT NULL` |
| `end_time` | `TIMESTAMPTZ` | `NOT NULL` |
| `status` | `VARCHAR(32)` | `NOT NULL` (`pending`, `confirmed`, `rescheduled`, `cancelled`, `completed`, `no_show`, `provisional`) |
| `source_of_truth` | `VARCHAR(32)` | `NOT NULL` (`native`, `external`, `hybrid`) |
| `external_ref_id` | `VARCHAR(255)` | Nullable |
| `sync_status` | `VARCHAR(32)` | `NOT NULL DEFAULT 'not_applicable'` (`not_applicable`, `pending`, `synced`, `failed`) |
| `idempotency_key` | `VARCHAR(255)` | `NOT NULL` |
| `notes` | `TEXT` | Nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Indexes & Concurrency Constraints:**
- `uq_bookings_tenant_idemp` UNIQUE on `(tenant_id, idempotency_key)`
- `idx_bookings_resource_time` on `(tenant_id, resource_id, start_time, end_time) WHERE status IN ('confirmed', 'pending', 'provisional')`
- **PostgreSQL Exclusion Constraint** (for single-capacity resources): `EXCLUDE USING gist (tenant_id WITH =, resource_id WITH =, tstzrange(start_time, end_time) WITH &&) WHERE (status IN ('confirmed', 'pending'))`

---

### 2.4 Knowledge Base, Integrations, Audit & Metering

#### `knowledge_items`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `title` | `VARCHAR(255)` | `NOT NULL` |
| `source_type` | `VARCHAR(32)` | `NOT NULL` (`faq`, `policy`, `document`, `service_info`) |
| `content` | `TEXT` | `NOT NULL` |
| `s3_key` | `VARCHAR(512)` | Nullable |
| `indexing_status` | `VARCHAR(32)` | `NOT NULL DEFAULT 'pending'` (`pending`, `indexed`, `failed`) |
| `version` | `INTEGER` | `NOT NULL DEFAULT 1` |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT true` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

#### `knowledge_chunks`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `knowledge_item_id` | `UUID` | `NOT NULL REFERENCES knowledge_items(id) ON DELETE CASCADE` |
| `chunk_text` | `TEXT` | `NOT NULL` |
| `embedding` | `vector(1536)` | `NOT NULL` |
| `tsv` | `TSVECTOR` | Generated full-text search column |

**Indexes:** `idx_chunks_embedding_hnsw` HNSW index on `(embedding vector_cosine_ops)`, `idx_chunks_tenant` on `(tenant_id)`, `idx_chunks_tsv` GIN on `(tsv)`.

#### `integration_connections`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` |
| `tenant_id` | `UUID` | `NOT NULL REFERENCES tenants(id) ON DELETE CASCADE` |
| `connector_type` | `VARCHAR(64)` | `NOT NULL` (`google_calendar`, `whatsapp_meta`, `twilio_sms`, `smtp_imap`) |
| `connector_version` | `VARCHAR(16)` | `NOT NULL DEFAULT 'v1'` |
| `encrypted_credentials` | `BYTEA` | `NOT NULL` (AES-256-GCM / KMS envelope encrypted) |
| `scopes` | `VARCHAR(128)[]` | `NOT NULL DEFAULT '{}'` |
| `health_status` | `VARCHAR(32)` | `NOT NULL DEFAULT 'healthy'` (`healthy`, `degraded`, `disconnected`) |
| `last_checked_at` | `TIMESTAMPTZ` | Nullable |

#### `audit_events` & `usage_records`
- `audit_events`: `id`, `tenant_id`, `actor_type` (`user`, `ai`, `system`), `actor_id`, `action`, `object_type`, `object_id`, `source_channel`, `before_state` (`JSONB`), `after_state` (`JSONB`), `created_at`.
- `usage_records`: `id`, `tenant_id`, `event_type` (`message_outbound`, `ai_tokens`, `voice_minute`), `quantity`, `unit_cost_usd`, `billing_period`, `created_at`.

---

## 3. API Endpoints (REST & WebSocket)

All REST routes are prefixed with `/api/v1`. Every authenticated endpoint requires `Authorization: Bearer <JWT>` and enforces server-side RBAC + `tenant_id` scoping.

### 3.1 Auth & Tenancy
| Method | Route | Auth / Role | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | Public | Register new tenant + initial `tenant_admin` user. |
| `POST` | `/auth/login` | Public | Authenticate and return access/refresh JWTs. |
| `GET` | `/tenants/me` | Any Tenant User | Get current tenant, branches, and business profile. |
| `PATCH` | `/tenants/me/profile` | `tenant_admin` | Update business profile, AI tone, instructions, escalation rules. |
| `POST` | `/branches` | `tenant_admin` | Create a branch with timezone & operating hours. |

### 3.2 Unified Inbox & Conversations
| Method | Route | Auth / Role | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/conversations` | `staff+` | List/filter conversations (`status`, `channel`, `assigned_user_id`, `q`). |
| `GET` | `/conversations/{id}/messages` | `staff+` | Paginated message history for a conversation. |
| `POST` | `/conversations/{id}/messages` | `staff+` | Send staff reply or internal note (`direction`: `outbound` \| `internal_note`). |
| `POST` | `/conversations/{id}/takeover` | `staff+` | Pause AI (`ai_paused = true`), set `status = human_takeover`, assign staff. |
| `POST` | `/conversations/{id}/resume-ai` | `staff+` | Explicitly return conversation to AI control (`ai_paused = false`). |
| `POST` | `/conversations/{id}/escalations` | `staff+` / Internal | Create escalation record and trigger staff notifications. |

### 3.3 Customers, Services, Resources & Bookings
| Method | Route | Auth / Role | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/customers` | `staff+` | Search/list customers. |
| `PATCH` | `/customers/{id}/consent` | `staff+` | Update channel opt-in/opt-out preferences. |
| `GET` / `POST` | `/services` | `staff+` / `tenant_admin` | List or create bookable services. |
| `GET` / `POST` | `/resources` | `staff+` / `tenant_admin` | List or create staff/room/equipment resources. |
| `GET` | `/bookings/availability` | `staff+` / Internal | Query available slots (`service_id`, `resource_id`, `date_from`, `date_to`). |
| `POST` | `/bookings` | `staff+` / Internal | Create booking (requires `Idempotency-Key` header). |
| `PATCH` | `/bookings/{id}` | `staff+` | Reschedule or update booking. |
| `POST` | `/bookings/{id}/cancel` | `staff+` | Cancel booking and trigger external sync. |

### 3.4 Knowledge, Integrations & Analytics
| Method | Route | Auth / Role | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/knowledge/items` | `tenant_admin` | Upload FAQ/policy/document; enqueues async chunking & embedding. |
| `GET` | `/integrations` | `tenant_admin` | List connected integrations & health status. |
| `POST` | `/integrations/{type}/connect` | `tenant_admin` | Initiate OAuth or store encrypted API credentials. |
| `GET` | `/analytics/overview` | `branch_manager+` | Tenant-scoped metrics (volume, response time, AI resolution, bookings). |

### 3.5 Webhooks (Provider-Facing)
| Method | Route | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` / `POST` | `/webhooks/whatsapp/{tenant_id}` | Provider Signature | Meta/WhatsApp verification & inbound message/status events. |
| `POST` | `/webhooks/sms/{provider}` | Provider Signature | Inbound SMS & delivery receipts. |
| `POST` | `/webhooks/email/{provider}` | Provider Signature | Inbound email & bounce events. |
| `POST` | `/webhooks/calendar/{provider}` | Channel Token | External calendar change notifications. |

### 3.6 Real-Time WebSocket
- **Route:** `WS /api/v1/ws/inbox?token=<JWT>`
- **Events pushed to client:** `conversation.created`, `conversation.updated`, `message.created`, `message.status_updated`, `escalation.created`, `booking.updated`.
- **Tenant isolation:** WebSocket connections subscribe only to Redis Pub/Sub channel `tenant:{tenant_id}:inbox` (filtered by `branch_id` if user is branch-scoped).

---

## 4. Core Backend Services & Third-Party Integrations

### 4.1 Channel Adapter Contract
All messaging channels implement a common `ChannelAdapter` interface:
- `verify_webhook(request) -> bool`
- `parse_inbound(payload) -> InboundMessageEvent`
- `send_message(recipient, content, template_id=None) -> ProviderReceipt`
- `parse_status_callback(payload) -> DeliveryStatusEvent`

**MVP Adapters:**
1. **WhatsApp:** Official WhatsApp Business Platform (Meta Cloud API or BSP). Enforces 24-hour customer service window and approved template messages outside the window.
2. **SMS:** Twilio / regional provider adapter. Handles E.164 normalization, `STOP` opt-out keywords, and delivery receipts.
3. **Email:** Inbound forwarding/webhook (e.g., Postmark/SES/SendGrid) + outbound SMTP/API with `Message-ID` / `In-Reply-To` threading.
4. **Voice (Future Phase):** `ChannelAdapter` is designed so a future `VoiceAdapter` (Twilio Media Streams / SIP / STT+TTS) can emit `InboundMessageEvent` transcripts into the same `conversations` and `bookings` pipeline.

### 4.2 AI Orchestration & Guardrails
- **Pipeline:** Inbound message -> Consent & `ai_paused` check -> Context assembly (last $N$ messages + customer profile) -> Hybrid RAG (`pgvector` cosine similarity + PostgreSQL FTS filtered by `tenant_id`) -> LLM invocation with strict tool allowlist.
- **Registered AI Tools:**
  - `search_business_knowledge(query)`
  - `get_service_options()`
  - `check_availability(service_id, resource_id, date_range)`
  - `create_booking(payload)` (validates required fields & explicit customer confirmation)
  - `reschedule_booking(booking_id, new_slot)`
  - `cancel_booking(booking_id, reason)`
  - `request_human_handover(reason)`
- **Guardrails:** AI never writes directly to SQL or calls arbitrary URLs. All tool calls are validated by deterministic domain services. Multi-signal confidence (retrieval score + intent certainty + policy sensitivity) triggers `request_human_handover` when below threshold.

### 4.3 Booking Engine & External Connectors
- **Availability Engine:** Computes free slots from `branches.operating_hours`, `branches.holidays`, `resources.schedule`, `services.duration_minutes` + buffers, and existing `bookings`.
- **Concurrency Control:** Uses PostgreSQL `SERIALIZABLE` / `SELECT ... FOR UPDATE` + GiST exclusion constraint to guarantee zero double-bookings.
- **Connector Framework:** Versioned Python connectors (`BaseConnector` v1) declaring capabilities (`get_availability`, `create_booking`, `update_booking`, `cancel_booking`, `health_check`). **Google Calendar** is the first connector. If an external write fails, `sync_status` is set to `failed`, a retry job is queued, and the booking is not falsely confirmed.

### 4.4 Background Processing (Redis + Workers)
Async jobs handle:
- Inbound webhook processing (after immediate `200 OK` acknowledgement)
- AI inference & outbound message dispatch
- Knowledge document chunking & embedding generation
- Scheduled booking reminders & external calendar sync retries

---

## 5. Security, Multi-Tenancy & Error Handling Conventions

### 5.1 Multi-Tenancy & Isolation
- **Application Layer:** `TenantContextMiddleware` extracts `tenant_id` from the verified JWT (or signed webhook route) and injects it into the request-scoped DB session.
- **Database Layer:** PostgreSQL Row-Level Security (RLS) policies on all tenant-owned tables (`USING (tenant_id = current_setting('app.current_tenant_id')::uuid)`), providing defense-in-depth against cross-tenant leaks.
- **Retrieval & Cache:** All `pgvector` queries include `WHERE tenant_id = :tenant_id`; all Redis keys are prefixed `t:{tenant_id}:`.

### 5.2 Security & Privacy
- **Encryption:** TLS 1.3 in transit; AES-256-GCM envelope encryption for `integration_connections.encrypted_credentials`.
- **Webhook Security:** Mandatory HMAC-SHA256 signature verification on all inbound provider webhooks.
- **PII Minimization:** Redact/minimize PII in LLM prompts where not required for the active tool call, and strip sensitive fields from application logs.

### 5.3 Idempotency & Error Handling
- **Idempotency:** Inbound webhooks deduplicate on `(tenant_id, provider_message_id)`. Booking/write endpoints require `Idempotency-Key` headers.
- **Standard Error Envelope:**
```json
{
  "error": {
    "code": "BOOKING_SLOT_CONFLICT",
    "message": "The selected time slot is no longer available.",
    "details": { "resource_id": "uuid", "start_time": "2026-12-20T10:00:00Z" },
    "request_id": "req_01J..."
  }
}
```
- **HTTP Status Mapping:** `400` Validation/Bad Request, `401` Unauthenticated, `403` Forbidden (RBAC/Tenant mismatch), `404` Not Found, `409` Conflict (Double booking / Idempotency mismatch), `422` Unprocessable Entity, `429` Rate Limited, `502/503` External Provider Failure.
