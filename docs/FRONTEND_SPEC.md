# Frontend Specification — AI Receptionist & Front Desk Management Platform

**Version:** 1.0  
**Based on:** PRD v1.1 (16 December 2026)  
**Target Stack:** Vue 3 / Nuxt 3 (TypeScript), Pinia (client state), TanStack Query / `useFetch` (server state), WebSockets / SSE (realtime updates)

---

## 1. Application Routes & Page/Screen Inventory

The application uses a multi-tenant, role-aware Nuxt 3 route structure. All tenant-scoped routes are protected by authentication middleware and server-side RBAC enforcement (UI guards are for UX only, never a security boundary).

### 1.1 Public & Onboarding Routes
| Route | Screen | Primary Roles | Purpose |
| :--- | :--- | :--- | :--- |
| `/login` | Sign In | All | Email/password or SSO authentication, password reset, MFA prompt. |
| `/register` | Tenant Registration | Business Owner | Account creation (`FR-001`) leading into onboarding wizard. |
| `/onboarding` | Setup Wizard | Business Owner / Tenant Admin | Multi-step guided setup: Business Profile, Branches/Hours, Channels (WhatsApp/SMS/Email), Services & Resources, AI Instructions & Knowledge Base, Calendar Sync. |

### 1.2 Core Operational Routes (Front Desk Workspace)
| Route | Screen | Primary Roles | Purpose |
| :--- | :--- | :--- | :--- |
| `/` | Dashboard Overview | Owner, Branch Manager, Staff | KPI cards (inbound/open conversations, response time, bookings, escalations), unassigned queue summary, provider health alerts. |
| `/inbox` | Unified Inbox | Owner, Branch Manager, Staff | Split-pane workspace: filterable conversation list (channel, status, branch, assignee, escalation), live message thread, internal notes, human takeover/resume AI controls, and right-hand customer/booking context drawer. |
| `/inbox/[id]` | Conversation Detail | Owner, Branch Manager, Staff | Deep-linkable view of a specific conversation thread (WhatsApp, SMS, Email) with full audit/tool-call trace and handover controls. |
| `/escalations` | Escalation Queue | Owner, Branch Manager, Staff | Prioritised queue of AI-escalated conversations with escalation reason, AI summary, and one-click accept/assign. |
| `/bookings` | Bookings & Calendar | Owner, Branch Manager, Staff, Practitioner | Calendar/list view of bookings, availability checker, manual booking creation, reschedule/cancel modals, and external sync status indicators (e.g., Google Calendar). |
| `/customers` | Customer Directory | Owner, Branch Manager, Staff | Searchable customer list with channel identities (WhatsApp, SMS, Email), consent status, and interaction counts. |
| `/customers/[id]` | Customer Profile | Owner, Branch Manager, Staff, Practitioner (scoped) | Contact details, verified channel identifiers, consent/opt-out preferences, unified interaction history, and booking history. |

### 1.3 AI & Receptionist Configuration Routes
| Route | Screen | Primary Roles | Purpose |
| :--- | :--- | :--- | :--- |
| `/ai/instructions` | AI Behaviour & Guardrails | Owner, Tenant Admin | Tone, supported languages, business-specific instructions, confidence/escalation thresholds, and regulated-domain guardrails. |
| `/ai/knowledge` | Knowledge Base | Owner, Tenant Admin, Branch Manager | Manage FAQs, policies, service info, and approved document uploads; view indexing status (`pgvector`/full-text) and test retrieval. |
| `/catalogue/services` | Services Catalogue | Owner, Tenant Admin, Branch Manager | Configure services, durations, buffers, optional pricing, eligibility, and booking rules. |
| `/catalogue/resources` | Resources & Staff | Owner, Tenant Admin, Branch Manager | Manage bookable staff, practitioners, rooms, equipment, and individual schedules/holidays. |

