<script setup lang="ts">
import {
  BookOpen,
  FileText,
  Globe,
  HelpCircle,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
} from 'lucide-vue-next'
import StatusBadge, { type BadgeVariant } from '~/components/ui/StatusBadge.vue'

type SourceType = 'faq' | 'document' | 'url'
type KnowledgeStatus = 'draft' | 'active' | 'archived'

interface KnowledgeItem {
  id: string
  tenant_id?: string
  title: string
  source_type: SourceType
  status: KnowledgeStatus
  chunk_count?: number
  content: string
  created_at?: string
  updated_at?: string
}

const { apiFetch } = useApi()

const items = ref<KnowledgeItem[]>([])
const loading = ref(true)
const usingFallback = ref(false)
const searchQuery = ref('')
const selectedType = ref<'all' | SourceType>('all')

const showModal = ref(false)
const editingId = ref<string | null>(null)
const submitting = ref(false)
const formError = ref('')

const formItem = reactive<{
  title: string
  source_type: SourceType
  status: KnowledgeStatus
  content: string
}>({
  title: '',
  source_type: 'faq',
  status: 'active',
  content: '',
})

const fallbackItems: KnowledgeItem[] = [
  {
    id: 'kb-1',
    title: 'Clinic Hours & Emergency After-Hours Policy',
    source_type: 'faq',
    status: 'active',
    chunk_count: 4,
    content:
      'Our main clinic is open Monday to Friday 8:30 AM – 6:00 PM and Saturday 9:00 AM – 1:00 PM. For urgent after-hours dental pain or swelling, patients should call our on-call triage line or visit the nearest urgent care.',
    updated_at: '2026-12-15T10:30:00Z',
  },
  {
    id: 'kb-2',
    title: '24-Hour Cancellation & Rescheduling Policy',
    source_type: 'document',
    status: 'active',
    chunk_count: 6,
    content:
      'Appointments may be rescheduled or cancelled free of charge with at least 24 hours notice. Late cancellations or missed appointments may incur a $50 fee.',
    updated_at: '2026-12-14T15:00:00Z',
  },
  {
    id: 'kb-3',
    title: 'Accepted Insurance Providers & Direct Billing',
    source_type: 'url',
    status: 'draft',
    chunk_count: 3,
    content:
      'https://example-clinic.com/insurance — We accept most major PPO plans including Delta Dental, Cigna, MetLife, and Aetna. Direct billing is available at reception.',
    updated_at: '2026-12-16T08:15:00Z',
  },
]

async function fetchKnowledge() {
  loading.value = true
  usingFallback.value = false
  try {
    const res = await apiFetch<KnowledgeItem[] | { items: KnowledgeItem[] }>('/knowledge')
    items.value = Array.isArray(res) ? res : res.items ?? []
  } catch {
    usingFallback.value = true
    if (items.value.length === 0) {
      items.value = [...fallbackItems]
    }
  } finally {
    loading.value = false
  }
}

onMounted(fetchKnowledge)

const filteredItems = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return items.value.filter((item) => {
    const matchesType = selectedType.value === 'all' || item.source_type === selectedType.value
    const matchesQuery =
      !q ||
      item.title.toLowerCase().includes(q) ||
      item.content.toLowerCase().includes(q)
    return matchesType && matchesQuery
  })
})

function statusBadgeVariant(status: KnowledgeStatus): BadgeVariant {
  if (status === 'active') return 'confirmed'
  if (status === 'draft') return 'pending-sync'
  return 'sync-failed'
}

function statusLabel(status: KnowledgeStatus): string {
  if (status === 'active') return 'Active'
  if (status === 'draft') return 'Draft'
  return 'Archived'
}

function sourceTypeLabel(type: SourceType): string {
  if (type === 'faq') return 'FAQ'
  if (type === 'document') return 'Document'
  return 'URL'
}

