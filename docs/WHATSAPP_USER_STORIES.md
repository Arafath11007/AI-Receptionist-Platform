# WhatsApp Integration — Complete User Stories & Architecture Plan

> **Document Owner:** Project Manager, Software Architect, Strategist & QA Tester  
> **Created:** 2026-12-18  
> **Goal:** End-to-end WhatsApp Business (Cloud API) integration for conversational AI booking, automated reminders, unified inbox, and compliance.

---

## 1. Possible Features & Capabilities

1. **Multi-Tenant Webhook & Routing**: Receive inbound WhatsApp Cloud API webhooks (`/api/v1/webhooks/whatsapp`), verify `X-Hub-Signature-256`, deduplicate by `provider_message_id`, and route by `phone_number_id` to the matching tenant's `ChannelConnection`.
2. **AI Conversational Booking via WhatsApp**: Customers can ask *"What slots are available tomorrow?"*, pick a service/resource/time, and confirm a booking directly in WhatsApp (using `check_availability_tool` + `create_booking_tool`).
3. **Interactive Quick Replies & List Messages**: Send WhatsApp interactive buttons (e.g., `[10:00 AM] [10:30 AM] [11:00 AM]`) and service/resource list pickers instead of plain text walls.
4. **Automated Booking Reminders (24h / 2h)**: Send WhatsApp template reminders before `start_at` via `dispatch_booking_reminders`, respecting `consent_status != "opted_out"`.
5. **Reschedule & Cancel via WhatsApp**: Customers can reply *"Reschedule"* or *"Cancel"* to a reminder/confirmation to move or cancel their appointment.
6. **24-Hour Customer Service Window & Approved Templates**: Enforce Meta's 24-hour session window—free-form replies within 24h of the last inbound customer message, and approved WhatsApp Message Templates outside 24h.
7. **Opt-In / Opt-Out Compliance (`STOP` / `START`)**: Automatically update `customer.consent_status` (`opted_out` / `opted_in`) and pause AI on `STOP`.
8. **Unified Inbox & Human Takeover**: Staff see all WhatsApp conversations in `/inbox`, can take over from AI, reply in real time, and resume AI.
9. **Delivery & Read Receipts**: Process WhatsApp status webhooks (`sent`, `delivered`, `read`, `failed`) to update message delivery badges in `/inbox`.
10. **Media & Voice Note Support**: Handle inbound images/documents/voice notes (e.g., transcription or attachment preview in `/inbox`).

---

## 2. User Stories

### Epic W1: Channel Setup & Multi-Tenant Routing
- **US-W1.1 — Configure WhatsApp Credentials** *(Done via US-5.4)*: As a Tenant Owner/Admin, I can enter my `phone_number_id` and `access_token` in **Settings → Messaging Channels → WhatsApp** and enable the channel.
- **US-W1.2 — Webhook Verification & Tenant Routing** *(Done)*: `GET /webhooks/whatsapp` Meta challenge verification (`WHATSAPP_VERIFY_TOKEN`) and `POST /webhooks/whatsapp` tenant resolution by `phone_number_id` via `ChannelConnection`.

### Epic W2: Conversational Booking, Reschedule & Cancel
- **US-W2.1 — Book Appointment via WhatsApp** *(Done)*: Inbound WhatsApp messages trigger `_handle_whatsapp_ai_reply` (`check_availability_tool` / `create_booking_tool` with `customer_id` + `AIOrchestrator`) and persist the AI reply.
- **US-W2.2 — Interactive Slot & Service Pickers** *(Pending)*: As an End Customer, I can tap WhatsApp interactive list/button options for services, doctors/stylists, and time slots.
- **US-W2.3 — Reschedule or Cancel via WhatsApp** *(Pending)*: As an End Customer, I can reply to my booking confirmation or reminder to reschedule to another open slot or cancel with a reason.

### Epic W3: Automated Reminders & 24h Template Compliance
- **US-W3.1 — Send 24h & 2h WhatsApp Reminders** *(Done)*: `dispatch_booking_reminders` delivers 24h/2h reminders via `WhatsAppAdapter.send_message` using the tenant's enabled `ChannelConnection`, skipping `opted_out` customers.
- **US-W3.2 — Approved Template Management** *(Pending)*: As a Tenant Admin, I can view/sync my approved WhatsApp templates (e.g., `booking_reminder_24h`, `booking_confirmation`) and map variables (`{{1}}` customer name, `{{2}}` date/time).
- **US-W3.3 — 24-Hour Window Enforcement** *(Pending)*: As the Platform, outbound free-form messages are blocked outside the 24h window unless an approved template is used.

### Epic W4: Unified Inbox, Receipts & Media
- **US-W4.1 — Real-Time Inbox Sync & Human Takeover** *(Done via Epic 5)*: Staff can view WhatsApp threads in `/inbox`, take over from AI, and send replies.
- **US-W4.2 — Delivery & Read Receipts** *(Pending)*: As a Staff member, I can see `sent`, `delivered`, `read`, or `failed` status on outbound WhatsApp messages in `/inbox`.
- **US-W4.3 — Inbound Media & Voice Notes** *(Pending)*: As a Staff member, I can view inbound customer images/documents or transcribed voice notes in `/inbox`.

---

## 3. QA & Acceptance Criteria
- **Tenant Isolation**: Webhook events for `phone_number_id` A never leak into Tenant B.
- **Idempotency**: Duplicate `provider_message_id` webhooks return `200` without creating duplicate messages or bookings.
- **Opt-Out**: Customers with `consent_status == "opted_out"` never receive automated WhatsApp reminders.
- **Signature Security**: Invalid `X-Hub-Signature-256` returns `401 INVALID_WEBHOOK_SIGNATURE`.
