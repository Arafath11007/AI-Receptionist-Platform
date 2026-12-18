<script setup lang="ts">
import { Plus, Clock, X, AlertCircle } from 'lucide-vue-next'

interface ServiceItem {
  id: string
  name: string
  duration_minutes: number
  price: number | null
  active: boolean
}

const { apiFetch } = useApi()

const loading = ref(false)
const usingFallback = ref(false)
const showCreateModal = ref(false)
const creating = ref(false)
const formError = ref<string | null>(null)

const form = reactive({
  name: '',
  duration_minutes: 30,
  price: 0,
  active: true,
})

const fallbackServices: ServiceItem[] = [
  {
    id: 'srv-101',
    name: 'Dental Hygiene & Checkup',
    duration_minutes: 45,
    price: 120,
    active: true,
  },
  {
    id: 'srv-102',
    name: 'Invisalign Consultation',
    duration_minutes: 45,
    price: 0,
    active: true,
  },
  {
    id: 'srv-103',
    name: 'Emergency Assessment',
    duration_minutes: 30,
    price: 95,
    active: true,
  },
  {
    id: 'srv-104',
    name: 'Porcelain Crown Prep',
    duration_minutes: 60,
    price: 850,
    active: false,
  },
]

const services = ref<ServiceItem[]>([])

async function fetchServices() {
  loading.value = true
  usingFallback.value = false
  try {
    const data = await apiFetch<ServiceItem[]>('/catalogue/services')
    services.value = Array.isArray(data) ? data : fallbackServices
  } catch {
    services.value = [...fallbackServices]
    usingFallback.value = true
  } finally {
    loading.value = false
  }
}

onMounted(fetchServices)

function formatPrice(price: number | null): string {
  if (price === null || price === 0) return 'Free / Consultation'
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(price)
}

async function toggleActive(service: ServiceItem) {
  const nextActive = !(service.is_active ?? service.active)
  service.is_active = nextActive
  service.active = nextActive
  try {
    await apiFetch(`/catalogue/services/${service.id}`, {
      method: 'PATCH',
      body: { active: nextActive },
    })
  } catch {
    usingFallback.value = true
  }
}

function openModal() {
  formError.value = null
  showCreateModal.value = true
}

function closeModal() {
  showCreateModal.value = false
}

async function createService() {
  if (!form.name.trim()) {
    formError.value = 'Service name is required.'
    return
  }

  creating.value = true
  formError.value = null

  const payload = {
    name: form.name.trim(),
    duration_minutes: Number(form.duration_minutes) || 30,
    price: Number(form.price) || 0,
    active: form.active,
  }

  try {
    const created = await apiFetch<ServiceItem>('/catalogue/services', {
      method: 'POST',
      body: payload,
    })
    services.value.unshift(created)
  } catch {
    services.value.unshift({
      id: `srv-${Date.now()}`,
      ...payload,
    })
  } finally {
    creating.value = false
    showCreateModal.value = false
    form.name = ''
    form.duration_minutes = 30
    form.price = 0
    form.active = true
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">Services Catalogue</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Configure bookable services, appointment durations, and pricing.
        </p>
      </div>
      <div class="flex items-center gap-3">
        <p v-if="usingFallback" class="inline-flex items-center gap-1.5 text-xs text-ink-subtle">
          <AlertCircle class="h-3.5 w-3.5" aria-hidden="true" />
          Showing local preview data
        </p>
        <button type="button" class="btn-primary" @click="openModal">
          <Plus class="h-4 w-4" aria-hidden="true" />
          New Service
        </button>
      </div>
    </div>

    <div v-if="loading" class="card p-8 text-center text-sm text-ink-muted">
      Loading services…
    </div>

    <div v-else class="card overflow-hidden">
      <div v-if="services.length === 0" class="flex flex-col items-center justify-center p-10 text-center">
        <Clock class="h-8 w-8 text-ink-muted" aria-hidden="true" />
        <p class="mt-3 text-sm font-medium text-ink">No services configured yet</p>
        <p class="mt-1 text-xs text-ink-muted">
          Add bookable services with durations and pricing for your AI receptionist.
        </p>
        <button type="button" class="btn-secondary mt-4" @click="openModal">
          <Plus class="h-4 w-4" aria-hidden="true" />
          New Service
        </button>
      </div>
      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-border text-left text-sm">
          <thead class="bg-surface-muted text-xs font-medium text-ink-subtle">
            <tr>
              <th scope="col" class="px-5 py-3.5">Service Name</th>
              <th scope="col" class="px-5 py-3.5">Duration</th>
              <th scope="col" class="px-5 py-3.5">Price</th>
              <th scope="col" class="px-5 py-3.5 text-right">Active</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border bg-surface">
            <tr v-for="srv in services" :key="srv.id" class="hover:bg-surface-muted/50">
              <td class="px-5 py-4 font-medium text-ink">{{ srv.name }}</td>
              <td class="whitespace-nowrap px-5 py-4 tabular-nums text-ink-muted">
                <span class="inline-flex items-center gap-1.5">
                  <Clock class="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
                  {{ srv.duration_minutes }} min
                </span>
              </td>
              <td class="whitespace-nowrap px-5 py-4 tabular-nums text-ink-muted">
                {{ formatPrice(srv.price) }}
              </td>
              <td class="whitespace-nowrap px-5 py-4 text-right">
                <button
                  type="button"
                  role="switch"
                  :aria-checked="srv.is_active ?? srv.active"
                  :aria-label="`Toggle ${srv.name} active status`"
                  class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2"
                  :class="(srv.is_active ?? srv.active) ? 'bg-accent' : 'bg-slate-200'"
                  @click="toggleActive(srv)"
                >
                  <span
                    class="pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition duration-200"
                    :class="(srv.is_active ?? srv.active) ? 'translate-x-4' : 'translate-x-0'"
                  />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Create Service Modal -->
    <div
      v-if="showCreateModal"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-service-title"
      @keydown.escape="closeModal"
    >
      <div class="card w-full max-w-md bg-surface p-6 shadow-xl">
        <div class="flex items-center justify-between">
          <h2 id="new-service-title" class="text-base font-semibold text-ink">New Service</h2>
          <button
            type="button"
            class="rounded-md p-1 text-ink-muted hover:bg-surface-muted hover:text-ink"
            aria-label="Close modal"
            @click="closeModal"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form class="mt-4 space-y-4" @submit.prevent="createService">
          <div v-if="formError" class="rounded-md bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
            {{ formError }}
          </div>

          <div>
            <label for="srv-name" class="block text-xs font-medium text-ink-muted">Service Name</label>
            <input
              id="srv-name"
              v-model="form.name"
              type="text"
              required
              placeholder="e.g. Dental Hygiene & Checkup"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label for="srv-duration" class="block text-xs font-medium text-ink-muted">Duration (minutes)</label>
              <input
                id="srv-duration"
                v-model.number="form.duration_minutes"
                type="number"
                min="5"
                step="5"
                required
                class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label for="srv-price" class="block text-xs font-medium text-ink-muted">Price (USD)</label>
              <input
                id="srv-price"
                v-model.number="form.price"
                type="number"
                min="0"
                step="0.01"
                class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
              />
            </div>
          </div>

          <div class="flex items-center justify-between pt-1">
            <label for="srv-active" class="text-xs font-medium text-ink-muted">Active for booking</label>
            <input
              id="srv-active"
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
              {{ creating ? 'Saving…' : 'Create Service' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