function sourceTypeClasses(type: SourceType): string {
  if (type === 'faq') return 'bg-indigo-50 text-indigo-700 ring-indigo-600/20'
  if (type === 'document') return 'bg-sky-50 text-sky-700 ring-sky-600/20'
  return 'bg-purple-50 text-purple-700 ring-purple-600/20'
}

async function handleDocumentUpload(event: Event) {
  const input = event.target as HTMLInputElement | null
  const file = input?.files?.[0]
  if (!file) return
  formError.value = null
  const lower = file.name.toLowerCase()
  if (lower.endsWith('.pdf') || lower.endsWith('.docx') || file.type === 'application/pdf') {
    saving.value = true
    try {
      const formData = new FormData()
      formData.append('file', file)
      if (formItem.title.trim()) formData.append('title', formItem.title.trim())
      formData.append('status', formItem.status)
      const created = await apiFetch<KnowledgeItem>('/knowledge/upload', {
        method: 'POST',
        body: formData,
      })
      items.value.unshift(created)
      showAddModal.value = false
    } catch (err: unknown) {
      const apiMsg = (err as { data?: { error?: { message?: string } } })?.data?.error?.message
      formError.value = apiMsg || (err instanceof Error ? err.message : 'Failed to upload document.')
    } finally {
      saving.value = false
      input.value = ''
    }
    return
  }
  if (!formItem.title.trim()) {
    formItem.title = file.name.replace(/\.[^/.]+$/, '')
  }
  formItem.content = (await file.text()).replace(/\0/g, '')
}

function openAddModal() {
  editingId.value = null
  formError.value = ''
  formItem.title = ''
  formItem.source_type = 'faq'
  formItem.status = 'active'
  formItem.content = ''
  showModal.value = true
}

function openEditModal(item: KnowledgeItem) {
  editingId.value = item.id
  formError.value = ''
  formItem.title = item.title
  formItem.source_type = item.source_type
  formItem.status = item.status
  formItem.content = item.content
  showModal.value = true
}

async function saveKnowledgeItem() {
  if (!formItem.title.trim() || !formItem.content.trim()) {
    formError.value = 'Please provide both a title and content.'
    return
  }

  submitting.value = true
  formError.value = ''

  const payload = {
    title: formItem.title.trim(),
    source_type: formItem.source_type,
    status: formItem.status,
    content: formItem.content.trim(),
  }

  try {
    if (editingId.value) {
      const updated = await apiFetch<KnowledgeItem>(`/knowledge/${editingId.value}`, {
        method: 'PATCH',
        body: payload,
      })
      const idx = items.value.findIndex((i) => i.id === editingId.value)
      if (idx !== -1) {
        items.value[idx] = updated
      }
    } else {
      const created = await apiFetch<KnowledgeItem>('/knowledge', {
        method: 'POST',
        body: payload,
      })
      items.value.unshift(created)
    }
    showModal.value = false
  } catch {
    // Graceful local fallback when backend is offline
    usingFallback.value = true
    const estimatedChunks = Math.max(1, Math.ceil(payload.content.length / 280))
    if (editingId.value) {
      const idx = items.value.findIndex((i) => i.id === editingId.value)
      if (idx !== -1) {
        items.value[idx] = {
          ...items.value[idx],
          ...payload,
          chunk_count: estimatedChunks,
          updated_at: new Date().toISOString(),
        }
      }
    } else {
      items.value.unshift({
        id: `local-${Date.now()}`,
        title: payload.title,
        source_type: payload.source_type,
        status: payload.status,
        chunk_count: estimatedChunks,
        content: payload.content,
        updated_at: new Date().toISOString(),
      })
    }
    showModal.value = false
  } finally {
    submitting.value = false
  }
}

