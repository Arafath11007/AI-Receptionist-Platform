<script setup lang="ts">
import { Users, Search, RefreshCw, ArrowUpRight, AlertCircle, Plus, X } from 'lucide-vue-next'
import type { BadgeVariant } from '~/components/ui/StatusBadge.vue'

type ConsentStatus = 'opted_in' | 'opted_out' | 'unknown' | 'granted' | 'pending' | 'revoked'

interface Customer {
  id: string
  name?: string
  full_name?: string | null
  phone: string | null
  email: string | null
  consent_status: string
  tags?: string[]
  internal_notes?: string | null
  created_at?: string
}

const { apiFetch } = useApi()

const customers = ref<Customer[]>([])
const searchQuery = ref('')
const consentFilter = ref<'all' | 'opted_in' | 'opted_out' | 'unknown'>('all')
const tagFilter = ref('')
const loading = ref(false)
const usingFallback = ref(false)

const showCreateModal = ref(false)
const creating = ref(false)
const createError = ref<string | null>(null)
const newCustomerForm = reactive({
  full_name: '',
  phone: '',
  email: '',
  consent_status: 'unknown' as 'opted_in' | 'opted_out' | 'unknown',
})

const fallbackCustomers: Customer[] = [
  {
    id: 'cust-101',
    name: 'Hannah Abbott',
    phone: '+1 (555) 234-8910',
    email: 'hannah.abbott@example.com',
    consent_status: 'granted',
    created_at: '2026-11-12T09:15:00Z',
  },
  {
    id: 'cust-102',
    name: 'Marcus Vance',
    phone: '+1 (555) 876-5432',
    email: 'marcus.vance@example.com',
    consent_status: 'granted',
    created_at: '2026-11-28T14:40:00Z',
  },
  {
    id: 'cust-103',
    name: 'Priya Nair',
    phone: '+1 (555) 391-0044',
    email: 'priya.nair@example.com',
    consent_status: 'pending',
    created_at: '2026-12-04T11:20:00Z',
  },
  {
    id: 'cust-104',
    name: 'David Kim',
    phone: '+1 (555) 642-1198',
    email: 'david.kim@example.com',
    consent_status: 'revoked',
    created_at: '2026-10-19T16:05:00Z',
  },
]

const consentBadgeMap: Record<string, { label: string; variant: BadgeVariant }> = {
  opted_in: { label: 'Opted In', variant: 'confirmed' },
  opted_out: { label: 'Opted Out', variant: 'sync-failed' },
  unknown: { label: 'Unknown', variant: 'neutral' },
  granted: { label: 'Granted', variant: 'confirmed' },
  pending: { label: 'Pending', variant: 'escalated' },
  revoked: { label: 'Revoked', variant: 'sync-failed' },
}

const filteredCustomers = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  const tq = tagFilter.value.trim().toLowerCase()
  return customers.value.filter((c) => {
    if (consentFilter.value !== 'all' && c.consent_status !== consentFilter.value) {
      return false
    }
    if (tq && !(c.tags ?? []).some((t) => t.toLowerCase().includes(tq))) {
      return false
    }
    if (!q) return true
    const displayName = (c.full_name || c.name || '').toLowerCase()
    const phone = (c.phone || '').toLowerCase()
    const email = (c.email || '').toLowerCase()
    return displayName.includes(q) || phone.includes(q) || email.includes(q)
  })
})

async function fetchCustomers() {
  loading.value = true
  usingFallback.value = false
  try {
    const data = await apiFetch<Customer[] | { items: Customer[] }>('/customers')
    customers.value = Array.isArray(data) ? data : data.items ?? []
  } catch {
    customers.value = fallbackCustomers
    usingFallback.value = true
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  fetchCustomers()
})

function openCreateModal() {
  newCustomerForm.full_name = ''
  newCustomerForm.phone = ''
  newCustomerForm.email = ''
  newCustomerForm.consent_status = 'unknown'
  createError.value = null
  showCreateModal.value = true
}

