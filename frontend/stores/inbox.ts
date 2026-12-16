import { defineStore } from 'pinia'

export type Channel = 'whatsapp' | 'sms' | 'email'
export type ConversationStatus = 'ai-active' | 'ai-paused' | 'escalated'
export type MessageSender = 'customer' | 'ai' | 'staff'
export type EscalationPriority = 'high' | 'medium' | 'low'

export interface Conversation {
  id: string
  customer_name: string
  customer_phone?: string
  customer_email?: string
  channel: Channel
  status: ConversationStatus
  last_message_preview: string
  last_message_at: string
  unread: boolean
  consent_status: 'opted-in' | 'opted-out' | 'pending'
  escalation_reason?: string
  ai_summary?: string
  next_booking?: string
}

export interface Message {
  id: string
  conversation_id: string
  sender: MessageSender
  sender_name?: string
  content: string
  timestamp: string
}

export interface Escalation {
  id: string
  conversation_id: string
  customer_name: string
  channel: Channel
  priority: EscalationPriority
  reason: string
  created_at: string
  status: 'open' | 'in-progress' | 'resolved'
}

export interface InboxFilters {
  status: 'all' | ConversationStatus
  channel: 'all' | Channel
  search: string
}

const SEED_CONVERSATIONS: Conversation[] = [
  {
    id: 'conv-1',
    customer_name: 'Marcus Vance',
    customer_phone: '+1 (415) 555-0192',
    customer_email: 'marcus.vance@example.com',
    channel: 'whatsapp',
    status: 'escalated',
    last_message_preview: 'Can you confirm if Delta Dental PPO covers the porcelain crown?',
    last_message_at: '6m ago',
    unread: true,
    consent_status: 'opted-in',
    escalation_reason: 'Plan-specific insurance billing verification required',
    ai_summary: 'Customer asked about Delta Dental PPO coverage for a porcelain crown. Escalated due to plan-specific billing verification.',
    next_booking: 'Thu, Dec 18 · 2:00 PM',
  },
  {
    id: 'conv-2',
    customer_name: 'Hannah Abbott',
    customer_phone: '+1 (415) 555-0148',
    customer_email: 'hannah.abbott@example.com',
    channel: 'sms',
    status: 'ai-active',
    last_message_preview: 'Thanks! 10:30 AM tomorrow works great.',
    last_message_at: '14m ago',
    unread: false,
    consent_status: 'opted-in',
    ai_summary: 'AI confirmed Dental Hygiene & Checkup with Dr. Patel for tomorrow at 10:30 AM.',
    next_booking: 'Tomorrow · 10:30 AM',
  },
  {
    id: 'conv-3',
    customer_name: 'David Kim',
    customer_phone: '+1 (415) 555-0183',
    customer_email: 'david.kim@example.com',
    channel: 'email',
    status: 'ai-paused',
    last_message_preview: 'I need to move my Friday appointment to next week.',
    last_message_at: '42m ago',
    unread: false,
    consent_status: 'opted-in',
    escalation_reason: 'External calendar conflict during reschedule',
    ai_summary: 'Reschedule requested. External calendar showed a conflict; handed over to front desk.',
    next_booking: 'Fri, Dec 19 · 9:00 AM',
  },
  {
    id: 'conv-4',
    customer_name: 'Elena Rostova',
    customer_phone: '+1 (415) 555-0211',
    customer_email: 'elena.rostova@example.com',
    channel: 'whatsapp',
    status: 'escalated',
    last_message_preview: 'I am experiencing severe tooth pain and need an emergency slot today.',
    last_message_at: '1h ago',
    unread: true,
    consent_status: 'opted-in',
    escalation_reason: 'Urgent clinical symptom / emergency triage',
    ai_summary: 'Customer reported severe tooth pain requesting same-day emergency slot.',
  },
]

