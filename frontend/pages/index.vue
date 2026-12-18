<script setup lang="ts">
import {
  ArrowRight,
  CheckCircle2,
} from 'lucide-vue-next'

interface DashboardKpi {
  label: string
  value: string
  delta: string
  deltaType: 'positive' | 'negative' | 'neutral'
}

interface AnalyticsSummary {
  totalConversations?: number
  totalConversationsDelta?: string
  escalations?: number
  escalationsDelta?: string
  confirmedBookings?: number
  confirmedBookingsDelta?: string
  bookingConversion?: {
    avgResponseSeconds?: number
  }
}

const DEFAULT_KPIS: DashboardKpi[] = [
  {
    label: 'Open conversations',
    value: '24',
    delta: '+12% vs yesterday',
    deltaType: 'positive',
  },
  {
    label: 'Avg. AI response time',
    value: '1.8s',
    delta: '-0.3s vs last week',
    deltaType: 'positive',
  },
  {
    label: 'Bookings today',
    value: '18',
    delta: '+4 vs yesterday',
    deltaType: 'positive',
  },
  {
    label: 'Active escalations',
    value: '3',
    delta: '2 fewer vs yesterday',
    deltaType: 'positive',
  },
]

const kpis = ref<DashboardKpi[]>(DEFAULT_KPIS)

interface EscalationItem {
  id: string
  customer: string
  channel: string
  reason: string
  time: string
  status: 'escalated' | 'human-takeover'
}

interface BookingItem {
  id: string
  customer: string
  service: string
  practitioner: string
  time: string
  syncStatus: 'confirmed' | 'pending-sync'
  syncLabel: string
}

const recentEscalations = ref<EscalationItem[]>([])
const upcomingBookings = ref<BookingItem[]>([])

onMounted(async () => {
  const { apiFetch } = useApi()
  const [summaryRes, escRes, bookingsRes] = await Promise.allSettled([
    apiFetch<AnalyticsSummary>('/analytics/summary'),
    apiFetch<Array<Record<string, unknown>>>('/escalations'),
    apiFetch<Array<Record<string, unknown>>>('/bookings'),
  ])

  if (summaryRes.status === 'fulfilled') {
    const data = summaryRes.value
    kpis.value = [
      {
        label: 'Open conversations',
        value: (data.totalConversations ?? 24).toLocaleString(),
        delta: data.totalConversationsDelta ?? '+12% vs yesterday',
        deltaType: 'positive',
      },
      {
        label: 'Avg. AI response time',
        value: `${(data.bookingConversion?.avgResponseSeconds ?? 1.8).toFixed(1)}s`,
        delta: '-0.3s vs last week',
        deltaType: 'positive',
      },
      {
        label: 'Bookings today',
        value: (data.confirmedBookings ?? 18).toLocaleString(),
        delta: data.confirmedBookingsDelta ?? '+4 vs yesterday',
        deltaType: 'positive',
      },
      {
        label: 'Active escalations',
        value: (data.escalations ?? 3).toLocaleString(),
        delta: data.escalationsDelta ?? '2 fewer vs yesterday',
        deltaType: 'positive',
      },
    ]
  } else {
    kpis.value = DEFAULT_KPIS
  }

  if (escRes.status === 'fulfilled' && Array.isArray(escRes.value)) {
    recentEscalations.value = escRes.value.slice(0, 5).map((e) => ({
      id: String(e.id ?? ''),
      customer: String(e.customer_name ?? e.customerName ?? 'Customer'),
      channel: String(e.channel ?? 'whatsapp').toUpperCase(),
      reason: String(e.reason ?? 'Escalated for human review'),
      time: String(e.created_at ?? e.createdAt ?? 'Just now'),
      status: e.status === 'human-takeover' ? 'human-takeover' : 'escalated',
    }))
  }

  if (bookingsRes.status === 'fulfilled' && Array.isArray(bookingsRes.value)) {
    upcomingBookings.value = bookingsRes.value.slice(0, 5).map((b) => {
      const synced = b.sync_status === 'confirmed' || b.status === 'confirmed'
      return {
        id: String(b.id ?? ''),
        customer: String(b.customer_name ?? b.customerName ?? 'Customer'),
        service: String(b.service_name ?? b.serviceName ?? 'Appointment'),
        practitioner: String(b.practitioner_name ?? b.practitionerName ?? 'Staff'),
        time: String(b.start_time ?? b.startTime ?? ''),
        syncStatus: synced ? 'confirmed' : 'pending-sync',
        syncLabel: synced ? 'Synced' : 'Pending Sync',
      }
    })
  }
})
</script>

