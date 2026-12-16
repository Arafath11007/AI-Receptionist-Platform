<script setup lang="ts">
import { Building2, MessageCircle, Phone, Mail, Save, ShieldCheck, RefreshCw, CreditCard } from 'lucide-vue-next'

interface AuditEvent {
  id: string
  timestamp: string
  actor: string
  action: string
  resource: string
  status: 'success' | 'warning' | 'error'
}

const FALLBACK_AUDIT_EVENTS: AuditEvent[] = [
  {
    id: 'evt-1',
    timestamp: '2026-12-16 11:42 UTC',
    actor: 'owner@acmedental.example.com',
    action: 'Updated AI Receptionist Prompt',
    resource: 'ai-config/default',
    status: 'success',
  },
  {
    id: 'evt-2',
    timestamp: '2026-12-16 10:15 UTC',
    actor: 'system:webhook',
    action: 'Verified WhatsApp Business Webhook',
    resource: 'channel/whatsapp',
    status: 'success',
  },
  {
    id: 'evt-3',
    timestamp: '2026-12-15 17:30 UTC',
    actor: 'admin@acmedental.example.com',
    action: 'Escalation Rule Threshold Modified',
    resource: 'policies/escalation',
    status: 'warning',
  },
  {
    id: 'evt-4',
    timestamp: '2026-12-15 09:05 UTC',
    actor: 'system:dns-check',
    action: 'Email Forwarding DNS Pending',
    resource: 'channel/email',
    status: 'warning',
  },
]

interface TenantUsage {
  plan: string
  status?: string
  billing_period?: string
  conversations_used: number
  conversations_limit: number
  ai_messages_used?: number
  ai_messages_limit?: number
  seats_used?: number
  seats_limit?: number
}

const FALLBACK_USAGE: TenantUsage = {
  plan: 'Pro',
  status: 'Active',
  billing_period: 'Dec 1 – Dec 31, 2026',
  conversations_used: 1420,
  conversations_limit: 5000,
  ai_messages_used: 4890,
  ai_messages_limit: 20000,
  seats_used: 6,
  seats_limit: 15,
}

const { apiFetch } = useApi()
const auditEvents = ref<AuditEvent[]>(FALLBACK_AUDIT_EVENTS)
const auditLoading = ref(true)
const auditUsingFallback = ref(false)

const usage = ref<TenantUsage>(FALLBACK_USAGE)
const usageLoading = ref(true)
const usageUsingFallback = ref(false)

async function loadUsage() {
  usageLoading.value = true
  usageUsingFallback.value = false
  try {
    const data = await apiFetch<TenantUsage>('/tenants/me/usage')
    if (data && typeof data.conversations_used === 'number') {
      usage.value = data
    } else {
      usage.value = FALLBACK_USAGE
      usageUsingFallback.value = true
    }
  } catch {
    usage.value = FALLBACK_USAGE
    usageUsingFallback.value = true
  } finally {
    usageLoading.value = false
  }
}

function usagePercent(used: number, limit: number) {
  if (!limit || limit <= 0) return 0
  return Math.min(100, Math.round((used / limit) * 100))
}

async function loadAuditEvents() {
  auditLoading.value = true
  auditUsingFallback.value = false
  try {
    const data = await apiFetch<AuditEvent[] | { items?: AuditEvent[] }>('/audit-events')
    const items = Array.isArray(data) ? data : (data.items ?? [])
    auditEvents.value = items.length ? items : FALLBACK_AUDIT_EVENTS
  } catch {
    auditEvents.value = FALLBACK_AUDIT_EVENTS
    auditUsingFallback.value = true
  } finally {
    auditLoading.value = false
  }
}

onMounted(() => {
  loadAuditEvents()
  loadUsage()
})

function auditBadgeVariant(status: AuditEvent['status']) {
  if (status === 'success') return 'confirmed' as const
  if (status === 'warning') return 'escalated' as const
  return 'sync-failed' as const
}