const SEED_MESSAGES: Record<string, Message[]> = {
  'conv-1': [
    {
      id: 'm-1',
      conversation_id: 'conv-1',
      sender: 'customer',
      sender_name: 'Marcus Vance',
      content: 'Hi! I have a crown consultation on Thursday. Can you confirm if Delta Dental PPO covers the porcelain crown?',
      timestamp: '10:12 AM',
    },
    {
      id: 'm-2',
      conversation_id: 'conv-1',
      sender: 'ai',
      sender_name: 'AI Receptionist',
      content: 'Hello Marcus! We do accept Delta Dental PPO, though exact coverage for a porcelain crown depends on your specific plan tier. Let me connect you with our front desk team to verify your benefits.',
      timestamp: '10:12 AM',
    },
  ],
  'conv-2': [
    {
      id: 'm-3',
      conversation_id: 'conv-2',
      sender: 'customer',
      sender_name: 'Hannah Abbott',
      content: 'Do you have any openings for a cleaning tomorrow morning?',
      timestamp: '9:55 AM',
    },
    {
      id: 'm-4',
      conversation_id: 'conv-2',
      sender: 'ai',
      sender_name: 'AI Receptionist',
      content: 'Yes! Dr. Patel has an opening tomorrow at 10:30 AM for a Dental Hygiene & Checkup. Would you like me to book that for you?',
      timestamp: '9:55 AM',
    },
    {
      id: 'm-5',
      conversation_id: 'conv-2',
      sender: 'customer',
      sender_name: 'Hannah Abbott',
      content: 'Thanks! 10:30 AM tomorrow works great.',
      timestamp: '9:58 AM',
    },
  ],
  'conv-3': [
    {
      id: 'm-6',
      conversation_id: 'conv-3',
      sender: 'customer',
      sender_name: 'David Kim',
      content: 'I need to move my Friday appointment to next week.',
      timestamp: '9:20 AM',
    },
    {
      id: 'm-7',
      conversation_id: 'conv-3',
      sender: 'staff',
      sender_name: 'Sarah (Front Desk)',
      content: 'Hi David, I am checking Dr. Patel’s schedule for next week now and will send over two options shortly.',
      timestamp: '9:28 AM',
    },
  ],
  'conv-4': [
    {
      id: 'm-8',
      conversation_id: 'conv-4',
      sender: 'customer',
      sender_name: 'Elena Rostova',
      content: 'I am experiencing severe tooth pain and need an emergency slot today.',
      timestamp: '9:05 AM',
    },
  ],
}

const SEED_ESCALATIONS: Escalation[] = [
  {
    id: 'esc-1',
    conversation_id: 'conv-4',
    customer_name: 'Elena Rostova',
    channel: 'whatsapp',
    priority: 'high',
    reason: 'Urgent clinical symptom / emergency triage',
    created_at: '1h ago',
    status: 'open',
  },
  {
    id: 'esc-2',
    conversation_id: 'conv-1',
    customer_name: 'Marcus Vance',
    channel: 'whatsapp',
    priority: 'medium',
    reason: 'Plan-specific insurance billing verification required',
    created_at: '6m ago',
    status: 'open',
  },
  {
    id: 'esc-3',
    conversation_id: 'conv-3',
    customer_name: 'David Kim',
    channel: 'email',
    priority: 'low',
    reason: 'External calendar conflict during reschedule',
    created_at: '42m ago',
    status: 'in-progress',
  },
]

