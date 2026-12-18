<script setup lang="ts">
import { AlertTriangle, Clock, UserCheck, ArrowRight } from 'lucide-vue-next'
import type { Channel, EscalationPriority } from '~/stores/inbox'

const inboxStore = useInboxStore()
const router = useRouter()

const takingOverId = ref<string | null>(null)
const actionError = ref<string | null>(null)

const priorityClasses: Record<EscalationPriority, string> = {
  high: 'bg-red-50 text-red-700 ring-red-600/20',
  medium: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  low: 'bg-slate-100 text-slate-700 ring-slate-500/20',
}

const channelLabels: Record<Channel, string> = {
  whatsapp: 'WhatsApp',
  sms: 'SMS',
  email: 'Email',
}

onMounted(() => {
  inboxStore.fetchEscalations()
})

async function handleOpenAndTakeOver(conversationId: string) {
  takingOverId.value = conversationId
  actionError.value = null
  try {
    await inboxStore.takeoverConversation(conversationId)
    await router.push({ path: '/inbox', query: { conversationId } })
  } catch {
    actionError.value = 'Unable to take over conversation. Please try again.'
  } finally {
    takingOverId.value = null
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-slate-900">Escalation Queue</h1>
        <p class="mt-1 text-sm text-slate-500">
          Prioritised conversations escalated by the AI receptionist for human review.
        </p>
      </div>

      <NuxtLink
        to="/inbox"
        class="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
      >
        Open Unified Inbox
        <ArrowRight class="h-4 w-4" aria-hidden="true" />
      </NuxtLink>
    </div>

    <div
      v-if="actionError"
      role="alert"
      class="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
    >
      <AlertTriangle class="h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{{ actionError }}</span>
    </div>

    <div v-if="inboxStore.loading" role="status" class="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
      Loading escalations...
    </div>

    <div
      v-else-if="inboxStore.escalations.length === 0"
      role="status"
      class="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500"
    >
      No active escalations in the queue.
    </div>

    <div v-else class="space-y-3">
      <div
        v-for="esc in inboxStore.escalations"
        :key="esc.id"
        class="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition-shadow hover:shadow-md sm:flex-row sm:items-center"
      >
        <div class="space-y-1.5 min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <span
              class="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide ring-1 ring-inset"
              :class="priorityClasses[esc.priority]"
            >
              <AlertTriangle class="h-3 w-3" aria-hidden="true" />
              {{ esc.priority }} priority
            </span>

            <span class="text-sm font-semibold text-slate-900">
              {{ esc.customer_name }}
            </span>

            <span class="rounded bg-slate-100 px-1.5 py-0.5 text-xs font-medium text-slate-600">
              {{ channelLabels[esc.channel] }}
            </span>

            <span class="inline-flex items-center gap-1 text-xs tabular-nums text-slate-400">
              <Clock class="h-3.5 w-3.5" aria-hidden="true" />
              {{ esc.created_at }}
            </span>
          </div>

          <p class="text-sm text-slate-600">
            {{ esc.reason }}
          </p>
        </div>

        <div class="shrink-0">
          <button
            type="button"
            :disabled="takingOverId === esc.conversation_id"
            class="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1 disabled:opacity-50 sm:w-auto"
            @click="handleOpenAndTakeOver(esc.conversation_id)"
          >
            <UserCheck class="h-4 w-4" aria-hidden="true" />
            {{ takingOverId === esc.conversation_id ? 'Taking over...' : 'Open & Take Over' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
