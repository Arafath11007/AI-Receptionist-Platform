# Graph Report - AIReceptionistPlatform  (2026-12-21)

## Corpus Check
- 0 files · ~0 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 2083 nodes · 4928 edges · 117 communities (84 shown, 33 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 363 edges (avg confidence: 0.92)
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
- Community 37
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
- Community 70
- Community 71
- Community 72
- Community 73
- Community 74
- Community 75
- Community 76
- Community 77
- Community 79
- Community 80
- Community 81
- Community 82
- Community 83
- Community 84
- Community 85
- Community 86
- Community 87
- Community 88
- Community 89
- Community 90
- Community 91
- Community 92
- Community 94
- Community 95
- Community 96
- Community 97
- Community 98
- Community 99
- Community 100
- Community 101
- Community 102
- Community 103
- Community 104
- Community 105
- Community 106
- Community 107
- Community 108
- Community 109
- Community 111
- Community 112
- Community 116

## God Nodes (most connected - your core abstractions)
1. `get_db()` - 125 edges
2. `User` - 94 edges
3. `AuditEvent` - 86 edges
4. `AppError` - 85 edges
5. `get_tenant_id()` - 81 edges
6. `get_current_user()` - 45 edges
7. `Customer` - 44 edges
8. `Booking` - 41 edges
9. `Conversation` - 39 edges
10. `require_roles()` - 38 edges

## Surprising Connections (you probably didn't know these)
- `saveInstructions()` --calls--> `apiFetch()`  [INFERRED]
  frontend/pages/ai/instructions.vue → frontend/composables/useApi.ts
- `toggleActive()` --calls--> `apiFetch()`  [INFERRED]
  frontend/pages/catalogue/services.vue → frontend/composables/useApi.ts
- `handleSubmit()` --calls--> `apiFetch()`  [INFERRED]
  frontend/pages/forgot-password.vue → frontend/composables/useApi.ts
- `completeOnboarding()` --calls--> `apiFetch()`  [INFERRED]
  frontend/pages/onboarding.vue → frontend/composables/useApi.ts
- `handleSubmit()` --calls--> `apiFetch()`  [INFERRED]
  frontend/pages/reset-password.vue → frontend/composables/useApi.ts

## Import Cycles
- None detected.

## Communities (117 total, 33 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.02
Nodes (99): activeTab, { apiFetch }, auditActionFilter, AuditEvent, auditEvents, auditLoading, auditPage, auditResourceFilter (+91 more)

### Community 1 - "Community 1"
Cohesion: 0.05
Nodes (32): generate_available_slots(), has_overlap(), _subtract_interval(), TimeSlot, enqueue_job(), process_inbound_webhook_job(), retry_pending_calendar_sync(), _make_user() (+24 more)

### Community 2 - "Community 2"
Cohesion: 0.03
Nodes (56): actionMessage, { apiFetch }, authStore, availableSlots, Booking, bookings, BookingSlot, BookingStatus (+48 more)

### Community 3 - "Community 3"
Cohesion: 0.08
Nodes (26): BranchCreateRequest, BranchResponse, BusinessProfileResponse, BusinessProfileUpdateRequest, ChannelConnectionResponse, ChannelConnectionUpdateRequest, create_my_branch(), create_my_user() (+18 more)

### Community 4 - "Community 4"
Cohesion: 0.07
Nodes (18): check_guardrails(), GuardrailResult, validate_tool_call(), LLMClient, AIOrchestrator, AIResponse, orchestrator(), tenant_knowledge() (+10 more)

### Community 5 - "Community 5"
Cohesion: 0.10
Nodes (21): create_recurring_bookings(), create_resource(), create_resource_exception(), create_service(), create_waitlist_entry(), delete_resource(), delete_resource_exception(), delete_service() (+13 more)

### Community 6 - "Community 6"
Cohesion: 0.06
Nodes (21): _add_months(), _advance_occurrence(), AvailabilityResponse, BookingCancelRequest, BookingCreateRequest, BookingUpdateRequest, check_booking_availability(), RecurringBookingCreateRequest (+13 more)

### Community 7 - "Community 7"
Cohesion: 0.11
Nodes (19): Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin, _get_or_create_tenant(), _get_or_create_user(), main(), seed_database() (+11 more)

### Community 8 - "Community 8"
Cohesion: 0.09
Nodes (18): accept_invite(), AcceptInviteRequest, AuthResponse, _decode_purpose_token(), forgot_password(), ForgotPasswordRequest, get_me(), login() (+10 more)

### Community 9 - "Community 9"
Cohesion: 0.09
Nodes (15): AISimulateRequest, _create_item_chunks(), create_knowledge_item(), delete_knowledge_item(), _extract_document_text(), KnowledgeItemCreateRequest, KnowledgeItemResponse, KnowledgeItemUpdateRequest (+7 more)

### Community 10 - "Community 10"
Cohesion: 0.06
Nodes (32): addException(), { apiFetch }, closeScheduleDrawer(), createDefaultSchedule(), creating, deletingExceptionId, exceptionForm, exceptions (+24 more)

### Community 11 - "Community 11"
Cohesion: 0.05
Nodes (31): { apiFetch }, AuditEvent, auditEvents, auditLoading, consentBadgeMap, consentMessage, customer, CustomerBooking (+23 more)

### Community 12 - "Community 12"
Cohesion: 0.06
Nodes (36): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, interval, retries, test, timeout, container_name (+28 more)

### Community 13 - "Community 13"
Cohesion: 0.13
Nodes (15): assign_conversation(), ConversationDetailResponse, ConversationResponse, get_conversation(), get_customer(), _get_tenant_conversation(), list_conversation_messages(), list_conversations() (+7 more)

### Community 14 - "Community 14"
Cohesion: 0.07
Nodes (31): dependencies, lucide-vue-next@^0.468.0, nuxt@^3.15.0, @nuxtjs/tailwindcss@^6.12.2, pinia@^2.3.0, @pinia/nuxt@^0.5.5, vue@^3.5.13, vue-router@^4.5.0 (+23 more)

### Community 15 - "Community 15"
Cohesion: 0.10
Nodes (6): get_channel_adapter(), ChannelAdapter, InboundMessage, MockChannelAdapter, OutboundMessage, test_mock_channel_adapter_contract()

### Community 16 - "Community 16"
Cohesion: 0.10
Nodes (15): ConversationAssignRequest, ConversationUpdateRequest, create_customer(), CustomerBookingSummary, CustomerConsentUpdateRequest, CustomerCreateRequest, CustomerDetailResponse, CustomerResponse (+7 more)

### Community 17 - "Community 17"
Cohesion: 0.12
Nodes (10): AdminSystemHealthResponse, AdminTenantResponse, AdminTenantUpdateRequest, enter_tenant_context(), exit_tenant_context(), get_system_health(), list_all_tenants(), update_tenant_admin() (+2 more)

### Community 18 - "Community 18"
Cohesion: 0.13
Nodes (14): _run_knowledge_query(), check_availability_tool(), create_booking_tool(), extract_booking_params(), is_availability_intent(), is_confirm_booking_intent(), parse_target_date(), _scalar_result() (+6 more)

### Community 19 - "Community 19"
Cohesion: 0.15
Nodes (13): _audit_event(), create_role(), delete_role(), list_roles(), RoleCreateRequest, RoleOut, RoleUpdateRequest, update_role() (+5 more)

### Community 20 - "Community 20"
Cohesion: 0.09
Nodes (19): navItems, route, ui, authStore, isSuperAdminWithoutTenant, navGroups, route, ui (+11 more)

### Community 21 - "Community 21"
Cohesion: 0.09
Nodes (24): InboxSocketEvent, resolveWsBase(), useInboxSocket(), connect(), handleConversationUpdated(), handleMessageCreated(), actionError, channelLabels (+16 more)

### Community 22 - "Community 22"
Cohesion: 0.11
Nodes (9): downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), downgrade() (+1 more)

