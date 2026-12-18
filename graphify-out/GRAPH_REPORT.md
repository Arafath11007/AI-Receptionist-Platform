# Graph Report - AIReceptionistPlatform  (2026-12-17)

## Corpus Check
- 129 files · ~59,187 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: (none) 3, .example 1, .ini 1)

## Summary
- 1169 nodes · 2407 edges · 78 communities (53 shown, 25 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 129 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16
- Community 17
- Community 18
- Community 19
- Community 20
- Community 21
- Community 22
- Community 23
- Community 24
- Community 25
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 31
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 38
- Community 39
- Community 40
- Community 41
- Community 42
- Community 43
- Community 44
- Community 45
- Community 46
- Community 47
- Community 48
- Community 49
- Community 50
- Community 51
- Community 52
- Community 53
- Community 54
- Community 55
- Community 56
- Community 57
- Community 58
- Community 59
- Community 60
- Community 61
- Community 62
- Community 63
- Community 64
- Community 65
- Community 66
- Community 67
- Community 68
- Community 69
- Community 71
- Community 72
- Community 77

## God Nodes (most connected - your core abstractions)
1. `get_db()` - 46 edges
2. `User` - 35 edges
3. `get_tenant_id()` - 33 edges
4. `AppError` - 28 edges
5. `Base` - 23 edges
6. `Conversation` - 23 edges
7. `lucide-vue-next` - 22 edges
8. `get_current_user()` - 21 edges
9. `UUIDPrimaryKeyMixin` - 21 edges
10. `get_settings()` - 20 edges

## Surprising Connections (you probably didn't know these)
- `list_all_tenants()` --uses--> `Tenant`  [INFERRED]
  backend/app/api/v1/admin.py → backend/app/models/tenancy.py
- `list_all_tenants()` --uses--> `User`  [INFERRED]
  backend/app/api/v1/admin.py → backend/app/models/tenancy.py
- `get_analytics_summary()` --uses--> `Conversation`  [INFERRED]
  backend/app/api/v1/analytics.py → backend/app/models/inbox.py
- `get_analytics_summary()` --uses--> `Escalation`  [INFERRED]
  backend/app/api/v1/analytics.py → backend/app/models/inbox.py
- `list_audit_events()` --uses--> `AuditEvent`  [INFERRED]
  backend/app/api/v1/analytics.py → backend/app/models/audit.py

## Import Cycles
- None detected.

## Communities (78 total, 25 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.07
Nodes (22): ConversationDetailResponse, ConversationResponse, EscalationResponse, get_conversation(), _get_tenant_conversation(), list_conversations(), list_escalations(), MessageResponse (+14 more)

### Community 1 - "Community 1"
Cohesion: 0.06
Nodes (21): PIIRedactionFilter, _redact_string(), _redact_value(), _get_redis_client(), rate_limit_dependency(), _rate_limit(), _get_redis_client(), is_token_revoked() (+13 more)

### Community 2 - "Community 2"
Cohesion: 0.11
Nodes (14): BookingCreateRequest, BookingResponse, cancel_booking(), create_booking(), create_resource(), create_service(), get_calendar_connector(), list_bookings() (+6 more)

### Community 3 - "Community 3"
Cohesion: 0.07
Nodes (32): channelMeta, consentMeta, handleKeydown(), handleSend(), inboxStore, mobileView, props, replyText (+24 more)

### Community 4 - "Community 4"
Cohesion: 0.07
Nodes (31): dependencies, lucide-vue-next@^0.468.0, nuxt@^3.15.0, @nuxtjs/tailwindcss@^6.12.2, pinia@^2.3.0, @pinia/nuxt@^0.5.5, vue@^3.5.13, vue-router@^4.5.0 (+23 more)

### Community 5 - "Community 5"
Cohesion: 0.13
Nodes (15): register(), Base, _get_or_create_tenant(), _get_or_create_user(), main(), seed_database(), Resource, Service (+7 more)

### Community 6 - "Community 6"
Cohesion: 0.12
Nodes (11): BranchCreateRequest, BranchResponse, BusinessProfileResponse, BusinessProfileUpdateRequest, create_my_branch(), get_my_tenant(), get_my_usage(), list_my_branches() (+3 more)

### Community 7 - "Community 7"
Cohesion: 0.12
Nodes (17): require_roles(), _role_checker(), AppError, hash_password(), verify_password(), _FakeAsyncSession, _FakeScalarResult, _make_user() (+9 more)

### Community 8 - "Community 8"
Cohesion: 0.07
Nodes (21): { apiFetch }, authStore, Booking, bookings, BookingStatus, cancellingId, creating, fallbackBookings (+13 more)

### Community 9 - "Community 9"
Cohesion: 0.09
Nodes (10): AuthResponse, get_me(), login(), LoginRequest, logout(), refresh_tokens(), RefreshRequest, RegisterRequest (+2 more)

### Community 10 - "Community 10"
Cohesion: 0.15
Nodes (4): BaseConnector, ConnectorError, MockCalendarConnector, test_mock_calendar_connector_success()

### Community 11 - "Community 11"
Cohesion: 0.09
Nodes (24): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, interval, retries, test, timeout, container_name (+16 more)

### Community 12 - "Community 12"
Cohesion: 0.19
Nodes (7): app_error_handler(), _error_response(), _get_request_id(), http_exception_handler(), register_error_handlers(), unhandled_exception_handler(), validation_exception_handler()

### Community 13 - "Community 13"
Cohesion: 0.16
Nodes (7): EmailDeliveryError, test_email_channel_adapter_outbound_and_failure(), test_google_calendar_connector_error_handling(), failing_handler(), test_whatsapp_signature_verification(), test_health_check_returns_ok(), test_unknown_route_returns_standard_error_envelope()

### Community 14 - "Community 14"
Cohesion: 0.09
Nodes (15): { apiFetch }, fallbackItems, filteredItems, formError, items, KnowledgeItem, KnowledgeStatus, loading (+7 more)

### Community 15 - "Community 15"
Cohesion: 0.19
Nodes (11): AnalyticsSummaryResponse, AuditEventListResponse, AuditEventOut, CustomerExportBooking, CustomerExportConversation, CustomerExportProfile, CustomerExportResponse, export_customer_data() (+3 more)

### Community 16 - "Community 16"
Cohesion: 0.14
Nodes (4): get_channel_adapter(), ChannelAdapter, MockChannelAdapter, test_mock_channel_adapter_contract()

### Community 17 - "Community 17"
Cohesion: 0.16
Nodes (6): utcnow(), Conversation, Customer, Escalation, test_full_api_flow_postgres(), test_takeover_resume_ai_and_webhook_idempotency()

### Community 18 - "Community 18"
Cohesion: 0.13
Nodes (13): authStore, navGroups, route, ui, authStore, ui, AuthResponse, AuthTenant (+5 more)

### Community 19 - "Community 19"
Cohesion: 0.14
Nodes (8): _slugify(), check_guardrails(), GuardrailResult, validate_tool_call(), chunk_text(), test_prompt_injection_detection_and_refusal(), test_regulated_advice_refusal_and_escalation(), test_strict_tool_allowlist()

### Community 20 - "Community 20"
Cohesion: 0.17
Nodes (8): embed_text(), _hash_embedding(), _normalize(), cosine_similarity(), rank_chunks(), _tokenize(), test_embed_text_returns_normalized_vector_of_expected_dimension(), test_rank_chunks_orders_by_relevance_and_respects_top_k()

### Community 21 - "Community 21"
Cohesion: 0.15
Nodes (7): LLMClient, AIOrchestrator, orchestrator(), tenant_knowledge(), test_booking_request_never_confirms_without_backend_validation(), test_cross_tenant_knowledge_isolation(), test_unknown_topic_falls_back_without_hallucination()

### Community 22 - "Community 22"
Cohesion: 0.29
Nodes (5): CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin, AuditEvent, KnowledgeChunk

### Community 23 - "Community 23"
Cohesion: 0.11
Nodes (15): { apiFetch }, authStore, businessName, currentStep, errorMessage, greetingMessage, industries, industry (+7 more)

### Community 24 - "Community 24"
Cohesion: 0.11
Nodes (13): { apiFetch }, AuditEvent, auditEvents, auditLoading, auditUsingFallback, channels, FALLBACK_AUDIT_EVENTS, FALLBACK_USAGE (+5 more)

### Community 25 - "Community 25"
Cohesion: 0.17
Nodes (4): health_check(), get_settings(), Settings, create_app()

### Community 26 - "Community 26"
Cohesion: 0.14
Nodes (6): AIResponse, test_escalation_and_human_handover_triggered(), test_knowledge_based_responses_grounded_in_tenant_knowledge(), test_prompt_injection_blocked_and_escalated(), test_unauthorized_tool_execution_refused(), test_knowledge_chunking_and_orchestrator_response()

### Community 27 - "Community 27"
Cohesion: 0.12
Nodes (11): { apiFetch }, creating, fallbackResources, form, formError, loading, ResourceItem, resources (+3 more)

### Community 28 - "Community 28"
Cohesion: 0.12
Nodes (14): { apiFetch }, consentBadgeMap, ConsentStatus, customer, CustomerDetail, customerId, downloadJson(), exportCustomerData() (+6 more)

### Community 29 - "Community 29"
Cohesion: 0.12
Nodes (12): { apiFetch }, form, saved, saveError, saving, simulating, SimulationCitation, SimulationResponse (+4 more)

### Community 30 - "Community 30"
Cohesion: 0.12
Nodes (10): { apiFetch }, creating, fallbackServices, form, formError, loading, ServiceItem, services (+2 more)

### Community 31 - "Community 31"
Cohesion: 0.16
Nodes (4): _get_or_create_conversation(), _get_or_create_customer(), ingest_webhook(), WebhookIngestResponse

### Community 33 - "Community 33"
Cohesion: 0.29
Nodes (7): has_overlap(), _dt(), test_has_overlap_allows_adjacent_slots(), test_has_overlap_ignores_cancelled_bookings(), test_has_overlap_invalid_range_raises(), test_has_overlap_rejects_overlapping_slots(), test_mock_calendar_connector_failure_fallback()

### Community 35 - "Community 35"
Cohesion: 0.19
Nodes (4): do_run_migrations(), run_async_migrations(), run_migrations_offline(), run_migrations_online()

### Community 36 - "Community 36"
Cohesion: 0.17
Nodes (13): build, context, dockerfile, NODE_ENV, NUXT_PUBLIC_API_BASE, NUXT_PUBLIC_WS_BASE, build, container_name (+5 more)

### Community 38 - "Community 38"
Cohesion: 0.30
Nodes (5): create_access_token(), create_refresh_token(), _create_token(), test_jwt_access_and_refresh_roundtrip(), test_tokens_include_unique_jti()

### Community 41 - "Community 41"
Cohesion: 0.17
Nodes (10): AnalyticsSummaryResponse, { apiFetch }, BookingConversionSummary, channelIcons, ChannelMetric, conversionStages, FALLBACK_ANALYTICS, loading (+2 more)

### Community 42 - "Community 42"
Cohesion: 0.17
Nodes (10): { apiFetch }, consentBadgeMap, ConsentStatus, Customer, customers, fallbackCustomers, filteredCustomers, loading (+2 more)

### Community 43 - "Community 43"
Cohesion: 0.18
Nodes (10): networks, staging_internal, services, driver, internal, volumes, caddy_staging_config, caddy_staging_data (+2 more)

### Community 44 - "Community 44"
Cohesion: 0.18
Nodes (8): AdminTenant, { apiFetch }, FALLBACK_TENANTS, filteredTenants, loading, searchQuery, tenants, usingFallback

### Community 47 - "Community 47"
Cohesion: 0.20
Nodes (10): container_name, depends_on, expose, networks, restart, postgres, redis, condition (+2 more)

### Community 48 - "Community 48"
Cohesion: 0.20
Nodes (10): environment, CORS_ORIGINS, DATABASE_URL, DEBUG, ENCRYPTION_KEY, ENVIRONMENT, GEMINI_API_KEY, OPENAI_API_KEY (+2 more)

### Community 49 - "Community 49"
Cohesion: 0.20
Nodes (10): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, networks, restart (+2 more)

### Community 50 - "Community 50"
Cohesion: 0.20
Nodes (7): useApi(), AnalyticsSummary, DashboardKpi, DEFAULT_KPIS, kpis, recentEscalations, upcomingBookings

### Community 52 - "Community 52"
Cohesion: 0.53
Nodes (9): healthcheck, healthcheck, interval, retries, start_period, test, timeout, healthcheck (+1 more)

### Community 53 - "Community 53"
Cohesion: 0.22
Nodes (9): container_name, environment, image, networks, ports, restart, volumes, STAGING_DOMAIN (+1 more)

### Community 54 - "Community 54"
Cohesion: 0.22
Nodes (7): authStore, businessName, email, errorMessage, fullName, isSubmitting, password

### Community 58 - "Community 58"
Cohesion: 0.25
Nodes (6): authStore, email, emailError, errorMessage, isSubmitting, password

### Community 59 - "Community 59"
Cohesion: 0.29
Nodes (7): command, container_name, image, networks, restart, volumes, redis

### Community 60 - "Community 60"
Cohesion: 0.29
Nodes (4): navItems, route, ui, lucide-vue-next

### Community 61 - "Community 61"
Cohesion: 0.29
Nodes (7): apiFetch(), saveInstructions(), deleteKnowledgeItem(), cancelBooking(), toggleActive(), toggleActive(), completeOnboarding()

### Community 64 - "Community 64"
Cohesion: 0.33
Nodes (6): condition, depends_on, backend, frontend, condition, depends_on

### Community 65 - "Community 65"
Cohesion: 0.40
Nodes (4): BadgeVariant, dotClasses, props, variantClasses

## Knowledge Gaps
- **1 isolated node(s):** `ai-receptionist-api`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 613 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_db()` connect `Community 0` to `Community 1`, `Community 2`, `Community 5`, `Community 37`, `Community 6`, `Community 7`, `Community 9`, `Community 15`, `Community 17`, `Community 55`, `Community 31`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
- **Are the 14 inferred relationships involving `User` (e.g. with `list_all_tenants()` and `list_audit_events()`) actually correct?**
  _`User` has 14 INFERRED edges - model-reasoned connections that need verification._
- **What connects `ai-receptionist-api` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.06666666666666667 - nodes in this community are weakly interconnected._
- **Why does `lucide-vue-next` connect `Community 60` to `Community 3`, `Community 4`, `Community 8`, `Community 41`, `Community 42`, `Community 44`, `Community 14`, `Community 18`, `Community 50`, `Community 54`, `Community 23`, `Community 24`, `Community 58`, `Community 27`, `Community 28`, `Community 29`, `Community 30`?**
  _High betweenness centrality (0.046) - this node is a cross-community bridge._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.059322033898305086 - nodes in this community are weakly interconnected._
- **Why does `get_settings()` connect `Community 25` to `Community 1`, `Community 35`, `Community 37`, `Community 38`, `Community 51`, `Community 20`, `Community 21`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._