<script setup lang="ts">
import {
  MessageSquare,
  Bot,
  AlertTriangle,
  CalendarCheck,
  RefreshCw,
  MessageCircle,
  Phone,
  Mail,
  Mic,
} from 'lucide-vue-next'

interface ChannelMetric {
  channel: 'whatsapp' | 'sms' | 'email' | 'voice'
  label: string
  conversations: number
  resolutionRate: number
  sharePct: number
}

interface BookingConversionSummary {
  totalInquiries: number
  qualifiedLeads: number
  confirmedBookings: number
  conversionRate: number
  avgResponseSeconds: number
}

interface AnalyticsSummaryResponse {
  totalConversations: number
  totalConversationsDelta?: string
  aiResolutionRate: number
  aiResolutionRateDelta?: string
  escalations: number
  escalationsDelta?: string
  confirmedBookings: number
  confirmedBookingsDelta?: string
  channels?: ChannelMetric[]
  bookingConversion?: BookingConversionSummary
}

const FALLBACK_ANALYTICS: AnalyticsSummaryResponse = {
  totalConversations: 1284,
  totalConversationsDelta: '+14% vs last 30d',
  aiResolutionRate: 86.4,
  aiResolutionRateDelta: '+2.1%',
  escalations: 42,
  escalationsDelta: '-8% vs last 30d',
  confirmedBookings: 318,
  confirmedBookingsDelta: '+19% vs last 30d',
  channels: [
    { channel: 'whatsapp', label: 'WhatsApp Business', conversations: 742, resolutionRate: 89.2, sharePct: 58 },
    { channel: 'sms', label: 'SMS', conversations: 348, resolutionRate: 84.5, sharePct: 27 },
    { channel: 'email', label: 'Email', conversations: 194, resolutionRate: 79.4, sharePct: 15 },
    { channel: 'voice', label: 'Voice (Reserved)', conversations: 0, resolutionRate: 0, sharePct: 0 },
  ],
  bookingConversion: {
    totalInquiries: 640,
    qualifiedLeads: 452,
    confirmedBookings: 318,
    conversionRate: 49.7,
    avgResponseSeconds: 4.2,
  },
}

const { apiFetch } = useApi()

const loading = ref(true)
const usingFallback = ref(false)
const summary = ref<AnalyticsSummaryResponse>(FALLBACK_ANALYTICS)

const channelIcons = {
  whatsapp: MessageCircle,
  sms: Phone,
  email: Mail,
  voice: Mic,
} as const

interface BackendAnalyticsSummaryResponse {
  total_conversations?: number
  ai_resolution_rate?: number
  escalation_count?: number
  confirmed_bookings?: number
  pending_sync_bookings?: number
  totalConversations?: number
  totalConversationsDelta?: string
  aiResolutionRate?: number
  aiResolutionRateDelta?: string
  escalations?: number
  escalationsDelta?: string
  confirmedBookings?: number
  confirmedBookingsDelta?: string
  channels?: ChannelMetric[]
  bookingConversion?: BookingConversionSummary
}

async function loadAnalytics() {
  loading.value = true
  usingFallback.value = false
  try {
    const data = await apiFetch<BackendAnalyticsSummaryResponse>('/analytics/summary')
    summary.value = {
      ...FALLBACK_ANALYTICS,
      totalConversations: data.total_conversations ?? data.totalConversations ?? FALLBACK_ANALYTICS.totalConversations,
      totalConversationsDelta: data.totalConversationsDelta,
      aiResolutionRate: data.ai_resolution_rate ?? data.aiResolutionRate ?? FALLBACK_ANALYTICS.aiResolutionRate,
      aiResolutionRateDelta: data.aiResolutionRateDelta,
      escalations: data.escalation_count ?? data.escalations ?? FALLBACK_ANALYTICS.escalations,
      escalationsDelta: data.escalationsDelta,
      confirmedBookings: data.confirmed_bookings ?? data.confirmedBookings ?? FALLBACK_ANALYTICS.confirmedBookings,
      confirmedBookingsDelta: data.confirmedBookingsDelta,
      channels: data.channels?.length ? data.channels : FALLBACK_ANALYTICS.channels,
      bookingConversion: data.bookingConversion ?? FALLBACK_ANALYTICS.bookingConversion,
    }
  } catch {
    summary.value = FALLBACK_ANALYTICS
    usingFallback.value = true
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadAnalytics()
})