### 1.4 Analytics, Integrations & Administration Routes
| Route | Screen | Primary Roles | Purpose |
| :--- | :--- | :--- | :--- |
| `/analytics` | Analytics & Reporting | Owner, Tenant Admin, Branch Manager | Tabbed reporting: Overview, Channel Performance (WhatsApp/SMS/Email), AI Performance (resolution, handover, tool failures, knowledge gaps), Bookings, Staff Operations, Usage & Costs. |
| `/settings/business` | Business & Branches | Owner, Tenant Admin | Business profile, timezone, locale/currency, operating hours, holidays, and multi-branch management. |
| `/settings/channels` | Channels & Providers | Owner, Tenant Admin | Configure WhatsApp Business, SMS, and Email (mailbox/forwarding), templates, opt-out rules, and view provider health/webhook status. |
| `/settings/integrations` | External Connectors | Owner, Tenant Admin | Connect Google Calendar (and future connectors), configure booking source-of-truth mode (Native, External, Hybrid), and monitor sync/reconciliation health. |
| `/settings/team` | Users & Roles | Owner, Tenant Admin | Invite staff, assign roles (Owner, Branch Manager, Receptionist/Staff, Practitioner), and scope branch access. |
| `/settings/billing` | Billing & Usage | Owner, Tenant Admin | Current plan (Starter, Professional, Business, Enterprise), usage meters (messages, AI usage, branches), invoices, and payment methods. |
| `/settings/audit` | Audit & Compliance | Owner, Tenant Admin | Searchable audit log (`AuditEvent`), data export (`FR-028`), and retention/deletion controls (`FR-029`). |
| `/admin` | Platform Admin Console | Platform Administrator | Tenant management, plan overrides, global provider health, and audited support access. |

---

## 2. Component Hierarchy & Reusable UI Primitives

### 2.1 Layout Shell
- `AppShell`: Top-level authenticated layout.
  - `SidebarNav`: Collapsible navigation grouped by Operations (Overview, Inbox, Escalations, Bookings, Customers), Configuration (AI & Knowledge, Services & Resources), and Management (Analytics, Settings).
  - `TopBar`: Global search, branch switcher (for multi-branch tenants), provider health status indicator, notification bell (escalations & sync failures), and user profile menu.
  - `MobileNavDrawer`: Responsive slide-over navigation for tablet/mobile viewports.

### 2.2 Reusable UI Primitives (`components/ui/`)
- **Data Display:** `DataTable` (sortable, filterable, paginated, keyboard-navigable), `StatCard` (KPI with trend delta), `StatusBadge` (semantic variants: `ai-active`, `human-takeover`, `escalated`, `confirmed`, `pending-sync`, `sync-failed`), `ChannelIcon` (WhatsApp, SMS, Email, Voice-reserved), `EmptyState`, `SkeletonLoader`.
- **Feedback & Overlays:** `SlideOverDrawer` (used for customer context in inbox and quick-edit forms), `ConfirmDialog` (destructive actions, human takeover/resume AI), `ToastNotification`, `AlertBanner` (provider outages, external sync failures).
- **Forms & Inputs:** `FormField`, `SelectMenu` (searchable), `DateTimePicker` (timezone-aware), `TimezoneSelect`, `TagInput`, `FileDropzone` (knowledge base documents), `RichTextEditor` / `TemplateEditor` (with variable chips like `{{customer_name}}`).

### 2.3 Domain Components (`components/domain/`)
- **Inbox:** `ConversationList`, `ConversationListItem`, `MessageThread`, `MessageBubble` (inbound, outbound AI, outbound human, internal note, system/tool-call event), `ReplyComposer` (channel-aware: WhatsApp 24h window/template selector, SMS character counter, Email subject/attachments), `HandoverControls` (Take Over / Return to AI / Assign).
- **Bookings:** `BookingCalendar` (day/week/resource view), `AvailabilitySlotPicker`, `BookingFormModal`, `SyncStatusBadge` (Native vs. External vs. Hybrid reconciliation state).
- **AI & Knowledge:** `KnowledgeItemRow`, `PromptInstructionEditor`, `EscalationRuleBuilder`.

---

## 3. State Management & Data Fetching Strategy

### 3.1 Server State (TanStack Query / Nuxt `useFetch`)
- All REST API calls to the FastAPI backend are managed via typed query/mutation hooks with tenant-scoped cache keys (e.g., `['conversations', tenantId, filters]`).
- **Optimistic Updates:** Used for conversation assignment, tagging, status changes, and internal notes; rolled back automatically on server error.
- **Idempotency:** Consequential mutations (booking creation, reschedule, cancellation, outbound message send) attach a client-generated `Idempotency-Key` header.

### 3.2 Client State (Pinia Stores)
- `useAuthStore`: Current user, role, permissions, active `tenantId`, and active `branchId` filter.
- `useInboxStore`: Selected `conversationId`, active filter state, draft message persistence per conversation, and unread escalation count.
- `useUIStore`: Sidebar collapse state, active modals/drawers, and global toast queue.

### 3.3 Realtime Updates (WebSockets / SSE)
- A single persistent WebSocket (or SSE fallback) connection per authenticated session subscribes to tenant/branch-scoped events:
  - `message.received` / `message.status_updated` → appends to `MessageThread` and updates `ConversationList` order.
  - `conversation.escalated` / `conversation.assigned` → triggers `ToastNotification` and updates `Escalation` badge count.
  - `booking.created` / `booking.sync_failed` → invalidates booking queries and surfaces sync failure alerts.
  - `provider.health_changed` → updates `TopBar` provider health indicator.

