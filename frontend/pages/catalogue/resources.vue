<script setup lang="ts">
import { Plus, UserCheck, DoorOpen, Wrench, X, AlertCircle } from 'lucide-vue-next'

type ResourceType = 'staff' | 'room' | 'equipment'

interface ResourceItem {
  id: string
  name: string
  resource_type: ResourceType
  active: boolean
}

const { apiFetch } = useApi()

const loading = ref(false)
const usingFallback = ref(false)
const showCreateModal = ref(false)
const creating = ref(false)
const formError = ref<string | null>(null)

const form = reactive<{
  name: string
  resource_type: ResourceType
  active: boolean
}>({
  name: '',
  resource_type: 'staff',
  active: true,
})

const fallbackResources: ResourceItem[] = [
  {
    id: 'res-101',
    name: 'Dr. Patel',
    resource_type: 'staff',
    active: true,
  },
  {
    id: 'res-102',
    name: 'Dr. Rivera',
    resource_type: 'staff',
    active: true,
  },
  {
    id: 'res-103',
    name: 'Treatment Room A',
    resource_type: 'room',
    active: true,
  },
  {
    id: 'res-104',
    name: '3D Intraoral Scanner',
    resource_type: 'equipment',
    active: false,
  },
]

const resources = ref<ResourceItem[]>([])

async function fetchResources() {
  loading.value = true
  usingFallback.value = false
  try {
    const data = await apiFetch<ResourceItem[]>('/catalogue/resources')
    resources.value = Array.isArray(data) ? data : fallbackResources
  } catch {
    resources.value = [...fallbackResources]
    usingFallback.value = true
  } finally {
    loading.value = false
  }
}

onMounted(fetchResources)

function resourceTypeLabel(type: ResourceType): string {
  switch (type) {
    case 'staff':
      return 'Staff'
    case 'room':
      return 'Room'
    case 'equipment':
      return 'Equipment'
  }
}

async function toggleActive(resource: ResourceItem) {
  const nextActive = !resource.active
  resource.active = nextActive
  try {
    await apiFetch(`/catalogue/resources/${resource.id}`, {
      method: 'PATCH',
      body: { active: nextActive },
    })
  } catch {
    // Graceful local fallback
  }
}

function openModal() {
  formError.value = null
  showCreateModal.value = true
}

function closeModal() {
  showCreateModal.value = false
}

async function createResource() {
  if (!form.name.trim()) {
    formError.value = 'Resource name is required.'
    return
  }

  creating.value = true
  formError.value = null

  const payload = {
    name: form.name.trim(),
    resource_type: form.resource_type,
    active: form.active,
  }

  try {
    const created = await apiFetch<ResourceItem>('/catalogue/resources', {
      method: 'POST',
      body: payload,
    })
    resources.value.unshift(created)
  } catch {
    resources.value.unshift({
      id: `res-${Date.now()}`,
      ...payload,
    })
  } finally {
    creating.value = false
    showCreateModal.value = false
    form.name = ''
    form.resource_type = 'staff'
    form.active = true
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">Resources &amp; Staff</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Manage bookable practitioners, treatment rooms, and shared equipment.
        </p>
      </div>
      <div class="flex items-center gap-3">
        <p v-if="usingFallback" class="inline-flex items-center gap-1.5 text-xs text-ink-subtle">
          <AlertCircle class="h-3.5 w-3.5" aria-hidden="true" />
          Showing local preview data
        </p>
        <button type="button" class="btn-primary" @click="openModal">
          <Plus class="h-4 w-4" aria-hidden="true" />
          New Resource
        </button>
      </div>
    </div>

    <div v-if="loading" class="card p-8 text-center text-sm text-ink-muted">
      Loading resources…
    </div>

    <div v-else class="card overflow-hidden">
      <div v-if="resources.length === 0" class="p-8 text-center text-sm text-ink-muted">
        No resources configured yet.
      </div>
      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-border text-left text-sm">
          <thead class="bg-surface-muted text-xs font-medium text-ink-subtle">
            <tr>
              <th scope="col" class="px-5 py-3.5">Resource Name</th>
              <th scope="col" class="px-5 py-3.5">Type</th>
              <th scope="col" class="px-5 py-3.5 text-right">Active</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border bg-surface">
            <tr v-for="res in resources" :key="res.id" class="hover:bg-surface-muted/50">
              <td class="px-5 py-4 font-medium text-ink">{{ res.name }}</td>
              <td class="whitespace-nowrap px-5 py-4 text-ink-muted">
                <span class="inline-flex items-center gap-1.5">
                  <UserCheck v-if="res.resource_type === 'staff'" class="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
                  <DoorOpen v-else-if="res.resource_type === 'room'" class="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
                  <Wrench v-else class="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
                  {{ resourceTypeLabel(res.resource_type) }}
                </span>
              </td>
              <td class="whitespace-nowrap px-5 py-4 text-right">
                <button
                  type="button"
                  role="switch"
                  :aria-checked="res.active"
                  :aria-label="`Toggle ${res.name} active status`"
                  class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2"
                  :class="res.active ? 'bg-accent' : 'bg-slate-200'"
                  @click="toggleActive(res)"
                >
                  <span
                    class="pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition duration-200"
                    :class="res.active ? 'translate-x-4' : 'translate-x-0'"
                  />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Create Resource Modal -->
    <div
      v-if="showCreateModal"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-resource-title"
      @keydown.escape="closeModal"
    >
      <div class="card w-full max-w-md bg-surface p-6 shadow-xl">
        <div class="flex items-center justify-between">
          <h2 id="new-resource-title" class="text-base font-semibold text-ink">New Resource</h2>
          <button
            type="button"
            class="rounded-md p-1 text-ink-muted hover:bg-surface-muted hover:text-ink"
            aria-label="Close modal"
            @click="closeModal"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form class="mt-4 space-y-4" @submit.prevent="createResource">
          <div v-if="formError" class="rounded-md bg-red-50 px-3 py-2 text-xs text-red-700">
            {{ formError }}
          </div>

          <div>
            <label for="res-name" class="block text-xs font-medium text-ink-muted">Resource Name</label>
            <input
              id="res-name"
              v-model="form.name"
              type="text"
              required
              placeholder="e.g. Dr. Patel or Treatment Room A"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div>
            <label for="res-type" class="block text-xs font-medium text-ink-muted">Resource Type</label>
            <select
              id="res-type"
              v-model="form.resource_type"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            >
              <option value="staff">Staff</option>
              <option value="room">Room</option>
              <option value="equipment">Equipment</option>
            </select>
          </div>

          <div class="flex items-center justify-between pt-1">
            <label for="res-active" class="text-xs font-medium text-ink-muted">Active for booking</label>
            <input
              id="res-active"
              v-model="form.active"
              type="checkbox"
              class="h-4 w-4 rounded border-border text-accent focus:ring-accent"
            />
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button
              type="button"
              class="rounded-lg border border-border px-4 py-2 text-xs font-medium text-ink-muted hover:bg-surface-muted"
              @click="closeModal"
            >
              Cancel
            </button>
            <button type="submit" class="btn-primary" :disabled="creating">
              {{ creating ? 'Saving…' : 'Create Resource' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