const profile = reactive({
  businessName: 'Acme Dental Clinic',
  timezone: 'America/Los_Angeles',
  supportEmail: 'frontdesk@acmedental.example.com',
  hours: 'Mon–Fri, 8:00 AM – 6:00 PM',
})

const channels = [
  {
    name: 'WhatsApp Business',
    identifier: '+1 (415) 555-0100',
    status: 'ai-active' as const,
    statusLabel: 'Connected',
    icon: MessageCircle,
  },
  {
    name: 'SMS (Twilio)',
    identifier: '+1 (415) 555-0101',
    status: 'ai-active' as const,
    statusLabel: 'Connected',
    icon: Phone,
  },
  {
    name: 'Email Forwarding',
    identifier: 'frontdesk@acmedental.example.com',
    status: 'pending-sync' as const,
    statusLabel: 'DNS Verification Pending',
    icon: Mail,
  },
]
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">Settings</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Manage business profile, operating hours, and connected messaging channels.
        </p>
      </div>
      <button type="button" class="btn-primary">
        <Save class="h-4 w-4" aria-hidden="true" />
        Save Profile
      </button>
    </div>

    <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <!-- Business Profile -->
      <section class="card p-6 space-y-4">
        <div class="flex items-center gap-2 border-b border-border pb-3">
          <Building2 class="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 class="text-sm font-semibold text-ink">Business Profile</h2>
        </div>

        <div class="space-y-4">
          <div>
            <label for="biz-name" class="block text-sm font-medium text-ink">Business Name</label>
            <input id="biz-name" v-model="profile.businessName" type="text" class="input-field mt-1.5" />
          </div>
          <div>
            <label for="biz-tz" class="block text-sm font-medium text-ink">Timezone</label>
            <input id="biz-tz" v-model="profile.timezone" type="text" class="input-field mt-1.5" />
          </div>
          <div>
            <label for="biz-email" class="block text-sm font-medium text-ink">Support Email</label>
            <input id="biz-email" v-model="profile.supportEmail" type="email" class="input-field mt-1.5" />
          </div>
          <div>
            <label for="biz-hours" class="block text-sm font-medium text-ink">Operating Hours</label>
            <input id="biz-hours" v-model="profile.hours" type="text" class="input-field mt-1.5" />
          </div>
        </div>
      </section>

      <!-- Channel Status -->
      <section class="card p-6 space-y-4">
        <div class="border-b border-border pb-3">
          <h2 class="text-sm font-semibold text-ink">Messaging Channels</h2>
          <p class="text-xs text-ink-subtle">Live webhook and provider health status</p>
        </div>

        <ul class="divide-y divide-border">
          <li
            v-for="ch in channels"
            :key="ch.name"
            class="flex items-center justify-between gap-4 py-3.5 first:pt-0 last:pb-0"
          >
            <div class="flex items-center gap-3 min-w-0">
              <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
                <component :is="ch.icon" class="h-4 w-4" aria-hidden="true" />
              </div>
              <div class="min-w-0">
                <p class="truncate text-sm font-medium text-ink">{{ ch.name }}</p>
                <p class="truncate text-xs text-ink-subtle">{{ ch.identifier }}</p>
              </div>
            </div>
            <UiStatusBadge :variant="ch.status" :label="ch.statusLabel" dot />
          </li>
        </ul>
      </section>
    </div>

    <!-- Plan & Usage -->
    <section class="card p-6 space-y-5">
      <div class="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex items-center gap-2">
          <CreditCard class="h-4 w-4 text-accent" aria-hidden="true" />
          <div>
            <h2 class="text-sm font-semibold text-ink">Plan &amp; Usage</h2>
            <p class="text-xs text-ink-subtle">
              Current subscription tier and monthly resource consumption
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <UiStatusBadge
            v-if="usageUsingFallback"
            variant="neutral"
            label="Sample data"
          />
          <UiStatusBadge
            variant="confirmed"
            :label="`${usage.plan} Plan`"
          />
          <button
            type="button"
            class="btn-secondary"
            :disabled="usageLoading"
            @click="loadUsage"
          >
            <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': usageLoading }" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-5 sm:grid-cols-3">
        <div class="space-y-2">
          <div class="flex items-center justify-between text-sm">
            <span class="font-medium text-ink">Conversations</span>
            <span class="tabular-nums text-xs text-ink-muted">
              {{ usage.conversations_used.toLocaleString() }} / {{ usage.conversations_limit.toLocaleString() }}
            </span>
          </div>
          <div class="h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
            <div
              class="h-full rounded-full bg-accent transition-all"
              :style="{ width: `${usagePercent(usage.conversations_used, usage.conversations_limit)}%` }"
            />
          </div>
        </div>

        <div v-if="usage.ai_messages_used !== undefined && usage.ai_messages_limit !== undefined" class="space-y-2">
          <div class="flex items-center justify-between text-sm">
            <span class="font-medium text-ink">AI Messages</span>
            <span class="tabular-nums text-xs text-ink-muted">
              {{ usage.ai_messages_used.toLocaleString() }} / {{ usage.ai_messages_limit.toLocaleString() }}
            </span>
          </div>
          <div class="h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
            <div
              class="h-full rounded-full bg-accent transition-all"
              :style="{ width: `${usagePercent(usage.ai_messages_used, usage.ai_messages_limit)}%` }"
            />
          </div>
        </div>

        <div v-if="usage.seats_used !== undefined && usage.seats_limit !== undefined" class="space-y-2">
          <div class="flex items-center justify-between text-sm">
            <span class="font-medium text-ink">Team Seats</span>
            <span class="tabular-nums text-xs text-ink-muted">
              {{ usage.seats_used }} / {{ usage.seats_limit }}
            </span>
          </div>
          <div class="h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
            <div
              class="h-full rounded-full bg-accent transition-all"
              :style="{ width: `${usagePercent(usage.seats_used, usage.seats_limit)}%` }"
            />
          </div>
        </div>
      </div>

      <p v-if="usage.billing_period" class="text-xs text-ink-subtle">
        Billing period: {{ usage.billing_period }}
      </p>
    </section>

    <!-- Audit Trail -->
    <section class="card overflow-hidden">
      <div class="flex flex-col gap-3 border-b border-border px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex items-center gap-2">
          <ShieldCheck class="h-4 w-4 text-accent" aria-hidden="true" />
          <div>
            <h2 class="text-sm font-semibold text-ink">Audit Trail</h2>
            <p class="text-xs text-ink-subtle">Recent configuration, channel, and security events</p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <UiStatusBadge
            v-if="auditUsingFallback"
            variant="neutral"
            label="Sample data"
          />
          <button
            type="button"
            class="btn-secondary"
            :disabled="auditLoading"
            @click="loadAuditEvents"
          >
            <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': auditLoading }" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-border text-left text-sm">
          <thead class="bg-surface-subtle text-xs font-medium uppercase tracking-wider text-ink-subtle">
            <tr>
              <th scope="col" class="px-6 py-3">Timestamp</th>
              <th scope="col" class="px-6 py-3">Actor</th>
              <th scope="col" class="px-6 py-3">Action</th>
              <th scope="col" class="px-6 py-3">Resource</th>
              <th scope="col" class="px-6 py-3">Status</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border bg-surface">
            <tr
              v-for="evt in auditEvents"
              :key="evt.id"
              class="hover:bg-surface-subtle/60 transition-colors"
            >
              <td class="whitespace-nowrap px-6 py-3.5 text-xs text-ink-muted">{{ evt.timestamp }}</td>
              <td class="whitespace-nowrap px-6 py-3.5 font-medium text-ink">{{ evt.actor }}</td>
              <td class="px-6 py-3.5 text-ink">{{ evt.action }}</td>
              <td class="whitespace-nowrap px-6 py-3.5 font-mono text-xs text-ink-subtle">{{ evt.resource }}</td>
              <td class="whitespace-nowrap px-6 py-3.5">
                <UiStatusBadge :variant="auditBadgeVariant(evt.status)" :label="evt.status" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