### Community 23 - "Community 23"
Cohesion: 0.15
Nodes (13): Booking, Resource, _dt(), _make_db_session(), _add(), test_check_availability_detects_local_overlap(), test_create_booking_writes_audit_and_sync_status(), test_retry_sync_recovers_failed_booking_and_writes_audit() (+5 more)

### Community 24 - "Community 24"
Cohesion: 0.12
Nodes (11): embed_text(), _hash_embedding(), _normalize(), cosine_similarity(), rank_chunks(), _tokenize(), test_embed_text_returns_normalized_vector_of_expected_dimension(), test_prompt_injection_detection_and_refusal() (+3 more)

### Community 25 - "Community 25"
Cohesion: 0.08
Nodes (16): { apiFetch }, editingId, fallbackItems, filteredItems, formError, formItem, items, KnowledgeItem (+8 more)

### Community 26 - "Community 26"
Cohesion: 0.18
Nodes (14): AnalyticsSummaryResponse, AuditEventListResponse, AuditEventOut, CustomerExportBooking, CustomerExportConversation, CustomerExportProfile, CustomerExportResponse, export_customer_data() (+6 more)

### Community 27 - "Community 27"
Cohesion: 0.15
Nodes (10): _build_oauth_state_token(), disconnect_google_calendar(), get_google_calendar_auth_url(), _get_google_calendar_connection(), get_google_calendar_status(), google_calendar_callback(), GoogleCalendarAuthUrlResponse, GoogleCalendarCallbackResponse (+2 more)