---

## 4. Key User Flows

### 4.1 Tenant Onboarding (`/onboarding`)
1. **Account & Business Profile:** Owner registers, enters business name, industry, timezone, and primary operating hours.
2. **Channel Connection:** Connect WhatsApp Business, SMS sender, or Email mailbox/forwarding (with live webhook verification status).
3. **Services & Resources:** Add at least one bookable service (duration, buffer) and resource/staff member.
4. **AI & Knowledge:** Set AI tone, supported languages, and seed initial FAQs or upload a policy document.
5. **Calendar Sync (Optional):** Connect Google Calendar and choose booking source-of-truth mode (Native, External, or Hybrid).

### 4.2 Receptionist & AI Configuration (`/ai/*`, `/catalogue/*`)
1. Admin configures AI instructions, boundaries (e.g., no clinical/legal advice), and escalation triggers.
2. Admin uploads/edits `KnowledgeItem` entries; UI polls or listens via WebSocket for indexing completion.
3. Admin configures `Service` rules (eligibility, buffers) and `Resource` schedules/holidays.

### 4.3 Unified Inbox, Call/Message Logs & Human Handover (`/inbox`)
1. Staff views incoming WhatsApp, SMS, and Email threads in a single unified list, filtered by status (`Open`, `Escalated`, `Assigned to Me`, `Closed`).
2. Selecting a conversation displays the chronological `MessageThread`, including AI-generated replies, cited knowledge snippets, and executed tool calls (e.g., `check_availability`, `create_booking`).
3. **Human Takeover:** Staff clicks **Take Over** (or replies directly if auto-takeover is configured). Automated AI replies pause immediately (`AC-07`), and the thread enters `human-takeover` state.
4. Staff can add **Internal Notes** (invisible to customer), assign to another team member, create/amend a booking in the right-hand drawer, or click **Return to AI** when resolved.

### 4.4 Bookings & External Sync (`/bookings`)
1. Staff views bookings by day/week/resource in the tenant/branch timezone.
2. Creating or rescheduling a booking checks real-time availability (including external calendar if configured) and enforces transactional conflict protection.
3. If an external calendar write fails (`AC-06`), the booking is flagged with a `sync-failed` badge and retry action—never silently marked confirmed.

### 4.5 Analytics (`/analytics`)
1. Managers/Owners filter by date range, branch, and channel.
2. View KPIs across Overview, Channel Performance, AI Performance (resolution rate, handover rate, knowledge gaps), Bookings, Staff Operations, and Usage/Costs.

### 4.6 Billing & Settings (`/settings/*`)
1. Owners manage team roles/branch scoping (`/settings/team`), channel templates/opt-outs (`/settings/channels`), and data exports/retention (`/settings/audit`).
2. Owners monitor plan limits, message/AI usage meters, and invoices (`/settings/billing`).

---

## 5. Accessibility, Responsiveness & Design System Notes

### 5.1 Accessibility (WCAG 2.1 AA)
- **Keyboard Navigation:** Full keyboard support for `Inbox` (arrow keys to navigate conversations, `Cmd/Ctrl+Enter` to send, `Escape` to close drawers) and `DataTable` sorting/pagination.
- **Focus Management:** Visible focus rings on all interactive elements; focus trapping inside `ConfirmDialog` and `SlideOverDrawer`.
- **Contrast & Semantics:** Minimum 4.5:1 text contrast; semantic HTML landmarks (`<nav>`, `<main>`, `<aside>`); ARIA live regions (`aria-live="polite"`) for incoming messages and escalation alerts.

### 5.2 Responsiveness
- **Desktop (`>= 1280px`):** 3-column Inbox (Conversation List | Message Thread | Customer/Booking Context Drawer).
- **Tablet (`768px – 1279px`):** 2-column Inbox with collapsible `SlideOverDrawer` for customer context.
- **Mobile (`< 768px`):** Single-column stack (List ↔ Thread) with bottom/drawer navigation; optimized for quick staff triage and handover responses.

### 5.3 Design System & Localization
- **Typography & Tokens:** Clean sans-serif UI font (e.g., Inter) with tabular numerals (`tabular-nums`) for timestamps, usage metrics, and booking slots.
- **Timezone & Locale:** All dates/times render in the **tenant/branch timezone** with explicit timezone abbreviations (e.g., `10:30 AM IST`) and DST awareness (`AC-11`). Currency and date formats respect tenant locale settings.
- **Extensibility:** Channel badges, composers, and analytics filters are driven by a channel registry so **Voice** (transcripts, call outcomes, recordings) can be added in a subsequent phase without redesigning the core Inbox or Customer Profile.
