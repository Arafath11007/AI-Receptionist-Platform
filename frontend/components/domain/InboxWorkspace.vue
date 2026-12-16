<script setup lang="ts">
import {
  Search,
  Send,
  Bot,
  UserCheck,
  Phone,
  Mail,
  ShieldCheck,
  AlertTriangle,
  ArrowLeft,
  Info,
  Calendar,
  Sparkles,
} from 'lucide-vue-next'
import type { BadgeVariant } from '~/components/ui/StatusBadge.vue'
import type { Channel, ConversationStatus } from '~/stores/inbox'

const props = defineProps<{
  initialConversationId?: string
}>()

const inboxStore = useInboxStore()
useInboxSocket()
const replyText = ref('')
const showContextMobile = ref(false)
const mobileView = ref<'list' | 'thread'>('list')

const statusMeta: Record<ConversationStatus, { label: string; variant: BadgeVariant }> = {
  'ai-active': { label: 'AI Active', variant: 'ai-active' },
  'ai-paused': { label: 'AI Paused', variant: 'human-takeover' },
  escalated: { label: 'Escalated', variant: 'escalated' },
}

const channelMeta: Record<Channel, { label: string; classes: string }> = {
  whatsapp: { label: 'WhatsApp', classes: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20' },
  sms: { label: 'SMS', classes: 'bg-sky-50 text-sky-700 ring-sky-600/20' },
  email: { label: 'Email', classes: 'bg-violet-50 text-violet-700 ring-violet-600/20' },
}

const consentMeta: Record<string, { label: string; classes: string }> = {
  'opted-in': { label: 'Opted In', classes: 'bg-emerald-50 text-emerald-700' },
  'opted-out': { label: 'Opted Out', classes: 'bg-red-50 text-red-700' },
  pending: { label: 'Pending', classes: 'bg-amber-50 text-amber-800' },
}

onMounted(async () => {
  await inboxStore.fetchConversations()
  const targetId =
    props.initialConversationId ||
    inboxStore.activeConversation?.id ||
    inboxStore.conversations[0]?.id

  if (targetId) {
    await inboxStore.selectConversation(targetId)
    if (props.initialConversationId) {
      mobileView.value = 'thread'
    }
  }
})

watch(
  () => props.initialConversationId,
  async (newId) => {
    if (newId) {
      await inboxStore.selectConversation(newId)
      mobileView.value = 'thread'
    }
  }
)

async function handleSelectConversation(id: string) {
  await inboxStore.selectConversation(id)
  mobileView.value = 'thread'
}

async function handleSend() {
  if (!inboxStore.activeConversation || !replyText.value.trim()) return
  const text = replyText.value
  replyText.value = ''
  await inboxStore.sendReply(inboxStore.activeConversation.id, text)
}

function handleKeydown(e: KeyboardEvent) {
  if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
    e.preventDefault()
    handleSend()
  }
}
</script>