const conversionStages = computed(() => {
  const conv = summary.value.bookingConversion ?? FALLBACK_ANALYTICS.bookingConversion!
  return [
    { label: 'Total Booking Inquiries', value: conv.totalInquiries, pct: 100 },
    {
      label: 'Qualified Leads',
      value: conv.qualifiedLeads,
      pct: conv.totalInquiries > 0 ? Math.round((conv.qualifiedLeads / conv.totalInquiries) * 100) : 0,
    },
    {
      label: 'Confirmed Bookings',
      value: conv.confirmedBookings,
      pct: conv.totalInquiries > 0 ? Math.round((conv.confirmedBookings / conv.totalInquiries) * 100) : 0,
    },
  ]
})
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">Analytics</h1>
        <p class="mt-1 text-sm text-ink-muted">
          AI receptionist resolution performance, channel volume, and booking conversion.
        </p>
      </div>
      <div class="flex items-center gap-3">
        <UiStatusBadge
          v-if="usingFallback"
          variant="neutral"
          label="Sample data"
        />
        <button
          type="button"
          class="btn-secondary"
          :disabled="loading"
          @click="loadAnalytics"
        >
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': loading }" aria-hidden="true" />
          Refresh
        </button>
      </div>
    </div>

    <!-- KPI StatCards -->
    <section aria-label="Key performance indicators" :aria-busy="loading" class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <UiStatCard
        label="Total Conversations"
        :value="summary.totalConversations.toLocaleString()"
        :delta="summary.totalConversationsDelta"
        delta-type="positive"
        :icon="MessageSquare"
      />
      <UiStatCard
        label="AI Resolution Rate"
        :value="`${summary.aiResolutionRate.toFixed(1)}%`"
        :delta="summary.aiResolutionRateDelta"
        delta-type="positive"
        :icon="Bot"
      />
      <UiStatCard
        label="Escalations"
        :value="summary.escalations.toLocaleString()"
        :delta="summary.escalationsDelta"
        delta-type="positive"
        :icon="AlertTriangle"
      />
      <UiStatCard
        label="Confirmed Bookings"
        :value="summary.confirmedBookings.toLocaleString()"
        :delta="summary.confirmedBookingsDelta"
        delta-type="positive"
        :icon="CalendarCheck"
      />
    </section>

    <!-- Channel Breakdown & Booking Conversion -->
    <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <!-- Channel Breakdown -->
      <section class="card p-6 space-y-5">
        <div class="border-b border-border pb-3">
          <h2 class="text-sm font-semibold text-ink">Channel Breakdown</h2>
          <p class="text-xs text-ink-subtle">Conversation volume and AI resolution rate by channel</p>
        </div>

        <ul class="space-y-4">
          <li
            v-for="ch in summary.channels"
            :key="ch.channel"
            class="space-y-2"
          >
            <div class="flex items-center justify-between gap-3">
              <div class="flex items-center gap-2.5 min-w-0">
                <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
                  <component :is="channelIcons[ch.channel]" class="h-4 w-4" aria-hidden="true" />
                </div>
                <div class="min-w-0">
                  <p class="truncate text-sm font-medium text-ink">{{ ch.label }}</p>
                  <p class="text-xs text-ink-subtle">
                    {{ ch.conversations.toLocaleString() }} conversations
                  </p>
                </div>
              </div>
              <div class="text-right shrink-0">
                <p class="text-sm font-semibold text-ink">{{ ch.sharePct }}%</p>
                <p class="text-xs text-ink-subtle">
                  {{ ch.conversations > 0 ? `${ch.resolutionRate.toFixed(1)}% AI resolved` : 'Coming soon' }}
                </p>
              </div>
            </div>
            <div
              role="progressbar"
              :aria-valuenow="ch.sharePct"
              aria-valuemin="0"
              aria-valuemax="100"
              :aria-label="`${ch.label} conversation share`"
              class="h-2 w-full overflow-hidden rounded-full bg-surface-subtle"
            >
              <div
                class="h-full rounded-full bg-accent transition-all duration-300"
                :style="{ width: `${ch.sharePct}%` }"
              />
            </div>
          </li>
        </ul>
      </section>

      <!-- Booking Conversion Summary -->
      <section class="card p-6 space-y-5">
        <div class="flex items-start justify-between gap-3 border-b border-border pb-3">
          <div>
            <h2 class="text-sm font-semibold text-ink">Booking Conversion Summary</h2>
            <p class="text-xs text-ink-subtle">From initial inquiry to confirmed appointment</p>
          </div>
          <UiStatusBadge
            variant="confirmed"
            :label="`${(summary.bookingConversion?.conversionRate ?? 0).toFixed(1)}% Conversion`"
          />
        </div>

        <div class="space-y-4">
          <div
            v-for="stage in conversionStages"
            :key="stage.label"
            class="space-y-1.5"
          >
            <div class="flex items-center justify-between text-sm">
              <span class="font-medium text-ink">{{ stage.label }}</span>
              <span class="font-semibold text-ink">
                {{ stage.value.toLocaleString() }}
                <span class="ml-1 text-xs font-normal text-ink-subtle">({{ stage.pct }}%)</span>
              </span>
            </div>
            <div
              role="progressbar"
              :aria-valuenow="stage.pct"
              aria-valuemin="0"
              aria-valuemax="100"
              :aria-label="stage.label"
              class="h-2 w-full overflow-hidden rounded-full bg-surface-subtle"
            >
              <div
                class="h-full rounded-full bg-emerald-500 transition-all duration-300"
                :style="{ width: `${stage.pct}%` }"
              />
            </div>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4 rounded-lg border border-border bg-surface-subtle p-4">
          <div>
            <p class="text-xs text-ink-subtle">Avg. AI First Response</p>
            <p class="mt-1 text-lg font-semibold text-ink">
              {{ (summary.bookingConversion?.avgResponseSeconds ?? 0).toFixed(1) }}s
            </p>
          </div>
          <div>
            <p class="text-xs text-ink-subtle">Confirmed Bookings</p>
            <p class="mt-1 text-lg font-semibold text-ink">
              {{ (summary.bookingConversion?.confirmedBookings ?? 0).toLocaleString() }}
            </p>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
