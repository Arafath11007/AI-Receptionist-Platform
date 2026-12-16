<script setup lang="ts">
import { Users, Search, RefreshCw, ArrowUpRight, AlertCircle } from 'lucide-vue-next'
import type { BadgeVariant } from '~/components/ui/StatusBadge.vue'

type ConsentStatus = 'granted' | 'pending' | 'revoked'

interface Customer {
  id: string
  name: string
  phone: string
  email: string
  consent_status: ConsentStatus
  created_at?: string
}

const { apiFetch } = useApi()

const customers = ref<Customer[]>([])
const searchQuery = ref('')
const loading = ref(false)
const usingFallback = ref(false)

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

const consentBadgeMap: Record<ConsentStatus, { label: string; variant: BadgeVariant }> = {
  granted: { label: 'Granted', variant: 'confirmed' },
  pending: { label: 'Pending', variant: 'escalated' },
  revoked: { label: 'Revoked', variant: 'sync-failed' },
}

const filteredCustomers = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return customers.value
  return customers.value.filter(
    (c) =>
      c.name.toLowerCase().includes(q) ||
      c.phone.toLowerCase().includes(q) ||
      c.email.toLowerCase().includes(q)
  )
})

async function fetchCustomers() {
  loading.value = true
  usingFallback.value = false
  try {
    const data = await apiFetch<Customer[] | { items: Customer[] }>('/api/v1/customers')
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

      <button
        type="button"
        class="inline-flex items-center gap-2 self-start rounded-lg border border-border bg-surface px-3.5 py-2 text-sm font-medium text-ink transition-colors hover:bg-surface-subtle focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-50"
        :disabled="loading"
        @click="fetchCustomers"
      >
        <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': loading }" aria-hidden="true" />
        Refresh
      </button>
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
      <div class="border-b border-border p-4">
        <div class="relative max-w-md">
          <Search
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            v-model="searchQuery"
            type="search"
            aria-label="Search customers"
            placeholder="Search by name, phone, or email..."
            class="w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none"
          />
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
                  Try adjusting your search query.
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
                  {{ customer.name }}
                </NuxtLink>
              </td>
              <td class="px-4 py-3 text-ink-muted">{{ customer.phone }}</td>
              <td class="px-4 py-3 text-ink-muted">{{ customer.email }}</td>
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
  </div>
</template>