<template>
  <div class="flex h-[calc(100vh-8rem)] min-h-[540px] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
    <!-- Left Column: Filterable Conversation List -->
    <aside
      class="flex w-full flex-col border-r border-slate-200 lg:w-80 lg:shrink-0"
      :class="mobileView === 'thread' ? 'hidden lg:flex' : 'flex'"
      aria-label="Conversations"
    >
      <div class="space-y-3 border-b border-slate-200 p-3">
        <div class="relative">
          <Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            v-model="inboxStore.filters.search"
            type="search"
            placeholder="Search conversations..."
            class="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
        </div>

        <!-- Status Filter Pills -->
        <div class="flex flex-wrap gap-1.5">
          <button
            v-for="opt in [
              { value: 'all', label: 'All' },
              { value: 'escalated', label: 'Escalated' },
              { value: 'ai-active', label: 'AI Active' },
              { value: 'ai-paused', label: 'AI Paused' },
            ]"
            :key="opt.value"
            type="button"
            class="rounded-full px-2.5 py-1 text-xs font-medium transition-colors"
            :class="
              inboxStore.filters.status === opt.value
                ? 'bg-slate-900 text-white'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
            "
            @click="inboxStore.filters.status = opt.value as any"
          >
            {{ opt.label }}
          </button>
        </div>

        <!-- Channel Filter -->
        <div class="flex items-center gap-1.5">
          <span class="text-xs font-medium text-slate-500">Channel:</span>
          <select
            v-model="inboxStore.filters.channel"
            aria-label="Filter by channel"
            class="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="all">All Channels</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="sms">SMS</option>
            <option value="email">Email</option>
          </select>
        </div>
      </div>

      <!-- Conversation Items -->
      <div class="flex-1 overflow-y-auto divide-y divide-slate-100">
        <div v-if="inboxStore.loading" class="p-4 text-center text-sm text-slate-500">
          Loading conversations...
        </div>

        <div
          v-else-if="inboxStore.filteredConversations.length === 0"
          class="p-6 text-center text-sm text-slate-500"
        >
          No conversations match your filters.
        </div>

        <button
          v-for="conv in inboxStore.filteredConversations"
          :key="conv.id"
          type="button"
          class="flex w-full flex-col gap-1.5 p-3.5 text-left transition-colors hover:bg-slate-50"
          :class="inboxStore.activeConversation?.id === conv.id ? 'bg-indigo-50/60' : ''"
          @click="handleSelectConversation(conv.id)"
        >
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-2 min-w-0">
              <span
                v-if="conv.unread"
                class="h-2 w-2 shrink-0 rounded-full bg-indigo-600"
                aria-label="Unread"
              />
              <span class="truncate text-sm font-semibold text-slate-900">
                {{ conv.customer_name }}
              </span>
            </div>
            <span class="shrink-0 text-xs tabular-nums text-slate-400">
              {{ conv.last_message_at }}
            </span>
          </div>

          <p class="line-clamp-2 text-xs text-slate-600">
            {{ conv.last_message_preview }}
          </p>

          <div class="mt-0.5 flex items-center justify-between gap-2">
            <span
              class="inline-flex items-center rounded px-1.5 py-0.5 text-[11px] font-medium ring-1 ring-inset"
              :class="channelMeta[conv.channel].classes"
            >
              {{ channelMeta[conv.channel].label }}
            </span>

            <UiStatusBadge
              :variant="statusMeta[conv.status].variant"
              :label="statusMeta[conv.status].label"
              dot
            />
          </div>
        </button>
      </div>
    </aside>

    <!-- Center Column: Message Thread & Composer -->
    <main
      class="flex flex-1 flex-col min-w-0 bg-slate-50/40"
      :class="mobileView === 'list' ? 'hidden lg:flex' : 'flex'"
    >
      <template v-if="inboxStore.activeConversation">
        <!-- Thread Header + Takeover / Resume AI Action Bar -->
        <header class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3">
          <div class="flex items-center gap-3 min-w-0">
            <button
              type="button"
              class="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden"
              aria-label="Back to conversation list"
              @click="mobileView = 'list'"
            >
              <ArrowLeft class="h-4 w-4" />
            </button>

            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <h2 class="truncate text-sm font-semibold text-slate-900">
                  {{ inboxStore.activeConversation.customer_name }}
                </h2>
                <span
                  class="inline-flex items-center rounded px-1.5 py-0.5 text-[11px] font-medium ring-1 ring-inset"
                  :class="channelMeta[inboxStore.activeConversation.channel].classes"
                >
                  {{ channelMeta[inboxStore.activeConversation.channel].label }}
                </span>
              </div>
              <div class="mt-0.5 flex items-center gap-2">
                <UiStatusBadge
                  :variant="statusMeta[inboxStore.activeConversation.status].variant"
                  :label="statusMeta[inboxStore.activeConversation.status].label"
                  dot
                />
              </div>
            </div>
          </div>

          <div class="flex items-center gap-2">
            <button
              v-if="inboxStore.activeConversation.status !== 'ai-paused'"
              type="button"
              class="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
              @click="inboxStore.takeoverConversation(inboxStore.activeConversation.id)"
            >
              <UserCheck class="h-3.5 w-3.5" />
              Take Over from AI
            </button>

            <button
              v-else
              type="button"
              class="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 hover:bg-emerald-100 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:ring-offset-1"
              @click="inboxStore.resumeAi(inboxStore.activeConversation.id)"
            >
              <Bot class="h-3.5 w-3.5" />
              Resume AI
            </button>

            <button
              type="button"
              class="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 xl:hidden"
              aria-label="Toggle customer context"
              @click="showContextMobile = !showContextMobile"
            >
              <Info class="h-4 w-4" />
            </button>
          </div>
        </header>

        <!-- Messages -->
        <div class="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
          <div v-if="inboxStore.messagesLoading" class="text-center text-sm text-slate-500">
            Loading messages...
          </div>

          <div
            v-for="msg in inboxStore.messages"
            :key="msg.id"
            class="flex flex-col"
            :class="msg.sender === 'customer' ? 'items-start' : 'items-end'"
          >
            <div class="mb-1 flex items-center gap-1.5 text-[11px] text-slate-500">
              <span class="font-medium">
                {{
                  msg.sender === 'customer'
                    ? msg.sender_name || inboxStore.activeConversation.customer_name
                    : msg.sender === 'ai'
                      ? 'AI Receptionist'
                      : msg.sender_name || 'Staff'
                }}
              </span>
              <span>·</span>
              <span class="tabular-nums">{{ msg.timestamp }}</span>
            </div>

            <div
              class="max-w-[80%] rounded-2xl px-4 py-2.5 text-sm shadow-sm"
              :class="{
                'bg-white text-slate-900 border border-slate-200 rounded-tl-sm': msg.sender === 'customer',
                'bg-emerald-50 text-emerald-950 border border-emerald-200 rounded-tr-sm': msg.sender === 'ai',
                'bg-indigo-600 text-white rounded-tr-sm': msg.sender === 'staff',
              }"
            >
              <p class="whitespace-pre-wrap leading-relaxed">{{ msg.content }}</p>
            </div>
          </div>
        </div>

        <!-- Reply Composer -->
        <form
          class="border-t border-slate-200 bg-white p-3"
          @submit.prevent="handleSend"
        >
          <div class="flex items-end gap-2">
            <textarea
              v-model="replyText"
              rows="2"
              placeholder="Write a reply... (Ctrl/Cmd + Enter to send)"
              class="flex-1 resize-none rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
              @keydown="handleKeydown"
            />
            <button
              type="submit"
              :disabled="!replyText.trim() || inboxStore.sending"
              class="inline-flex h-10 items-center gap-1.5 rounded-lg bg-indigo-600 px-4 text-sm font-medium text-white shadow-sm hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Send class="h-4 w-4" />
              Send
            </button>
          </div>
        </form>
      </template>

      <div v-else class="flex flex-1 items-center justify-center p-8 text-sm text-slate-500">
        Select a conversation to view the thread.
      </div>
    </main>

    <!-- Right Column: Customer & AI Context Panel -->
    <aside
      v-if="inboxStore.activeConversation"
      class="w-full border-l border-slate-200 bg-white p-4 overflow-y-auto xl:block xl:w-80 xl:shrink-0"
      :class="showContextMobile ? 'block' : 'hidden'"
      aria-label="Customer and AI Context"
    >
      <div class="space-y-5">
        <div>
          <h3 class="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Customer Details
          </h3>
          <p class="mt-2 text-base font-semibold text-slate-900">
            {{ inboxStore.activeConversation.customer_name }}
          </p>

          <dl class="mt-3 space-y-2 text-sm">
            <div v-if="inboxStore.activeConversation.customer_phone" class="flex items-center gap-2 text-slate-600">
              <Phone class="h-4 w-4 shrink-0 text-slate-400" />
              <dd>{{ inboxStore.activeConversation.customer_phone }}</dd>
            </div>
            <div v-if="inboxStore.activeConversation.customer_email" class="flex items-center gap-2 text-slate-600">
              <Mail class="h-4 w-4 shrink-0 text-slate-400" />
              <dd class="truncate">{{ inboxStore.activeConversation.customer_email }}</dd>
            </div>
            <div class="flex items-center gap-2 pt-1">
              <ShieldCheck class="h-4 w-4 shrink-0 text-slate-400" />
              <span class="text-xs text-slate-500">Consent:</span>
              <span
                class="rounded-full px-2 py-0.5 text-xs font-medium"
                :class="consentMeta[inboxStore.activeConversation.consent_status]?.classes"
              >
                {{ consentMeta[inboxStore.activeConversation.consent_status]?.label }}
              </span>
            </div>
          </dl>
        </div>

        <!-- Escalation Reason -->
        <div
          v-if="inboxStore.activeConversation.escalation_reason"
          class="rounded-lg border border-amber-200 bg-amber-50 p-3"
        >
          <div class="flex items-center gap-1.5 text-xs font-semibold text-amber-800">
            <AlertTriangle class="h-4 w-4 shrink-0" />
            Escalation Reason
          </div>
          <p class="mt-1 text-xs leading-relaxed text-amber-900">
            {{ inboxStore.activeConversation.escalation_reason }}
          </p>
        </div>

        <!-- AI Summary -->
        <div v-if="inboxStore.activeConversation.ai_summary" class="space-y-1.5">
          <div class="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
            <Sparkles class="h-3.5 w-3.5 text-indigo-500" />
            AI Summary
          </div>
          <p class="rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-700">
            {{ inboxStore.activeConversation.ai_summary }}
          </p>
        </div>

        <!-- Next Booking -->
        <div v-if="inboxStore.activeConversation.next_booking" class="space-y-1.5">
          <div class="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
            <Calendar class="h-3.5 w-3.5 text-slate-400" />
            Next Booking
          </div>
          <p class="rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-800">
            {{ inboxStore.activeConversation.next_booking }}
          </p>
        </div>
      </div>
    </aside>
  </div>
</template>