### Community 28 - "Community 28"
Cohesion: 0.15
Nodes (9): _extract_whatsapp_phone_number_id(), _get_or_create_conversation(), _get_or_create_customer(), _handle_consent_keywords(), _handle_escalation_trigger(), _handle_whatsapp_ai_reply(), ingest_webhook(), WebhookIngestResponse (+1 more)

### Community 29 - "Community 29"
Cohesion: 0.16
Nodes (5): BaseConnector, ConnectorError, MockCalendarConnector, test_mock_calendar_connector_failure_fallback(), test_mock_calendar_connector_success()

### Community 30 - "Community 30"
Cohesion: 0.16
Nodes (10): _get_redis_client(), rate_limit_dependency(), _rate_limit(), _get_redis_client(), is_token_revoked(), revoke_token(), test_rate_limit_fails_open_when_redis_unreachable(), test_rate_limit_returns_429_with_retry_after() (+2 more)

### Community 31 - "Community 31"
Cohesion: 0.13
Nodes (14): hash_password(), _FakeAsyncSession, _FakeScalarResult, _make_user(), test_get_tenant_id_helper(), test_password_hashing_and_verification(), test_rbac_require_roles_allows_owner_and_admin_rejects_staff(), test_rbac_require_roles_allows_super_admin_everywhere() (+6 more)

### Community 32 - "Community 32"
Cohesion: 0.14
Nodes (8): CheckoutRequest, CheckoutResponse, create_checkout_session(), get_subscription(), list_plans(), stripe_webhook(), SubscriptionResponse, _verify_stripe_signature()

### Community 33 - "Community 33"
Cohesion: 0.10
Nodes (6): utcnow(), _FakeAsyncSession, test_takeover_resume_ai_and_webhook_idempotency(), override_get_current_user(), _FakeAsyncSession, test_inbox_phase5_endpoints_and_audit_events()

### Community 35 - "Community 35"
Cohesion: 0.10
Nodes (18): { apiFetch }, authStore, businessName, completeOnboarding(), currentStep, errorMessage, greetingMessage, industries (+10 more)

### Community 36 - "Community 36"
Cohesion: 0.19
Nodes (6): app_error_handler(), _error_response(), _get_request_id(), http_exception_handler(), unhandled_exception_handler(), validation_exception_handler()

### Community 37 - "Community 37"
Cohesion: 0.12
Nodes (5): EmailChannelAdapter, EmailDeliveryError, test_email_channel_adapter_outbound_and_failure(), test_email_channel_adapter_webhook_and_signature(), failing_handler()

