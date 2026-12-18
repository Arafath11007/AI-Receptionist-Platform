<script setup lang="ts">
import { Shield, RefreshCw, Building2, Search, Eye } from 'lucide-vue-next'

interface HealthStatus {
  status: string
  service?: string
  version?: string
}

interface AdminTenant {
  id: string
  name: string
  slug: string
  industry?: string
  plan: string
  status: 'active' | 'trial' | 'suspended' | string
  conversations_count?: number
  users_count?: number
  created_at?: string
}

const FALLBACK_TENANTS: AdminTenant[] = [
  {
    id: 'ten-1',
    name: 'Acme Dental Clinic',
    slug: 'acme-dental',
    industry: 'Healthcare',
    plan: 'Pro',
    status: 'active',
    conversations_count: 1420,
    users_count: 6,
    created_at: '2026-10-12',
  },
  {
    id: 'ten-2',
    name: 'Harbor Legal Group',
    slug: 'harbor-legal',
    industry: 'Legal',
    plan: 'Enterprise',
    status: 'active',
    conversations_count: 3890,
    users_count: 18,
    created_at: '2026-09-04',
  },
  {
    id: 'ten-3',
    name: 'Summit HVAC & Plumbing',
    slug: 'summit-hvac',
    industry: 'Home Services',
    plan: 'Starter',
    status: 'trial',
    conversations_count: 215,
    users_count: 3,
    created_at: '2026-12-01',
  },
  {
    id: 'ten-4',
    name: 'Metro Auto Care',
    slug: 'metro-auto',
    industry: 'Automotive',
    plan: 'Starter',
    status: 'suspended',
    conversations_count: 48,
    users_count: 2,
    created_at: '2026-08-19',
  },
]

const { apiFetch } = useApi()
const authStore = useAuthStore()
const tenants = ref<AdminTenant[]>(FALLBACK_TENANTS)
const health = ref<HealthStatus | null>(null)
const loading = ref(true)
const usingFallback = ref(false)
const searchQuery = ref('')
const inspectingTenantId = ref<string | null>(null)

async function inspectTenant(tenantId: string) {
  inspectingTenantId.value = tenantId
  try {
    await authStore.switchTenantContext(tenantId)
    await navigateTo('/')
  } finally {
    inspectingTenantId.value = null
  }
}

async function loadHealth() {
  try {
    health.value = await apiFetch<HealthStatus>('/health')
  } catch {
    health.value = { status: 'unreachable' }
  }
}

async function loadTenants() {
  loading.value = true
  usingFallback.value = false
  try {
    const [data] = await Promise.all([
      apiFetch<AdminTenant[] | { items?: AdminTenant[]; tenants?: AdminTenant[] }>('/admin/tenants'),
      loadHealth(),
    ])
    const items = Array.isArray(data) ? data : (data.items ?? data.tenants ?? [])
    if (items.length > 0) {
      tenants.value = items
    } else {
      tenants.value = FALLBACK_TENANTS
      usingFallback.value = true
    }
  } catch {
    tenants.value = FALLBACK_TENANTS
    usingFallback.value = true
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadTenants()
})

const filteredTenants = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return tenants.value
  return tenants.value.filter(
    (t) =>
      t.name.toLowerCase().includes(q) ||
      t.slug.toLowerCase().includes(q) ||
      t.plan.toLowerCase().includes(q) ||
      (t.industry && t.industry.toLowerCase().includes(q)),
  )
})

