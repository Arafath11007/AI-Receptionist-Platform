<script setup lang="ts">
import {
  ArrowLeft,
  Download,
  Mail,
  Phone,
  ShieldCheck,
  Calendar,
  AlertCircle,
} from 'lucide-vue-next'
import type { BadgeVariant } from '~/components/ui/StatusBadge.vue'

type ConsentStatus = 'granted' | 'pending' | 'revoked'

interface CustomerDetail {
  id: string
  name: string
  phone: string
  email: string
  consent_status: ConsentStatus
  created_at: string
  notes?: string
}

const route = useRoute()
const { apiFetch } = useApi()

const customerId = computed(() => String(route.params.id))
const customer = ref<CustomerDetail | null>(null)
const loading = ref(false)
const exporting = ref(false)
const usingFallback = ref(false)
const exportMessage = ref<string | null>(null)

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

const consentBadgeMap: Record<ConsentStatus, { label: string; variant: BadgeVariant }> = {
  granted: { label: 'Granted', variant: 'confirmed' },
  pending: { label: 'Pending', variant: 'escalated' },
  revoked: { label: 'Revoked', variant: 'sync-failed' },
}

async function fetchCustomer() {
  loading.value = true
  usingFallback.value = false
  try {
    customer.value = await apiFetch<CustomerDetail>(`/api/v1/customers/${customerId.value}`)
  } catch {
    customer.value = fallbackDirectory[customerId.value] ?? {
      id: customerId.value,
      name: 'Sample Customer',
      phone: '+1 (555) 000-0000',
      email: 'customer@example.com',
      consent_status: 'granted',
      created_at: new Date().toISOString(),
    }
    usingFallback.value = true
  } finally {
    loading.value = false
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
      `/api/v1/customers/${customerId.value}/export`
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

onMounted(() => {
  fetchCustomer()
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
              {{ customer.name }}
            </h1>
            <UiStatusBadge
              :variant="consentBadgeMap[customer.consent_status]?.variant ?? 'neutral'"
              :label="`Consent: ${consentBadgeMap[customer.consent_status]?.label ?? customer.consent_status}`"
            />
          </div>
          <p class="text-xs text-ink-subtle">Customer ID: {{ customer.id }}</p>
        </div>

        <button
          type="button"
          class="inline-flex items-center gap-2 self-start rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90 focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-50"
          :disabled="exporting"
          @click="exportCustomerData"
        >
          <Download class="h-4 w-4" aria-hidden="true" />
          {{ exporting ? 'Exporting...' : 'Export Customer Data (DPDP/GDPR)' }}
        </button>
      </div>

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
              <dd class="text-ink">{{ customer.phone }}</dd>
            </div>
            <div class="flex items-center gap-3">
              <Mail class="h-4 w-4 text-ink-subtle" aria-hidden="true" />
              <dt class="sr-only">Email</dt>
              <dd class="text-ink">{{ customer.email }}</dd>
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
          <p class="text-sm text-ink-muted">
            Use the DPDP/GDPR export action to download a machine-readable JSON archive of this
            customer's profile, consent history, and associated records.
          </p>
          <p v-if="customer.notes" class="rounded-lg bg-surface-subtle p-3 text-xs text-ink-muted">
            {{ customer.notes }}
          </p>
        </section>
      </div>
    </template>
  </div>
</template>