async function deleteKnowledgeItem(id: string) {
  const previous = [...items.value]
  items.value = items.value.filter((item) => item.id !== id)

  try {
    await apiFetch(`/knowledge/${id}`, { method: 'DELETE' })
  } catch {
    // Keep optimistic removal in offline fallback mode
    usingFallback.value = true
    if (previous.length === items.value.length) {
      items.value = previous
    }
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">Knowledge Base</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Manage FAQs, clinic policies, and approved documents used by your AI receptionist.
        </p>
      </div>
      <button type="button" class="btn-primary" @click="openAddModal">
        <Plus class="h-4 w-4" aria-hidden="true" />
        Add Knowledge Item
      </button>
    </div>

    <div
      v-if="usingFallback"
      class="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800"
      role="status"
    >
      Backend API unreachable — displaying local preview data. Changes are saved in-memory for this session.
    </div>

    <!-- Filters -->
    <div class="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
      <div class="relative flex-1">
        <Search
          class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
          aria-hidden="true"
        />
        <input
          v-model="searchQuery"
          type="search"
          placeholder="Search knowledge items by title or content..."
          aria-label="Search knowledge items"
          class="input-field pl-9"
        />
      </div>

      <div class="flex items-center gap-2">
        <label for="source-type-filter" class="sr-only">Filter by source type</label>
        <select
          id="source-type-filter"
          v-model="selectedType"
          class="input-field w-full sm:w-40"
        >
          <option value="all">All Sources</option>
          <option value="faq">FAQ</option>
          <option value="document">Document</option>
          <option value="url">URL</option>
        </select>
      </div>
    </div>

    <!-- Knowledge List -->
    <div v-if="loading" class="card p-8 text-center text-sm text-ink-muted">
      Loading knowledge base items...
    </div>

    <div
      v-else-if="filteredItems.length === 0"
      class="card flex flex-col items-center justify-center p-10 text-center"
    >
      <BookOpen class="h-8 w-8 text-ink-muted" aria-hidden="true" />
      <p class="mt-3 text-sm font-medium text-ink">
        {{ items.length === 0 ? 'No knowledge items found' : 'No matching knowledge items' }}
      </p>
      <p class="mt-1 text-xs text-ink-muted">
        {{
          items.length === 0
            ? 'Add an FAQ, policy document, or URL so your AI receptionist can cite accurate answers.'
            : 'Try adjusting your search query or source type filter.'
        }}
      </p>
      <button
        v-if="items.length === 0"
        type="button"
        class="btn-secondary mt-4"
        @click="openAddModal"
      >
        <Plus class="h-4 w-4" aria-hidden="true" />
        Add Knowledge Item
      </button>
      <button
        v-else
        type="button"
        class="btn-secondary mt-4"
        @click="searchQuery = ''; selectedType = 'all'"
      >
        Clear filters
      </button>
    </div>

    <div v-else class="grid grid-cols-1 gap-4">
      <article
        v-for="item in filteredItems"
        :key="item.id"
        class="card flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-start"
      >
        <div class="min-w-0 flex-1 space-y-2">
          <div class="flex flex-wrap items-center gap-2">
            <h2 class="text-sm font-semibold text-ink">{{ item.title }}</h2>
            <span
              class="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset"
              :class="sourceTypeClasses(item.source_type)"
            >
              <HelpCircle v-if="item.source_type === 'faq'" class="h-3 w-3" aria-hidden="true" />
              <FileText
                v-else-if="item.source_type === 'document'"
                class="h-3 w-3"
                aria-hidden="true"
              />
              <Globe v-else class="h-3 w-3" aria-hidden="true" />
              {{ sourceTypeLabel(item.source_type) }}
            </span>
            <StatusBadge
              :variant="statusBadgeVariant(item.status)"
              :label="statusLabel(item.status)"
              dot
            />
          </div>

          <p class="line-clamp-2 text-xs leading-relaxed text-ink-muted">
            {{ item.content }}
          </p>

          <div
            v-if="typeof item.chunk_count === 'number'"
            class="flex items-center gap-4 text-xs text-ink-muted"
          >
            <span>{{ item.chunk_count }} {{ item.chunk_count === 1 ? 'chunk' : 'chunks' }}</span>
          </div>
        </div>

        <div class="flex shrink-0 items-center gap-2">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-slate-50"
            :aria-label="`Edit ${item.title}`"
            @click="openEditModal(item)"
          >
            <Pencil class="h-3.5 w-3.5" aria-hidden="true" />
            Edit
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-red-600 transition hover:bg-red-50"
            :aria-label="`Delete ${item.title}`"
            @click="deleteKnowledgeItem(item.id)"
          >
            <Trash2 class="h-3.5 w-3.5" aria-hidden="true" />
            Delete
          </button>
        </div>
      </article>
    </div>

    <!-- Add / Edit Knowledge Item Modal -->
    <div
      v-if="showModal"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="knowledge-modal-title"
      @keydown.escape="showModal = false"
    >
      <div class="card w-full max-w-lg p-6 shadow-xl">
        <div class="flex items-center justify-between border-b border-slate-200 pb-3">
          <h2 id="knowledge-modal-title" class="text-base font-semibold text-ink">
            {{ editingId ? 'Edit Knowledge Item' : 'Add Knowledge Item' }}
          </h2>
          <button
            type="button"
            class="rounded-lg p-1 text-ink-muted hover:bg-slate-100 hover:text-ink"
            aria-label="Close modal"
            @click="showModal = false"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form class="mt-4 space-y-4" @submit.prevent="saveKnowledgeItem">
          <div
            v-if="formError"
            class="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700"
            role="alert"
          >
            {{ formError }}
          </div>

          <div>
            <label for="kb-title" class="mb-1 block text-xs font-medium text-ink">Title</label>
            <input
              id="kb-title"
              v-model="formItem.title"
              type="text"
              required
              placeholder="e.g. Parking & Accessibility Info"
              class="input-field"
            />
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label for="kb-source-type" class="mb-1 block text-xs font-medium text-ink">
                Source Type
              </label>
              <select id="kb-source-type" v-model="formItem.source_type" class="input-field">
                <option value="faq">FAQ</option>
                <option value="document">Document</option>
                <option value="url">URL</option>
              </select>
            </div>

            <div>
              <label for="kb-status" class="mb-1 block text-xs font-medium text-ink">
                Status
              </label>
              <select id="kb-status" v-model="formItem.status" class="input-field">
                <option value="active">Active</option>
                <option value="draft">Draft</option>
                <option value="archived">Archived</option>
              </select>
            </div>
          </div>

          <div v-if="formItem.source_type === 'document'">
            <label for="kb-file-upload" class="mb-1 block text-xs font-medium text-ink">
              Upload Document (.pdf, .docx, .txt, .md, .csv, .json)
            </label>
            <input
              id="kb-file-upload"
              type="file"
              accept=".pdf,.docx,.txt,.md,.csv,.json,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain,text/markdown,text/csv,application/json"
              class="block w-full rounded-lg border border-border bg-surface px-3 py-2 text-xs text-ink file:mr-3 file:rounded-md file:border-0 file:bg-accent/10 file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-accent hover:file:bg-accent/20"
              @change="handleDocumentUpload"
            />
          </div>

          <div>
            <label for="kb-content" class="mb-1 block text-xs font-medium text-ink">
              Content / URL
            </label>
            <textarea
              id="kb-content"
              v-model="formItem.content"
              rows="5"
              required
              placeholder="Paste the FAQ answer, policy text, or source URL..."
              class="input-field"
            />
          </div>

          <div class="flex items-center justify-end gap-2 pt-2">
            <button type="button" class="btn-secondary" @click="showModal = false">
              Cancel
            </button>
            <button type="submit" class="btn-primary" :disabled="submitting">
              {{ submitting ? 'Saving...' : editingId ? 'Save Changes' : 'Add Item' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