function statusVariant(status: string) {
  if (status === 'active') return 'confirmed' as const
  if (status === 'trial') return 'pending-sync' as const
  if (status === 'suspended') return 'sync-failed' as const
  return 'neutral' as const
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div class="flex items-center gap-2.5">
        <div class="flex h-9 w-9 items-center justify-center rounded-lg bg-accent-light text-accent">
          <Shield class="h-5 w-5" aria-hidden="true" />
        </div>
        <div>
          <h1 class="text-xl font-semibold tracking-tight text-ink">Super Admin</h1>
          <p class="mt-0.5 text-sm text-ink-muted">
            Manage platform tenants, subscription plans, and account status.
          </p>
        </div>
      </div>

      <div class="flex items-center gap-2">
        <UiStatusBadge
          v-if="health"
          :variant="health.status === 'ok' ? 'confirmed' : 'sync-failed'"
          :label="`API: ${health.status}${health.version ? ` v${health.version}` : ''}`"
          dot
        />
        <UiStatusBadge
          v-if="usingFallback"
          variant="neutral"
          label="Sample data"
        />
        <button
          type="button"
          class="btn-secondary"
          :disabled="loading"
          @click="loadTenants"
        >
          <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': loading }" aria-hidden="true" />
          Refresh
        </button>
      </div>
    </div>

    <section class="card overflow-hidden" :aria-busy="loading">
      <div class="flex flex-col gap-3 border-b border-border px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex items-center gap-2">
          <Building2 class="h-4 w-4 text-accent" aria-hidden="true" />
          <div>
            <h2 class="text-sm font-semibold text-ink">Tenant Management</h2>
            <p class="text-xs text-ink-subtle">
              {{ filteredTenants.length }} {{ filteredTenants.length === 1 ? 'tenant' : 'tenants' }}
            </p>
          </div>
        </div>

        <div class="relative w-full sm:w-64">
          <Search class="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-subtle" aria-hidden="true" />
          <input
            v-model="searchQuery"
            type="search"
            placeholder="Filter tenants..."
            aria-label="Filter tenants"
            class="input-field pl-8 text-sm"
          />
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-border text-left text-sm">
          <thead class="bg-surface-subtle text-xs font-medium uppercase tracking-wider text-ink-subtle">
            <tr>
              <th scope="col" class="px-6 py-3">Tenant</th>
              <th scope="col" class="px-6 py-3">Industry</th>
              <th scope="col" class="px-6 py-3">Plan</th>
              <th scope="col" class="px-6 py-3">Status</th>
              <th scope="col" class="px-6 py-3 text-right">Users</th>
              <th scope="col" class="px-6 py-3 text-right">Conversations</th>
              <th scope="col" class="px-6 py-3">Created</th>
              <th scope="col" class="px-6 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border bg-surface">
            <template v-if="loading">
              <tr v-for="n in 4" :key="n" class="animate-pulse">
                <td class="px-6 py-3.5">
                  <div class="h-4 w-36 rounded bg-surface-subtle" />
                  <div class="mt-1.5 h-3 w-24 rounded bg-surface-subtle" />
                </td>
                <td class="px-6 py-3.5"><div class="h-4 w-20 rounded bg-surface-subtle" /></td>
                <td class="px-6 py-3.5"><div class="h-4 w-16 rounded bg-surface-subtle" /></td>
                <td class="px-6 py-3.5"><div class="h-5 w-16 rounded-full bg-surface-subtle" /></td>
                <td class="px-6 py-3.5 text-right"><div class="ml-auto h-4 w-8 rounded bg-surface-subtle" /></td>
                <td class="px-6 py-3.5 text-right"><div class="ml-auto h-4 w-12 rounded bg-surface-subtle" /></td>
                <td class="px-6 py-3.5"><div class="h-4 w-20 rounded bg-surface-subtle" /></td>
                <td class="px-6 py-3.5 text-right"><div class="ml-auto h-7 w-20 rounded bg-surface-subtle" /></td>
              </tr>
            </template>
            <template v-else>
              <tr
                v-for="tenant in filteredTenants"
                :key="tenant.id"
                class="hover:bg-surface-subtle/60 transition-colors"
              >
                <td class="whitespace-nowrap px-6 py-3.5">
                  <div class="font-medium text-ink">{{ tenant.name }}</div>
                  <div class="font-mono text-xs text-ink-subtle">{{ tenant.slug }}</div>
                </td>
                <td class="whitespace-nowrap px-6 py-3.5 text-ink-muted">
                  {{ tenant.industry || '—' }}
                </td>
                <td class="whitespace-nowrap px-6 py-3.5 font-medium text-ink">
                  {{ tenant.plan }}
                </td>
                <td class="whitespace-nowrap px-6 py-3.5">
                  <UiStatusBadge :variant="statusVariant(tenant.status)" :label="tenant.status" dot />
                </td>
                <td class="whitespace-nowrap px-6 py-3.5 text-right tabular-nums text-ink-muted">
                  {{ tenant.users_count ?? '—' }}
                </td>
                <td class="whitespace-nowrap px-6 py-3.5 text-right tabular-nums text-ink-muted">
                  {{ tenant.conversations_count?.toLocaleString() ?? '—' }}
                </td>
                <td class="whitespace-nowrap px-6 py-3.5 text-xs text-ink-subtle">
                  {{ tenant.created_at || '—' }}
                </td>
                <td class="whitespace-nowrap px-6 py-3.5 text-right">
                  <button
                    type="button"
                    class="btn-secondary inline-flex items-center gap-1.5 px-2.5 py-1 text-xs"
                    :disabled="inspectingTenantId === tenant.id"
                    @click="inspectTenant(tenant.id)"
                  >
                    <Eye class="h-3.5 w-3.5" aria-hidden="true" />
                    {{ inspectingTenantId === tenant.id ? 'Switching...' : 'Inspect' }}
                  </button>
                </td>
              </tr>
              <tr v-if="filteredTenants.length === 0">
                <td colspan="8" class="px-6 py-10 text-center text-sm text-ink-muted">
                  <p>No tenants match "{{ searchQuery }}".</p>
                  <button
                    v-if="searchQuery"
                    type="button"
                    class="btn-secondary mt-3"
                    @click="searchQuery = ''"
                  >
                    Clear search
                  </button>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
