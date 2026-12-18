<script setup lang="ts">
import {
  ArrowLeft,
  Download,
  Mail,
  Phone,
  ShieldCheck,
  Calendar,
  AlertCircle,
  Pencil,
  MessageSquare,
  CalendarClock,
  History,
} from 'lucide-vue-next'
import type { BadgeVariant } from '~/components/ui/StatusBadge.vue'

interface CustomerConversation {
  id: string
  channel?: string
  status?: string
  last_message_at?: string
  created_at?: string
}

interface CustomerBooking {
  id: string
  service_name?: string
  status?: string
  start_at?: string
  created_at?: string
}

interface CustomerDetail {
  id: string
  full_name?: string | null
  name?: string | null
  phone: string | null
  email: string | null
  consent_status: string
  tags?: string[]
  internal_notes?: string | null
  created_at?: string
  notes?: string
  conversations?: CustomerConversation[]
  bookings?: CustomerBooking[]
}

interface AuditEvent {
  id: string
  action: string
  resource_type?: string
  resource_id?: string
  created_at: string
  metadata_json?: Record<string, unknown> | string | null
}

const route = useRoute()
const { apiFetch } = useApi()

const customerId = computed(() => String(route.params.id))
const customer = ref<CustomerDetail | null>(null)
const loading = ref(false)
const exporting = ref(false)
const usingFallback = ref(false)
const exportMessage = ref<string | null>(null)

const editing = ref(false)
const savingEdit = ref(false)
const editError = ref<string | null>(null)
const editForm = reactive({
  full_name: '',
  phone: '',
  email: '',
})

const updatingConsent = ref(false)
const consentMessage = ref<string | null>(null)
const tagsList = ref<string[]>([])
const newTagInput = ref('')
const internalNotesInput = ref('')
const savingNotes = ref(false)
const notesMessage = ref<string | null>(null)

function addTag() {
  const val = newTagInput.value.trim()
  if (!val) return
  if (!tagsList.value.some((t) => t.toLowerCase() === val.toLowerCase())) {
    tagsList.value.push(val)
  }
  newTagInput.value = ''
}

function removeTag(tag: string) {
  tagsList.value = tagsList.value.filter((t) => t !== tag)
}

async function saveNotesAndTags() {
  if (!customer.value) return
  savingNotes.value = true
  notesMessage.value = null
  try {
    const updated = await apiFetch<CustomerDetail>(`/customers/${customerId.value}`, {
      method: 'PATCH',
      body: {
        tags: tagsList.value,
        internal_notes: internalNotesInput.value.trim() || null,
      },
    })
    customer.value.tags = updated.tags ?? tagsList.value
    customer.value.internal_notes = updated.internal_notes ?? (internalNotesInput.value.trim() || null)
    notesMessage.value = 'Tags and internal notes saved.'
  } catch (err: unknown) {
    notesMessage.value = err instanceof Error ? err.message : 'Failed to save notes and tags.'
  } finally {
    savingNotes.value = false
  }
}
const selectedConsent = ref('unknown')

const auditEvents = ref<AuditEvent[]>([])
const auditLoading = ref(false)

const fallbackDirectory: Record<string, CustomerDetail> = {
  'cust-101': {
    id: 'cust-101',
    name: 'Hannah Abbott',
    phone: '+1 (555) 234-8910',
    email: 'hannah.abbott@example.com',
    consent_status: 'granted',
    created_at: '2026-11-12T09:15:00Z',
    notes: 'Prefers SMS reminders 24 hours before appointments.',
  },
  'cust-102': {
    id: 'cust-102',
    name: 'Marcus Vance',
    phone: '+1 (555) 876-5432',
    email: 'marcus.vance@example.com',
    consent_status: 'granted',
    created_at: '2026-11-28T14:40:00Z',
    notes: 'Requested morning appointment slots.',
  },
  'cust-103': {
    id: 'cust-103',
    name: 'Priya Nair',
    phone: '+1 (555) 391-0044',
    email: 'priya.nair@example.com',
    consent_status: 'pending',
    created_at: '2026-12-04T11:20:00Z',
  },
  'cust-104': {
    id: 'cust-104',
    name: 'David Kim',
    phone: '+1 (555) 642-1198',
    email: 'david.kim@example.com',
    consent_status: 'revoked',
    created_at: '2026-10-19T16:05:00Z',
  },
}