### Community 38 - "Community 38"
Cohesion: 0.10
Nodes (16): { apiFetch }, consentBadgeMap, consentFilter, ConsentStatus, createError, creating, Customer, customers (+8 more)

### Community 39 - "Community 39"
Cohesion: 0.20
Nodes (12): _create_token(), verify_password(), _FakeDB, _make_user(), test_accept_invite_happy_path(), test_forgot_password_always_returns_ok(), _override_existing(), _override_missing() (+4 more)

### Community 40 - "Community 40"
Cohesion: 0.19
Nodes (8): Escalation, _FakeResult, _FakeSession, _override_db(), test_webhook_escalation_trigger_records_escalation_and_audit(), test_webhook_idempotent_ingestion(), test_webhook_invalid_signature_returns_401(), test_webhook_opt_out_and_opt_in_keywords()

### Community 41 - "Community 41"
Cohesion: 0.18
Nodes (7): send_smtp_email(), dispatch_booking_reminders(), _make_booking(), test_dispatch_booking_reminders_sends_and_skips_opted_out(), test_dispatch_booking_reminders_sends_whatsapp_when_connected(), test_send_booking_reminder_endpoint_not_found(), test_send_booking_reminder_endpoint_records_audit_event()

### Community 42 - "Community 42"
Cohesion: 0.23
Nodes (8): Tenant, _build_test_app(), _FakeDB, _FakeResult, test_checkout_sandbox_and_audit(), test_get_subscription(), test_list_plans(), test_webhook_happy_path_and_invalid_signature()

### Community 43 - "Community 43"
Cohesion: 0.11
Nodes (14): { apiFetch }, form, loading, saved, saveError, saveInstructions(), saving, simulating (+6 more)

### Community 44 - "Community 44"
Cohesion: 0.18
Nodes (6): inbox_websocket(), create_access_token(), create_refresh_token(), decode_token(), test_jwt_access_and_refresh_roundtrip(), test_tokens_include_unique_jti()

### Community 45 - "Community 45"
Cohesion: 0.23
Nodes (10): Customer, test_full_api_flow_postgres(), _dt(), _make_db_session(), _add(), test_create_customer_writes_audit_event(), test_get_inbox_customer_detail_includes_bookings(), test_list_customers_supports_q_and_consent_status() (+2 more)

### Community 47 - "Community 47"
Cohesion: 0.30
Nodes (13): _make_role(), _make_user(), _scalar_result(), _scalars_result(), test_create_custom_role_and_audit_event(), test_create_system_role_forbidden_for_non_super_admin_and_slug_collision(), test_delete_custom_role_conflict_and_success(), test_get_allowed_branch_ids_unrestricted_and_restricted() (+5 more)

### Community 48 - "Community 48"
Cohesion: 0.15
Nodes (17): apiFetch(), deleteKnowledgeItem(), cancelBooking(), fetchCatalogue(), removeWaitlistEntry(), sendReminder(), updateBookingStatus(), deleteException() (+9 more)

### Community 49 - "Community 49"
Cohesion: 0.12
Nodes (14): AdminTenant, { apiFetch }, authStore, FALLBACK_TENANTS, filteredTenants, health, HealthStatus, inspectingTenantId (+6 more)

### Community 50 - "Community 50"
Cohesion: 0.12
Nodes (11): { apiFetch }, creating, fallbackServices, form, formError, loading, ServiceItem, services (+3 more)

### Community 51 - "Community 51"
Cohesion: 0.19
Nodes (6): register_error_handlers(), _build_test_app(), _FakeDB, _FakeResult, test_google_calendar_callback_invalid_state(), test_google_calendar_oauth_flow()

### Community 52 - "Community 52"
Cohesion: 0.17
Nodes (5): _FakeResult, _FakeSession, test_whatsapp_availability_triggers_check_availability_and_ai_reply(), override_get_db(), test_whatsapp_confirm_booking_passes_customer_id()

### Community 53 - "Community 53"
Cohesion: 0.18
Nodes (6): _FakeResult, _FakeSession, _override_db(), test_whatsapp_webhook_routes_by_phone_number_id(), test_whatsapp_webhook_verification_invalid_token_returns_403(), test_whatsapp_webhook_verification_valid_challenge()

