import type { Conversation, Message } from '~/stores/inbox'

type InboxSocketEvent =
  | { event: 'message.created'; data: Message }
  | { event: 'conversation.updated'; data: Partial<Conversation> & { id: string } }

function resolveWsBase(wsBaseConfig: string | undefined, apiBase: string): string {
  if (wsBaseConfig && wsBaseConfig.trim().length > 0) {
    return wsBaseConfig.replace(/\/+$/, '')
  }

  try {
    const parsed = new URL(apiBase)
    const wsProtocol = parsed.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${wsProtocol}//${parsed.host}`
  } catch {
    return 'ws://localhost:8001'
  }
}

export function useInboxSocket() {
  const config = useRuntimeConfig()
  const authStore = useAuthStore()
  const inboxStore = useInboxStore()

  const socket = ref<WebSocket | null>(null)
  const isConnected = ref(false)

  function handleMessageCreated(message: Message) {
    if (inboxStore.activeConversation?.id === message.conversation_id) {
      const exists = inboxStore.messages.some((m) => m.id === message.id)
      if (!exists) {
        inboxStore.messages.push(message)
      }
    }

    const conv = inboxStore.conversations.find((c) => c.id === message.conversation_id)
    if (conv) {
      conv.last_message_preview = message.content
      conv.last_message_at = message.timestamp
      if (inboxStore.activeConversation?.id !== message.conversation_id) {
        conv.unread = true
      }
    }
  }

  function handleConversationUpdated(updated: Partial<Conversation> & { id: string }) {
    const idx = inboxStore.conversations.findIndex((c) => c.id === updated.id)
    if (idx !== -1) {
      inboxStore.conversations[idx] = {
        ...inboxStore.conversations[idx],
        ...updated,
      }
    }

    if (inboxStore.activeConversation?.id === updated.id) {
      inboxStore.activeConversation = {
        ...inboxStore.activeConversation,
        ...updated,
      }
    }
  }

  function connect() {
    if (!import.meta.client) return
    if (socket.value && socket.value.readyState <= WebSocket.OPEN) return

    const token = authStore.accessToken
    if (!token) return

    const wsBase = resolveWsBase(config.public.wsBase as string | undefined, config.public.apiBase as string)
    const url = `${wsBase}/ws/inbox?token=${encodeURIComponent(token)}`

    const ws = new WebSocket(url)
    socket.value = ws

    ws.onopen = () => {
      isConnected.value = true
    }

    ws.onclose = () => {
      isConnected.value = false
      if (socket.value === ws) {
        socket.value = null
      }
    }

    ws.onerror = () => {
      isConnected.value = false
    }

    ws.onmessage = (event: MessageEvent) => {
      try {
        const payload = JSON.parse(event.data) as InboxSocketEvent
        if (payload.event === 'message.created' && payload.data) {
          handleMessageCreated(payload.data)
        } else if (payload.event === 'conversation.updated' && payload.data) {
          handleConversationUpdated(payload.data)
        }
      } catch {
        // Ignore malformed WebSocket frames
      }
    }
  }

  function disconnect() {
    if (socket.value) {
      socket.value.close()
      socket.value = null
    }
    isConnected.value = false
  }

  onMounted(() => {
    connect()
  })

  onUnmounted(() => {
    disconnect()
  })

  return {
    isConnected,
    connect,
    disconnect,
  }
}