const consentBadgeMap: Record<string, { label: string; variant: BadgeVariant }> = {
  opted_in: { label: 'Opted In', variant: 'confirmed' },
  opted_out: { label: 'Opted Out', variant: 'sync-failed' },
  unknown: { label: 'Unknown', variant: 'neutral' },
  granted: { label: 'Granted', variant: 'confirmed' },
  pending: { label: 'Pending', variant: 'escalated' },
  revoked: { label: 'Revoked', variant: 'sync-failed' },
}

const displayName = computed(
  () => customer.value?.full_name || customer.value?.name || 'Unnamed Customer'
)

async function fetchCustomer() {
  loading.value = true
  usingFallback.value = false
  try {
    customer.value = await apiFetch<CustomerDetail>(`/inbox/customers/${customerId.value}`)
  } catch {
    customer.value = fallbackDirectory[customerId.value] ?? {
      id: customerId.value,
      full_name: 'Sample Customer',
      name: 'Sample Customer',
      phone: '+1 (555) 000-0000',
      email: 'customer@example.com',
      consent_status: 'unknown',
      created_at: new Date().toISOString(),
      conversations: [],
      bookings: [],
    }
    usingFallback.value = true
  } finally {
    if (customer.value) {
      selectedConsent.value = customer.value.consent_status || 'unknown'
    tagsList.value = [...(customer.value.tags ?? [])]
    internalNotesInput.value = customer.value.internal_notes ?? ''
    }
    loading.value = false
  }
}

function startEditing() {
  if (!customer.value) return
  editForm.full_name = customer.value.full_name || customer.value.name || ''
  editForm.phone = customer.value.phone || ''
  editForm.email = customer.value.email || ''
  editError.value = null
  editing.value = true
}

async function saveCustomerEdit() {
  if (!customer.value) return
  if (!editForm.full_name.trim()) {
    editError.value = 'Full name is required.'
    return
  }
  savingEdit.value = true
  editError.value = null
  try {
    const updated = await apiFetch<CustomerDetail>(`/customers/${customerId.value}`, {
      method: 'PATCH',
      body: {
        full_name: editForm.full_name.trim(),
        phone: editForm.phone.trim() || null,
        email: editForm.email.trim() || null,
      },
    })
    customer.value = {
      ...customer.value,
      ...updated,
    }
    editing.value = false
  } catch (err: unknown) {
    editError.value = err instanceof Error ? err.message : 'Failed to update customer.'
  } finally {
    savingEdit.value = false
  }
}

async function updateConsentStatus() {
  if (!customer.value) return
  updatingConsent.value = true
  consentMessage.value = null
  try {
    await apiFetch(`/inbox/customers/${customerId.value}/consent`, {
      method: 'PATCH',
      body: { consent_status: selectedConsent.value },
    })
    customer.value.consent_status = selectedConsent.value
    consentMessage.value = 'Consent status updated.'
  } catch (err: unknown) {
    consentMessage.value =
      err instanceof Error ? err.message : 'Failed to update consent status.'
  } finally {
    updatingConsent.value = false
  }
}

function downloadJson(data: unknown, filename: string) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

async function exportCustomerData() {
  if (!customer.value) return
  exporting.value = true
  exportMessage.value = null
  const filename = `customer-${customerId.value}-dpdp-gdpr-export.json`

  try {
    const payload = await apiFetch<Record<string, unknown>>(
      `/customers/${customerId.value}/export`
    )
    downloadJson(payload, filename)
    exportMessage.value = 'Customer data exported.'
  } catch {
    downloadJson(
      {
        exported_at: new Date().toISOString(),
        compliance_framework: 'DPDP / GDPR',
        source: 'local_fallback',
        customer: customer.value,
      },
      filename
    )
    exportMessage.value = 'API unreachable — exported local customer record as JSON.'
  } finally {
    exporting.value = false
  }
}