### Community 55 - "Community 55"
Cohesion: 0.17
Nodes (4): health_check(), get_settings(), Settings, create_app()

### Community 56 - "Community 56"
Cohesion: 0.18
Nodes (3): WhatsAppAdapter, test_whatsapp_payload_parsing(), test_whatsapp_signature_verification()

### Community 57 - "Community 57"
Cohesion: 0.17
Nodes (13): build, context, dockerfile, NODE_ENV, NUXT_PUBLIC_API_BASE, NUXT_PUBLIC_WS_BASE, build, container_name (+5 more)

### Community 58 - "Community 58"
Cohesion: 0.15
Nodes (9): authStore, { apiFetch }, email, emailError, errorMessage, handleSubmit(), isSubmitted, isSubmitting (+1 more)

### Community 59 - "Community 59"
Cohesion: 0.15
Nodes (11): AnalyticsSummaryResponse, { apiFetch }, BackendAnalyticsSummaryResponse, BookingConversionSummary, channelIcons, ChannelMetric, conversionStages, FALLBACK_ANALYTICS (+3 more)

### Community 60 - "Community 60"
Cohesion: 0.20
Nodes (4): do_run_migrations(), run_async_migrations(), run_migrations_offline(), run_migrations_online()

### Community 61 - "Community 61"
Cohesion: 0.32
Nodes (9): AuditEvent, _make_user(), test_create_tenant_user_duplicate_email_returns_409(), test_create_tenant_user_records_audit_event(), _refresh(), test_list_tenant_users_requires_owner_or_admin(), test_list_tenant_users_returns_users(), test_profile_and_branch_mutations_record_audit_events() (+1 more)

### Community 63 - "Community 63"
Cohesion: 0.18
Nodes (10): channelMeta, consentMeta, handleKeydown(), handleSend(), inboxStore, mobileView, props, replyText (+2 more)

### Community 64 - "Community 64"
Cohesion: 0.17
Nodes (9): useApi(), AnalyticsSummary, BookingItem, DashboardKpi, DEFAULT_KPIS, EscalationItem, kpis, recentEscalations (+1 more)

### Community 65 - "Community 65"
Cohesion: 0.18
Nodes (10): networks, staging_internal, services, driver, internal, volumes, caddy_staging_config, caddy_staging_data (+2 more)

### Community 66 - "Community 66"
Cohesion: 0.18
Nodes (9): authStore, businessName, email, emailError, errorMessage, fullName, isSubmitting, password (+1 more)

### Community 67 - "Community 67"
Cohesion: 0.24
Nodes (5): BookingResponse, cancel_booking(), create_booking(), get_calendar_connector(), retry_booking_sync()

### Community 68 - "Community 68"
Cohesion: 0.22
Nodes (3): get_booking_slots(), list_bookings(), TimeSlotResponse

### Community 69 - "Community 69"
Cohesion: 0.27
Nodes (3): _has_permission(), require_permission(), _permission_checker()

### Community 70 - "Community 70"
Cohesion: 0.40
Nodes (8): _make_item(), _make_user(), test_create_knowledge_item_chunks_embeds_and_audits(), test_delete_knowledge_item_records_audit_event(), test_list_knowledge_items(), test_query_knowledge_base_rag_and_guardrails(), test_update_knowledge_item_not_found(), test_update_knowledge_item_reindexes_and_audits()

### Community 71 - "Community 71"
Cohesion: 0.20
Nodes (10): container_name, depends_on, expose, networks, restart, postgres, redis, condition (+2 more)

### Community 72 - "Community 72"
Cohesion: 0.20
Nodes (10): environment, CORS_ORIGINS, DATABASE_URL, DEBUG, ENCRYPTION_KEY, ENVIRONMENT, GEMINI_API_KEY, OPENAI_API_KEY (+2 more)

### Community 73 - "Community 73"
Cohesion: 0.20
Nodes (10): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, networks, restart (+2 more)