async function createCustomer() {
  if (!newCustomerForm.full_name.trim()) {
    createError.value = 'Full name is required.'
    return
  }
  creating.value = true
  createError.value = null
  try {
    const created = await apiFetch<Customer>('/customers', {
      method: 'POST',
      body: {
        full_name: newCustomerForm.full_name.trim(),
        phone: newCustomerForm.phone.trim() || null,
        email: newCustomerForm.email.trim() || null,
        consent_status: newCustomerForm.consent_status,
      },
    })
    customers.value = [created, ...customers.value]
    showCreateModal.value = false
  } catch (err: unknown) {
    createError.value = err instanceof Error ? err.message : 'Failed to create customer.'
  } finally {
    creating.value = false
  }
}
</script>

<template>
  <div class="space-y-6">
    <!-- Page Header -->
    <div class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight text-ink">Customers</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Manage customer profiles, communication preferences, and DPDP/GDPR data exports.
        </p>
      </div>

      <div class="flex items-center gap-2.5 self-start">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-3.5 py-2 text-sm font-medium text-ink transition-colors hover:bg-surface-subtle focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-50"
          :disabled="loading"
          @click="fetchCustomers"
        >
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': loading }" aria-hidden="true" />
          Refresh
        </button>

        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90 focus-visible:outline-2 focus-visible:outline-accent"
          @click="openCreateModal"
        >
          <Plus class="h-4 w-4" aria-hidden="true" />
          New Customer
        </button>
      </div>
    </div>

    <!-- Fallback Notice -->
    <div
      v-if="usingFallback"
      class="flex items-center gap-2.5 rounded-lg border border-border bg-surface-subtle px-4 py-2.5 text-xs text-ink-muted"
      role="status"
    >
      <AlertCircle class="h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
      <span>Showing local sample customer data because the API is currently unreachable.</span>
    </div>

    <!-- Search & Table Card -->
    <div class="rounded-xl border border-border bg-surface">
      <div class="flex flex-col gap-3 border-b border-border p-4 sm:flex-row sm:items-center sm:justify-between">
        <div class="relative max-w-md flex-1">
          <Search
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            v-model="searchQuery"
            type="search"
            aria-label="Search customers"
            placeholder="Search by name, phone, or email..."
            class="w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/20"
          />
        </div>

        <div class="flex items-center gap-2">
          <label for="consent-filter" class="text-xs font-medium text-ink-muted">Consent:</label>
          <select
            id="consent-filter"
            v-model="consentFilter"
            class="rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/20"
          >
            <option value="all">All</option>
            <option value="opted_in">Opted In</option>
            <option value="opted_out">Opted Out</option>
            <option value="unknown">Unknown</option>
          </select>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-sm">
          <thead>
            <tr class="border-b border-border bg-surface-subtle text-xs font-medium text-ink-subtle">
              <th scope="col" class="px-4 py-3">Name</th>
              <th scope="col" class="px-4 py-3">Phone</th>
              <th scope="col" class="px-4 py-3">Email</th>
              <th scope="col" class="px-4 py-3">Consent Status</th>
              <th scope="col" class="px-4 py-3 text-right">Profile</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr v-if="loading && customers.length === 0">
              <td colspan="5" class="px-4 py-8 text-center text-sm text-ink-muted">
                Loading customers...
              </td>
            </tr>
            <tr v-else-if="filteredCustomers.length === 0">
              <td colspan="5" class="px-4 py-10 text-center">
                <Users class="mx-auto h-8 w-8 text-ink-subtle" aria-hidden="true" />
                <p class="mt-2 text-sm font-medium text-ink">No customers found</p>
                <p class="mt-1 text-xs text-ink-muted">
                  {{ searchQuery.trim() ? 'Try adjusting your search query.' : 'No customers have been added yet.' }}
                </p>
              </td>
            </tr>
            <tr
              v-for="customer in filteredCustomers"
              :key="customer.id"
              class="transition-colors hover:bg-surface-subtle/60"
            >
              <td class="px-4 py-3 font-medium text-ink">
                <NuxtLink
                  :to="`/customers/${customer.id}`"
                  class="hover:text-accent hover:underline focus-visible:outline-2 focus-visible:outline-accent"
                >
                  {{ customer.full_name || customer.name || 'Unnamed Customer' }}
                </NuxtLink>
                <div v-if="customer.tags?.length" class="mt-1 flex flex-wrap gap-1">
                  <span
                    v-for="tag in customer.tags"
                    :key="tag"
                    class="rounded-full bg-surface-subtle px-2 py-0.5 text-[11px] font-medium text-ink-muted"
                  >
                    {{ tag }}
                  </span>
                </div>
              </td>
              <td class="px-4 py-3 text-ink-muted">{{ customer.phone || '—' }}</td>
              <td class="px-4 py-3 text-ink-muted">{{ customer.email || '—' }}</td>
              <td class="px-4 py-3">
                <UiStatusBadge
                  :variant="consentBadgeMap[customer.consent_status]?.variant ?? 'neutral'"
                  :label="consentBadgeMap[customer.consent_status]?.label ?? customer.consent_status"
                />
              </td>
              <td class="px-4 py-3 text-right">
                <NuxtLink
                  :to="`/customers/${customer.id}`"
                  class="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline focus-visible:outline-2 focus-visible:outline-accent"
                >
                  View
                  <ArrowUpRight class="h-3.5 w-3.5" aria-hidden="true" />
                </NuxtLink>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- New Customer Modal -->
    <div
      v-if="showCreateModal"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-customer-title"
    >
      <div class="w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-xl">
        <div class="flex items-center justify-between">
          <h2 id="new-customer-title" class="text-lg font-semibold text-ink">New Customer</h2>
          <button
            type="button"
            class="rounded-lg p-1 text-ink-muted hover:bg-surface-subtle hover:text-ink"
            aria-label="Close modal"
            @click="showCreateModal = false"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form class="mt-4 space-y-4" @submit.prevent="createCustomer">
          <div>
            <label for="new-full-name" class="block text-xs font-medium text-ink-muted">
              Full Name <span class="text-red-500">*</span>
            </label>
            <input
              id="new-full-name"
              v-model="newCustomerForm.full_name"
              type="text"
              required
              placeholder="e.g. Jane Doe"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div>
            <label for="new-phone" class="block text-xs font-medium text-ink-muted">Phone</label>
            <input
              id="new-phone"
              v-model="newCustomerForm.phone"
              type="tel"
              placeholder="+1 (555) 123-4567"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div>
            <label for="new-email" class="block text-xs font-medium text-ink-muted">Email</label>
            <input
              id="new-email"
              v-model="newCustomerForm.email"
              type="email"
              placeholder="jane@example.com"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div>
            <label for="new-consent" class="block text-xs font-medium text-ink-muted">
              Consent Status
            </label>
            <select
              id="new-consent"
              v-model="newCustomerForm.consent_status"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            >
              <option value="unknown">Unknown</option>
              <option value="opted_in">Opted In</option>
              <option value="opted_out">Opted Out</option>
            </select>
          </div>

          <p v-if="createError" class="text-xs text-red-500" role="alert">
            {{ createError }}
          </p>

          <div class="flex justify-end gap-2 pt-2">
            <button
              type="button"
              class="rounded-lg border border-border bg-surface px-4 py-2 text-sm font-medium text-ink hover:bg-surface-subtle"
              @click="showCreateModal = false"
            >
              Cancel
            </button>
            <button
              type="submit"
              class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
              :disabled="creating"
            >
              {{ creating ? 'Creating...' : 'Create Customer' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