export const useInboxStore = defineStore('inbox', () => {
  const { apiFetch } = useApi()

  const conversations = ref<Conversation[]>([])
  const activeConversation = ref<Conversation | null>(null)
  const messages = ref<Message[]>([])
  const escalations = ref<Escalation[]>([])
  const filters = ref<InboxFilters>({
    status: 'all',
    channel: 'all',
    search: '',
  })

  const loading = ref(false)
  const messagesLoading = ref(false)
  const sending = ref(false)

  const filteredConversations = computed(() => {
    const query = filters.value.search.trim().toLowerCase()
    return conversations.value.filter((conv) => {
      if (filters.value.status !== 'all' && conv.status !== filters.value.status) {
        return false
      }
      if (filters.value.channel !== 'all' && conv.channel !== filters.value.channel) {
        return false
      }
      if (query) {
        const matchesName = conv.customer_name.toLowerCase().includes(query)
        const matchesPreview = conv.last_message_preview.toLowerCase().includes(query)
        if (!matchesName && !matchesPreview) return false
      }
      return true
    })
  })

  async function fetchConversations() {
    loading.value = true
    try {
      const data = await apiFetch<Conversation[]>('/conversations')
      conversations.value = data
    } catch {
      if (conversations.value.length === 0) {
        conversations.value = [...SEED_CONVERSATIONS]
      }
    } finally {
      loading.value = false
    }
  }

  async function selectConversation(id: string) {
    if (conversations.value.length === 0) {
      await fetchConversations()
    }

    const found = conversations.value.find((c) => c.id === id) ?? null
    if (found) {
      found.unread = false
      activeConversation.value = found
    }

    messagesLoading.value = true
    try {
      const data = await apiFetch<Message[]>(`/conversations/${id}/messages`)
      messages.value = data
    } catch {
      messages.value = [...(SEED_MESSAGES[id] ?? [])]
    } finally {
      messagesLoading.value = false
    }
  }

  async function sendReply(conversationId: string, content: string) {
    const trimmed = content.trim()
    if (!trimmed) return

    sending.value = true
    const optimisticMessage: Message = {
      id: `temp-${Date.now()}`,
      conversation_id: conversationId,
      sender: 'staff',
      sender_name: 'Front Desk',
      content: trimmed,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    }
    messages.value.push(optimisticMessage)

    const conv = conversations.value.find((c) => c.id === conversationId)
    if (conv) {
      conv.last_message_preview = trimmed
      conv.last_message_at = 'Just now'
    }

    try {
      const saved = await apiFetch<Message>(`/conversations/${conversationId}/messages`, {
        method: 'POST',
        body: { content: trimmed },
      })
      const idx = messages.value.findIndex((m) => m.id === optimisticMessage.id)
      if (idx !== -1) {
        messages.value[idx] = saved
      }
    } catch {
      // Keep optimistic message in local/seed mode
    } finally {
      sending.value = false
    }
  }

  async function takeoverConversation(conversationId: string) {
    const conv = conversations.value.find((c) => c.id === conversationId)
    if (conv) {
      conv.status = 'ai-paused'
    }
    if (activeConversation.value?.id === conversationId) {
      activeConversation.value = { ...activeConversation.value, status: 'ai-paused' }
    }

    try {
      await apiFetch(`/conversations/${conversationId}/takeover`, { method: 'POST' })
    } catch {
      // Local state already updated
    }
  }

  async function resumeAi(conversationId: string) {
    const conv = conversations.value.find((c) => c.id === conversationId)
    if (conv) {
      conv.status = 'ai-active'
    }
    if (activeConversation.value?.id === conversationId) {
      activeConversation.value = { ...activeConversation.value, status: 'ai-active' }
    }

    try {
      await apiFetch(`/conversations/${conversationId}/resume-ai`, { method: 'POST' })
    } catch {
      // Local state already updated
    }
  }

  async function fetchEscalations() {
    loading.value = true
    try {
      const data = await apiFetch<Escalation[]>('/escalations')
      escalations.value = data
    } catch {
      if (escalations.value.length === 0) {
        escalations.value = [...SEED_ESCALATIONS]
      }
    } finally {
      loading.value = false
    }
  }

  return {
    conversations,
    activeConversation,
    messages,
    escalations,
    filters,
    loading,
    messagesLoading,
    sending,
    filteredConversations,
    fetchConversations,
    selectConversation,
    sendReply,
    takeoverConversation,
    resumeAi,
    fetchEscalations,
  }
})