### Community 74 - "Community 74"
Cohesion: 0.20
Nodes (8): { apiFetch }, authStore, errorMessage, fullName, isSubmitting, password, route, token

### Community 75 - "Community 75"
Cohesion: 0.20
Nodes (9): { apiFetch }, confirmPassword, errorMessage, handleSubmit(), isResetSuccess, isSubmitting, newPassword, route (+1 more)

### Community 77 - "Community 77"
Cohesion: 0.33
Nodes (4): PIIRedactionFilter, _redact_string(), _redact_value(), test_pii_redaction_filter_masks_sensitive_fields()

### Community 80 - "Community 80"
Cohesion: 0.53
Nodes (9): healthcheck, healthcheck, interval, retries, start_period, test, timeout, healthcheck (+1 more)

### Community 81 - "Community 81"
Cohesion: 0.22
Nodes (9): container_name, environment, image, networks, ports, restart, volumes, STAGING_DOMAIN (+1 more)

### Community 85 - "Community 85"
Cohesion: 0.25
Nodes (6): authStore, email, emailError, errorMessage, isSubmitting, password

### Community 86 - "Community 86"
Cohesion: 0.29
Nodes (7): command, container_name, image, networks, restart, volumes, redis

### Community 89 - "Community 89"
Cohesion: 0.33
Nodes (6): condition, depends_on, backend, frontend, condition, depends_on

### Community 90 - "Community 90"
Cohesion: 0.40
Nodes (4): BadgeVariant, dotClasses, props, variantClasses

### Community 91 - "Community 91"
Cohesion: 0.40
Nodes (5): createCustomRole(), createEmptyMatrix(), deleteCustomRole(), loadRoles(), selectRole()

### Community 95 - "Community 95"
Cohesion: 0.67
Nodes (3): closeNewModal(), closeRescheduleModal(), handleGlobalKeydown()

### Community 96 - "Community 96"
Cohesion: 0.67
Nodes (3): createBooking(), fetchBookings(), normalizeBooking()

### Community 97 - "Community 97"
Cohesion: 0.67
Nodes (3): fetchAvailableSlots(), fetchCustomers(), openNewModal()

### Community 100 - "Community 100"
Cohesion: 1.00
Nodes (3): applyUserPrefs(), loadUserPrefs(), prefsStorageKey()

## Knowledge Gaps
- **1 isolated node(s):** `ai-receptionist-api`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 1072 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **33 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_db()` connect `Community 5` to `Community 1`, `Community 3`, `Community 6`, `Community 8`, `Community 9`, `Community 13`, `Community 16`, `Community 17`, `Community 18`, `Community 19`, `Community 23`, `Community 26`, `Community 27`, `Community 28`, `Community 31`, `Community 32`, `Community 34`, `Community 39`, `Community 40`, `Community 41`, `Community 42`, `Community 45`, `Community 47`, `Community 51`, `Community 61`, `Community 67`, `Community 68`, `Community 69`, `Community 70`, `Community 76`?**
  _High betweenness centrality (0.068) - this node is a cross-community bridge._
- **Are the 53 inferred relationships involving `User` (e.g. with `enter_tenant_context()` and `exit_tenant_context()`) actually correct?**
  _`User` has 53 INFERRED edges - model-reasoned connections that need verification._
- **What connects `ai-receptionist-api` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.017391304347826087 - nodes in this community are weakly interconnected._
- **Why does `lucide-vue-next` connect `Community 58` to `Community 0`, `Community 2`, `Community 10`, `Community 11`, `Community 14`, `Community 20`, `Community 21`, `Community 25`, `Community 35`, `Community 38`, `Community 43`, `Community 49`, `Community 50`, `Community 59`, `Community 63`, `Community 64`, `Community 66`, `Community 74`, `Community 75`, `Community 85`?**
  _High betweenness centrality (0.060) - this node is a cross-community bridge._
- **Are the 27 inferred relationships involving `AuditEvent` (e.g. with `list_audit_events()` and `test_accept_invite_happy_path()`) actually correct?**
  _`AuditEvent` has 27 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.0525879917184265 - nodes in this community are weakly interconnected._