function formatDate(iso?: string) {
  if (!iso) return '—'
  const d = new Date(iso)
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

async function fetchAuditEvents() {
  auditLoading.value = true
  try {
    const data = await apiFetch<AuditEvent[] | { items: AuditEvent[] }>(
      '/audit-events?resource_type=customer'
    )
    const list = Array.isArray(data) ? data : (data?.items ?? [])
    auditEvents.value = list.filter((e) => e.resource_id === customerId.value)
  } catch {
    auditEvents.value = []
  } finally {
    auditLoading.value = false
  }
}

onMounted(() => {
  fetchCustomer()
  fetchAuditEvents()
})
</script>

<template>
  <div class="space-y-6">
    <!-- Back Navigation -->
    <div>
      <NuxtLink
        to="/customers"
        class="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
      >
        <ArrowLeft class="h-4 w-4" aria-hidden="true" />
        Back to Customers
      </NuxtLink>
    </div>

    <!-- Fallback Notice -->
    <div
      v-if="usingFallback"
      class="flex items-center gap-2.5 rounded-lg border border-border bg-surface-subtle px-4 py-2.5 text-xs text-ink-muted"
      role="status"
    >
      <AlertCircle class="h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
      <span>Showing local sample customer profile because the API is currently unreachable.</span>
    </div>

    <div v-if="loading && !customer" class="rounded-xl border border-border bg-surface p-8 text-center text-sm text-ink-muted">
      Loading customer profile...
    </div>

    <template v-else-if="customer">
      <!-- Profile Header -->
      <div class="flex flex-col gap-4 rounded-xl border border-border bg-surface p-6 sm:flex-row sm:items-center sm:justify-between">
        <div class="space-y-1">
          <div class="flex items-center gap-3">
            <h1 class="text-2xl font-semibold tracking-tight text-ink">
              {{ displayName }}
            </h1>
            <UiStatusBadge
              :variant="consentBadgeMap[customer.consent_status]?.variant ?? 'neutral'"
              :label="`Consent: ${consentBadgeMap[customer.consent_status]?.label ?? customer.consent_status}`"
            />
          </div>
          <p class="text-xs text-ink-subtle">Customer ID: {{ customer.id }}</p>
        </div>

        <div class="flex flex-wrap items-center gap-2.5 self-start">
          <NuxtLink
            :to="`/bookings?customer_id=${customer.id}`"
            class="inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-3.5 py-2 text-sm font-medium text-ink transition-colors hover:bg-surface-subtle focus-visible:outline-2 focus-visible:outline-accent"
          >
            <CalendarClock class="h-4 w-4" aria-hidden="true" />
            Book Appointment
          </NuxtLink>

          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-3.5 py-2 text-sm font-medium text-ink transition-colors hover:bg-surface-subtle focus-visible:outline-2 focus-visible:outline-accent"
            @click="startEditing"
          >
            <Pencil class="h-4 w-4" aria-hidden="true" />
            Edit Customer
          </button>

          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90 focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-50"
            :disabled="exporting"
            @click="exportCustomerData"
          >
            <Download class="h-4 w-4" aria-hidden="true" />
            {{ exporting ? 'Exporting...' : 'Export Customer Data (DPDP/GDPR)' }}
          </button>
        </div>
      </div>

      <!-- Inline Edit Customer Form -->
      <form
        v-if="editing"
        class="rounded-xl border border-border bg-surface p-6 space-y-4"
        @submit.prevent="saveCustomerEdit"
      >
        <h2 class="text-sm font-semibold text-ink">Edit Customer Profile</h2>
        <div class="grid gap-4 sm:grid-cols-3">
          <div>
            <label for="edit-full-name" class="block text-xs font-medium text-ink-muted">
              Full Name <span class="text-red-500">*</span>
            </label>
            <input
              id="edit-full-name"
              v-model="editForm.full_name"
              type="text"
              required
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>
          <div>
            <label for="edit-phone" class="block text-xs font-medium text-ink-muted">Phone</label>
            <input
              id="edit-phone"
              v-model="editForm.phone"
              type="tel"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>
          <div>
            <label for="edit-email" class="block text-xs font-medium text-ink-muted">Email</label>
            <input
              id="edit-email"
              v-model="editForm.email"
              type="email"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>
        </div>
        <p v-if="editError" class="text-xs text-red-500" role="alert">{{ editError }}</p>
        <div class="flex justify-end gap-2">
          <button
            type="button"
            class="rounded-lg border border-border bg-surface px-3.5 py-2 text-sm font-medium text-ink hover:bg-surface-subtle"
            @click="editing = false"
          >
            Cancel
          </button>
          <button
            type="submit"
            class="rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
            :disabled="savingEdit"
          >
            {{ savingEdit ? 'Saving...' : 'Save Changes' }}
          </button>
        </div>
      </form>

      <p v-if="exportMessage" class="text-xs text-ink-muted" role="status">
        {{ exportMessage }}
      </p>

      <!-- Details Grid -->
      <div class="grid gap-6 md:grid-cols-2">
        <section class="rounded-xl border border-border bg-surface p-6 space-y-4">
          <h2 class="text-sm font-semibold text-ink">Contact Information</h2>
          <dl class="space-y-3 text-sm">
            <div class="flex items-center gap-3">
              <Phone class="h-4 w-4 text-ink-subtle" aria-hidden="true" />
              <dt class="sr-only">Phone</dt>
              <dd class="text-ink">{{ customer.phone || '—' }}</dd>
            </div>
            <div class="flex items-center gap-3">
              <Mail class="h-4 w-4 text-ink-subtle" aria-hidden="true" />
              <dt class="sr-only">Email</dt>
              <dd class="text-ink">{{ customer.email || '—' }}</dd>
            </div>
            <div class="flex items-center gap-3">
              <Calendar class="h-4 w-4 text-ink-subtle" aria-hidden="true" />
              <dt class="text-ink-muted">Created:</dt>
              <dd class="text-ink">{{ formatDate(customer.created_at) }}</dd>
            </div>
          </dl>
        </section>

        <section class="rounded-xl border border-border bg-surface p-6 space-y-4">
          <div class="flex items-center gap-2">
            <ShieldCheck class="h-4 w-4 text-accent" aria-hidden="true" />
            <h2 class="text-sm font-semibold text-ink">Privacy &amp; Compliance</h2>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <label for="consent-select" class="text-xs font-medium text-ink-muted">
              Consent Status:
            </label>
            <select
              id="consent-select"
              v-model="selectedConsent"
              class="rounded-lg border border-border bg-surface px-3 py-1.5 text-sm text-ink focus:border-accent focus:outline-none"
            >
              <option value="opted_in">Opted In</option>
              <option value="opted_out">Opted Out</option>
              <option value="unknown">Unknown</option>
            </select>
            <button
              type="button"
              class="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
              :disabled="updatingConsent"
              @click="updateConsentStatus"
            >
              {{ updatingConsent ? 'Updating...' : 'Update' }}
            </button>
          </div>
          <p v-if="consentMessage" class="text-xs text-ink-muted" role="status">
            {{ consentMessage }}
          </p>

          <!-- Internal Notes & Tags -->
          <div class="mt-4 border-t border-border pt-4 space-y-3">
            <h3 class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Internal Notes &amp; Tags</h3>
            <div class="flex flex-wrap gap-1.5">
              <span
                v-for="tag in tagsList"
                :key="tag"
                class="inline-flex items-center gap-1 rounded-full bg-surface-subtle px-2.5 py-1 text-xs font-medium text-ink"
              >
                {{ tag }}
                <button
                  type="button"
                  class="text-ink-subtle hover:text-ink"
                  :aria-label="`Remove tag ${tag}`"
                  @click="removeTag(tag)"
                >
                  ×
                </button>
              </span>
            </div>
            <div class="flex gap-2">
              <input
                v-model="newTagInput"
                type="text"
                placeholder="Add tag (e.g. VIP, Allergy)..."
                aria-label="New customer tag"
                class="flex-1 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-ink focus:border-accent focus:outline-none"
                @keydown.enter.prevent="addTag"
              />
              <button
                type="button"
                class="rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-muted"
                @click="addTag"
              >
                Add
              </button>
            </div>
            <textarea
              v-model="internalNotesInput"
              rows="3"
              placeholder="Internal staff notes..."
              aria-label="Internal staff notes"
              class="w-full rounded-lg border border-border bg-surface px-3 py-2 text-xs text-ink focus:border-accent focus:outline-none"
            />
            <div class="flex items-center justify-between gap-2">
              <p v-if="notesMessage" class="text-xs text-ink-muted" role="status">{{ notesMessage }}</p>
              <button
                type="button"
                :disabled="savingNotes"
                class="btn-primary ml-auto text-xs"
                @click="saveNotesAndTags"
              >
                {{ savingNotes ? 'Saving…' : 'Save Notes & Tags' }}
              </button>
            </div>
          </div>

          <p class="text-sm text-ink-muted">
            Use the DPDP/GDPR export action to download a machine-readable JSON archive of this
            customer's profile, consent history, and associated records.
          </p>
          <p v-if="customer.notes" class="rounded-lg bg-surface-subtle p-3 text-xs text-ink-muted">
            {{ customer.notes }}
          </p>
        </section>
      </div>

      <!-- Conversations & Bookings -->
      <div class="grid gap-6 md:grid-cols-2">
        <section class="rounded-xl border border-border bg-surface p-6 space-y-4">
          <div class="flex items-center gap-2">
            <MessageSquare class="h-4 w-4 text-accent" aria-hidden="true" />
            <h2 class="text-sm font-semibold text-ink">Conversations</h2>
          </div>
          <div
            v-if="!customer.conversations || customer.conversations.length === 0"
            class="text-xs text-ink-muted"
          >
            No conversations recorded for this customer.
          </div>
          <ul v-else class="divide-y divide-border text-sm">
            <li
              v-for="conv in customer.conversations"
              :key="conv.id"
              class="flex items-center justify-between py-2.5"
            >
              <div>
                <p class="font-medium text-ink capitalize">{{ conv.channel || 'Conversation' }}</p>
                <p class="text-xs text-ink-subtle">
                  {{ formatDate(conv.last_message_at || conv.created_at) }}
                </p>
              </div>
              <UiStatusBadge variant="neutral" :label="conv.status || 'open'" />
            </li>
          </ul>
        </section>

        <section class="rounded-xl border border-border bg-surface p-6 space-y-4">
          <div class="flex items-center gap-2">
            <CalendarClock class="h-4 w-4 text-accent" aria-hidden="true" />
            <h2 class="text-sm font-semibold text-ink">Bookings</h2>
          </div>
          <div
            v-if="!customer.bookings || customer.bookings.length === 0"
            class="text-xs text-ink-muted"
          >
            No bookings recorded for this customer.
          </div>
          <ul v-else class="divide-y divide-border text-sm">
            <li
              v-for="booking in customer.bookings"
              :key="booking.id"
              class="flex items-center justify-between py-2.5"
            >
              <div>
                <p class="font-medium text-ink">{{ booking.service_name || 'Appointment' }}</p>
                <p class="text-xs text-ink-subtle">
                  {{ booking.start_at ? new Date(booking.start_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : formatDate(booking.created_at) }}
                </p>
              </div>
              <UiStatusBadge variant="neutral" :label="booking.status || 'scheduled'" />
            </li>
          </ul>
        </section>
      </div>

      <!-- Consent & Activity History -->
      <section class="rounded-xl border border-border bg-surface p-6 space-y-4">
        <div class="flex items-center gap-2">
          <History class="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 class="text-sm font-semibold text-ink">Consent &amp; Activity History</h2>
        </div>
        <div v-if="auditLoading" class="text-xs text-ink-muted">
          Loading activity history...
        </div>
        <div v-else-if="auditEvents.length === 0" class="text-xs text-ink-muted">
          No audit events recorded for this customer.
        </div>
        <ul v-else class="divide-y divide-border text-sm">
          <li
            v-for="event in auditEvents"
            :key="event.id"
            class="flex flex-col gap-1.5 py-3 sm:flex-row sm:items-start sm:justify-between"
          >
            <div class="space-y-1">
              <p class="font-medium text-ink">{{ event.action }}</p>
              <pre
                v-if="event.metadata_json"
                class="overflow-x-auto rounded bg-surface-subtle px-2.5 py-1.5 text-xs text-ink-muted"
              >{{ typeof event.metadata_json === 'string' ? event.metadata_json : JSON.stringify(event.metadata_json, null, 2) }}</pre>
            </div>
            <span class="shrink-0 text-xs text-ink-subtle">
              {{ new Date(event.created_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) }}
            </span>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