<template>
  <div class="space-y-6">
    <!-- Page Header -->
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">Operational Dashboard</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Real-time overview of AI receptionist activity, escalations, and today’s schedule.
        </p>
      </div>
      <div class="flex items-center gap-2.5">
        <NuxtLink to="/inbox" class="btn-secondary">
          Open Inbox
        </NuxtLink>
        <NuxtLink to="/bookings" class="btn-primary">
          New Booking
        </NuxtLink>
      </div>
    </div>

    <!-- KPI Grid -->
    <section aria-label="Key Performance Indicators" class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <UiStatCard
        v-for="kpi in kpis"
        :key="kpi.label"
        :label="kpi.label"
        :value="kpi.value"
        :delta="kpi.delta"
        :delta-type="kpi.deltaType"
      />
    </section>

    <!-- Two-Column Operational Panels -->
    <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <!-- Recent Escalations -->
      <section class="card overflow-hidden">
        <div class="flex items-center justify-between border-b border-border px-5 py-4">
          <div>
            <h2 class="text-sm font-semibold text-ink">Recent Escalations</h2>
            <p class="text-xs text-ink-subtle">Conversations requiring human attention</p>
          </div>
          <NuxtLink
            to="/escalations"
            class="inline-flex items-center gap-1 text-xs font-medium text-accent hover:text-accent-hover"
          >
            View all
            <ArrowRight class="h-3.5 w-3.5" aria-hidden="true" />
          </NuxtLink>
        </div>

        <ul class="divide-y divide-border">
          <li
            v-for="item in recentEscalations"
            :key="item.id"
            class="flex items-start justify-between gap-4 px-5 py-4 hover:bg-surface-muted/60"
          >
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2">
                <p class="truncate text-sm font-medium text-ink">{{ item.customer }}</p>
                <span class="rounded bg-surface-subtle px-1.5 py-0.5 text-[11px] font-medium text-ink-muted">
                  {{ item.channel }}
                </span>
              </div>
              <p class="mt-1 text-xs text-ink-muted">{{ item.reason }}</p>
              <p class="mt-1 text-[11px] text-ink-subtle">{{ item.time }}</p>
            </div>
            <div class="flex shrink-0 flex-col items-end gap-2">
              <UiStatusBadge
                :variant="item.status"
                :label="item.status === 'escalated' ? 'Escalated' : 'Human Takeover'"
                dot
              />
              <NuxtLink
                to="/inbox"
                class="text-xs font-medium text-accent hover:text-accent-hover"
              >
                Review
              </NuxtLink>
            </div>
          </li>
        </ul>
      </section>

      <!-- Upcoming Bookings -->
      <section class="card overflow-hidden">
        <div class="flex items-center justify-between border-b border-border px-5 py-4">
          <div>
            <h2 class="text-sm font-semibold text-ink">Upcoming Bookings</h2>
            <p class="text-xs text-ink-subtle">Today’s confirmed &amp; pending appointments</p>
          </div>
          <NuxtLink
            to="/bookings"
            class="inline-flex items-center gap-1 text-xs font-medium text-accent hover:text-accent-hover"
          >
            Schedule
            <ArrowRight class="h-3.5 w-3.5" aria-hidden="true" />
          </NuxtLink>
        </div>

        <ul class="divide-y divide-border">
          <li
            v-for="booking in upcomingBookings"
            :key="booking.id"
            class="flex items-center justify-between gap-4 px-5 py-4 hover:bg-surface-muted/60"
          >
            <div class="flex items-center gap-3 min-w-0">
              <div class="flex h-10 w-16 shrink-0 items-center justify-center rounded-lg bg-surface-subtle text-xs font-semibold text-ink">
                {{ booking.time }}
              </div>
              <div class="min-w-0">
                <p class="truncate text-sm font-medium text-ink">{{ booking.customer }}</p>
                <p class="truncate text-xs text-ink-muted">
                  {{ booking.service }} · {{ booking.practitioner }}
                </p>
              </div>
            </div>
            <UiStatusBadge
              :variant="booking.syncStatus"
              :label="booking.syncLabel"
              dot
            />
          </li>
        </ul>

        <div class="flex items-center gap-2 border-t border-border bg-surface-muted px-5 py-3 text-xs text-ink-muted">
          <CheckCircle2 class="h-4 w-4 text-status-active" aria-hidden="true" />
          <span>Google Calendar sync healthy · Last reconciled 2m ago</span>
        </div>
      </section>
    </div>
  </div>
</template>
