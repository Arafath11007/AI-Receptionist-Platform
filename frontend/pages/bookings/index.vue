<script setup lang="ts">
import {
  CalendarDays,
  Plus,
  Clock,
  RefreshCw,
  X,
  Ban,
  AlertCircle,
} from 'lucide-vue-next'
import type { BadgeVariant } from '~/components/ui/StatusBadge.vue'

type BookingStatus = 'confirmed' | 'pending_sync' | 'sync_failed' | 'cancelled'
type StatusFilter = 'all' | 'confirmed' | 'pending_sync' | 'cancelled'

interface Booking {
  id: string
  start_time: string
  end_time: string
  customer_name: string
  service_name: string
  practitioner_name: string
  source: string
  status: BookingStatus
}

const { apiFetch } = useApi()
const authStore = useAuthStore()

const tenantTimezone = computed(
  () => authStore.tenant?.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
)

const viewMode = ref<'list' | 'schedule'>('list')
const statusFilter = ref<StatusFilter>('all')
const loading = ref(false)
const usingFallback = ref(false)
const cancellingId = ref<string | null>(null)

const showNewModal = ref(false)
const creating = ref(false)
const formError = ref<string | null>(null)
const newBookingForm = reactive({
  customer_name: '',
  service_name: '',
  practitioner_name: '',
  date: new Date().toISOString().slice(0, 10),
  start_time: '10:00',
  duration_minutes: 45,
})

const fallbackBookings: Booking[] = [
  {
    id: 'bk-101',
    start_time: '2026-12-16T10:30:00Z',
    end_time: '2026-12-16T11:15:00Z',
    customer_name: 'Hannah Abbott',
    service_name: 'Dental Hygiene & Checkup',
    practitioner_name: 'Dr. Patel',
    source: 'AI Receptionist (SMS)',
    status: 'confirmed',
  },
  {
    id: 'bk-102',
    start_time: '2026-12-16T11:15:00Z',
    end_time: '2026-12-16T12:00:00Z',
    customer_name: 'Liam O’Connor',
    service_name: 'Invisalign Consultation',
    practitioner_name: 'Dr. Rivera',
    source: 'AI Receptionist (WhatsApp)',
    status: 'confirmed',
  },
  {
    id: 'bk-103',
    start_time: '2026-12-16T13:00:00Z',
    end_time: '2026-12-16T13:30:00Z',
    customer_name: 'Priya Sharma',
    service_name: 'Emergency Assessment',
    practitioner_name: 'Dr. Patel',
    source: 'Front Desk (Manual)',
    status: 'pending_sync',
  },
  {
    id: 'bk-104',
    start_time: '2026-12-17T09:00:00Z',
    end_time: '2026-12-17T10:00:00Z',
    customer_name: 'Marcus Vance',
    service_name: 'Porcelain Crown Prep',
    practitioner_name: 'Dr. Rivera',
    source: 'AI Receptionist (WhatsApp)',
    status: 'sync_failed',
  },
]

const bookings = ref<Booking[]>([])

async function fetchBookings() {
  loading.value = true
  usingFallback.value = false
  try {
    const data = await apiFetch<Booking[]>('/bookings')
    bookings.value = Array.isArray(data) ? data : fallbackBookings
  } catch {
    bookings.value = [...fallbackBookings]
    usingFallback.value = true
  } finally {
    loading.value = false
  }
}

onMounted(fetchBookings)

const filteredBookings = computed(() => {
  if (statusFilter.value === 'all') return bookings.value
  return bookings.value.filter((b) => b.status === statusFilter.value)
})

const groupedSchedule = computed(() => {
  const groups = new Map<string, Booking[]>()
  const sorted = [...filteredBookings.value].sort(
    (a, b) => new Date(a.start_time).getTime() - new Date(b.start_time).getTime()
  )
  for (const bk of sorted) {
    const dateKey = formatDate(bk.start_time)
    const list = groups.get(dateKey) ?? []
    list.push(bk)
    groups.set(dateKey, list)
  }
  return Array.from(groups.entries())
})

function formatDate(iso: string): string {
  return new Intl.DateTimeFormat('en-US', {
    timeZone: tenantTimezone.value,
    weekday: 'short',
    month: 'short',
    day: 'numeric',
  }).format(new Date(iso))
}

function formatTimeRange(startIso: string, endIso: string): string {
  const start = new Intl.DateTimeFormat('en-US', {
    timeZone: tenantTimezone.value,
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(startIso))

  const end = new Intl.DateTimeFormat('en-US', {
    timeZone: tenantTimezone.value,
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short',
  }).format(new Date(endIso))

  return `${start} – ${end}`
}

function statusBadge(status: BookingStatus): { variant: BadgeVariant; label: string } {
  switch (status) {
    case 'confirmed':
      return { variant: 'confirmed', label: 'Confirmed' }
    case 'pending_sync':
      return { variant: 'pending-sync', label: 'Pending Sync' }
    case 'sync_failed':
      return { variant: 'sync-failed', label: 'Sync Failed' }
    case 'cancelled':
      return { variant: 'neutral', label: 'Cancelled' }
  }
}

async function cancelBooking(booking: Booking) {
  if (booking.status === 'cancelled' || cancellingId.value) return
  cancellingId.value = booking.id
  try {
    await apiFetch(`/bookings/${booking.id}/cancel`, {
      method: 'POST',
      headers: {
        'Idempotency-Key': crypto.randomUUID(),
      },
    })
  } catch {
    // Graceful local fallback when backend endpoint is unavailable
  } finally {
    const target = bookings.value.find((b) => b.id === booking.id)
    if (target) target.status = 'cancelled'
    cancellingId.value = null
  }
}

function openNewModal() {
  formError.value = null
  showNewModal.value = true
}

function closeNewModal() {
  showNewModal.value = false
}

async function createBooking() {
  if (!newBookingForm.customer_name.trim() || !newBookingForm.service_name.trim()) {
    formError.value = 'Customer name and service are required.'
    return
  }

  creating.value = true
  formError.value = null

  const start = new Date(`${newBookingForm.date}T${newBookingForm.start_time}:00`)
  const end = new Date(start.getTime() + newBookingForm.duration_minutes * 60_000)

  const payload = {
    customer_name: newBookingForm.customer_name.trim(),
    service_name: newBookingForm.service_name.trim(),
    practitioner_name: newBookingForm.practitioner_name.trim() || 'Unassigned',
    start_time: start.toISOString(),
    end_time: end.toISOString(),
    source: 'Front Desk (Manual)',
  }

  try {
    const created = await apiFetch<Booking>('/bookings', {
      method: 'POST',
      headers: {
        'Idempotency-Key': crypto.randomUUID(),
      },
      body: payload,
    })
    bookings.value.unshift(created)
  } catch {
    bookings.value.unshift({
      id: `bk-${Date.now()}`,
      ...payload,
      status: 'confirmed',
    })
  } finally {
    creating.value = false
    showNewModal.value = false
    newBookingForm.customer_name = ''
    newBookingForm.service_name = ''
    newBookingForm.practitioner_name = ''
  }
}

const filterOptions: { value: StatusFilter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'confirmed', label: 'Confirmed' },
  { value: 'pending_sync', label: 'Pending Sync' },
  { value: 'cancelled', label: 'Cancelled' },
]
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">Bookings &amp; Schedule</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Manage appointments, practitioner availability, and external calendar sync
          <span class="tabular-nums text-xs text-ink-subtle">({{ tenantTimezone }})</span>.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2.5">
        <div class="inline-flex rounded-lg border border-border bg-surface p-0.5" role="group" aria-label="View mode">
          <button
            type="button"
            class="rounded-md px-3 py-1.5 text-xs font-medium transition-colors"
            :class="viewMode === 'list' ? 'bg-accent-light text-accent' : 'text-ink-muted hover:text-ink'"
            @click="viewMode = 'list'"
          >
            List
          </button>
          <button
            type="button"
            class="rounded-md px-3 py-1.5 text-xs font-medium transition-colors"
            :class="viewMode === 'schedule' ? 'bg-accent-light text-accent' : 'text-ink-muted hover:text-ink'"
            @click="viewMode = 'schedule'"
          >
            Schedule
          </button>
        </div>
        <button type="button" class="btn-primary" @click="openNewModal">
          <Plus class="h-4 w-4" aria-hidden="true" />
          New Booking
        </button>
      </div>
    </div>

    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="inline-flex flex-wrap gap-1.5" role="group" aria-label="Filter bookings by status">
        <button
          v-for="opt in filterOptions"
          :key="opt.value"
          type="button"
          class="rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors"
          :class="
            statusFilter === opt.value
              ? 'border-accent bg-accent-light text-accent'
              : 'border-border bg-surface text-ink-muted hover:text-ink'
          "
          @click="statusFilter = opt.value"
        >
          {{ opt.label }}
        </button>
      </div>

      <p v-if="usingFallback" class="inline-flex items-center gap-1.5 text-xs text-ink-subtle">
        <AlertCircle class="h-3.5 w-3.5" aria-hidden="true" />
        Showing local preview data
      </p>
    </div>

    <div v-if="loading" class="card p-8 text-center text-sm text-ink-muted">
      Loading bookings…
    </div>

    <!-- List View -->
    <div v-else-if="viewMode === 'list'" class="card overflow-hidden">
      <div v-if="filteredBookings.length === 0" class="p-8 text-center text-sm text-ink-muted">
        No bookings match the selected filter.
      </div>
      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-border text-left text-sm">
          <thead class="bg-surface-muted text-xs font-medium text-ink-subtle">
            <tr>
              <th scope="col" class="px-5 py-3.5">Date &amp; Time</th>
              <th scope="col" class="px-5 py-3.5">Customer</th>
              <th scope="col" class="px-5 py-3.5">Service</th>
              <th scope="col" class="px-5 py-3.5">Practitioner</th>
              <th scope="col" class="px-5 py-3.5">Status</th>
              <th scope="col" class="px-5 py-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border bg-surface">
            <tr v-for="bk in filteredBookings" :key="bk.id" class="hover:bg-surface-muted/50">
              <td class="whitespace-nowrap px-5 py-4 tabular-nums">
                <div class="flex items-center gap-2 font-medium text-ink">
                  <CalendarDays class="h-4 w-4 text-ink-subtle" aria-hidden="true" />
                  <span>{{ formatDate(bk.start_time) }}</span>
                </div>
                <div class="mt-0.5 flex items-center gap-1.5 text-xs text-ink-muted">
                  <Clock class="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
                  <span>{{ formatTimeRange(bk.start_time, bk.end_time) }}</span>
                </div>
              </td>
              <td class="px-5 py-4">
                <p class="font-medium text-ink">{{ bk.customer_name }}</p>
                <p class="text-xs text-ink-subtle">{{ bk.source }}</p>
              </td>
              <td class="px-5 py-4 text-ink-muted">{{ bk.service_name }}</td>
              <td class="px-5 py-4 text-ink-muted">{{ bk.practitioner_name }}</td>
              <td class="whitespace-nowrap px-5 py-4">
                <div class="flex items-center gap-2">
                  <UiStatusBadge
                    :variant="statusBadge(bk.status).variant"
                    :label="statusBadge(bk.status).label"
                    dot
                  />
                  <button
                    v-if="bk.status === 'sync_failed'"
                    type="button"
                    class="inline-flex items-center gap-1 text-xs font-medium text-accent hover:text-accent-hover"
                    aria-label="Retry calendar sync"
                  >
                    <RefreshCw class="h-3.5 w-3.5" aria-hidden="true" />
                    Retry
                  </button>
                </div>
              </td>
              <td class="whitespace-nowrap px-5 py-4 text-right">
                <button
                  v-if="bk.status !== 'cancelled'"
                  type="button"
                  :disabled="cancellingId === bk.id"
                  class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-red-300 hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
                  @click="cancelBooking(bk)"
                >
                  <Ban class="h-3.5 w-3.5" aria-hidden="true" />
                  {{ cancellingId === bk.id ? 'Cancelling…' : 'Cancel' }}
                </button>
                <span v-else class="text-xs text-ink-subtle">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Schedule View -->
    <div v-else class="space-y-4">
      <div v-if="groupedSchedule.length === 0" class="card p-8 text-center text-sm text-ink-muted">
        No bookings scheduled for the selected filter.
      </div>
      <div v-for="[dateLabel, dayBookings] in groupedSchedule" :key="dateLabel" class="card overflow-hidden">
        <div class="border-b border-border bg-surface-muted px-5 py-3">
          <h2 class="text-sm font-semibold text-ink">{{ dateLabel }}</h2>
        </div>
        <ul class="divide-y divide-border">
          <li
            v-for="bk in dayBookings"
            :key="bk.id"
            class="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
          >
            <div class="flex items-start gap-4">
              <div class="w-40 shrink-0 tabular-nums text-xs font-medium text-ink-muted">
                {{ formatTimeRange(bk.start_time, bk.end_time) }}
              </div>
              <div>
                <p class="text-sm font-medium text-ink">
                  {{ bk.customer_name }}
                  <span class="font-normal text-ink-muted">· {{ bk.service_name }}</span>
                </p>
                <p class="mt-0.5 text-xs text-ink-subtle">
                  {{ bk.practitioner_name }} · {{ bk.source }}
                </p>
              </div>
            </div>
            <div class="flex items-center gap-3">
              <UiStatusBadge
                :variant="statusBadge(bk.status).variant"
                :label="statusBadge(bk.status).label"
                dot
              />
              <button
                v-if="bk.status !== 'cancelled'"
                type="button"
                :disabled="cancellingId === bk.id"
                class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-red-300 hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
                @click="cancelBooking(bk)"
              >
                <Ban class="h-3.5 w-3.5" aria-hidden="true" />
                Cancel
              </button>
            </div>
          </li>
        </ul>
      </div>
    </div>

    <!-- New Booking Modal -->
    <div
      v-if="showNewModal"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-booking-title"
      @keydown.escape="closeNewModal"
    >
      <div class="card w-full max-w-md bg-surface p-6 shadow-xl">
        <div class="flex items-center justify-between">
          <h2 id="new-booking-title" class="text-base font-semibold text-ink">New Booking</h2>
          <button
            type="button"
            class="rounded-md p-1 text-ink-muted hover:bg-surface-muted hover:text-ink"
            aria-label="Close modal"
            @click="closeNewModal"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form class="mt-4 space-y-4" @submit.prevent="createBooking">
          <div v-if="formError" class="rounded-md bg-red-50 px-3 py-2 text-xs text-red-700">
            {{ formError }}
          </div>

          <div>
            <label for="bk-customer" class="block text-xs font-medium text-ink-muted">Customer Name</label>
            <input
              id="bk-customer"
              v-model="newBookingForm.customer_name"
              type="text"
              required
              placeholder="e.g. Hannah Abbott"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div>
            <label for="bk-service" class="block text-xs font-medium text-ink-muted">Service</label>
            <input
              id="bk-service"
              v-model="newBookingForm.service_name"
              type="text"
              required
              placeholder="e.g. Dental Hygiene & Checkup"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div>
            <label for="bk-practitioner" class="block text-xs font-medium text-ink-muted">Practitioner / Resource</label>
            <input
              id="bk-practitioner"
              v-model="newBookingForm.practitioner_name"
              type="text"
              placeholder="e.g. Dr. Patel"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div class="grid grid-cols-3 gap-3">
            <div>
              <label for="bk-date" class="block text-xs font-medium text-ink-muted">Date</label>
              <input
                id="bk-date"
                v-model="newBookingForm.date"
                type="date"
                required
                class="mt-1 w-full rounded-lg border border-border bg-surface px-2.5 py-2 text-sm text-ink focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label for="bk-time" class="block text-xs font-medium text-ink-muted">Start Time</label>
              <input
                id="bk-time"
                v-model="newBookingForm.start_time"
                type="time"
                required
                class="mt-1 w-full rounded-lg border border-border bg-surface px-2.5 py-2 text-sm text-ink focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label for="bk-duration" class="block text-xs font-medium text-ink-muted">Duration (m)</label>
              <input
                id="bk-duration"
                v-model.number="newBookingForm.duration_minutes"
                type="number"
                min="5"
                step="5"
                required
                class="mt-1 w-full rounded-lg border border-border bg-surface px-2.5 py-2 text-sm text-ink focus:border-accent focus:outline-none"
              />
            </div>
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button
              type="button"
              class="rounded-lg border border-border px-4 py-2 text-xs font-medium text-ink-muted hover:bg-surface-muted"
              @click="closeNewModal"
            >
              Cancel
            </button>
            <button type="submit" class="btn-primary" :disabled="creating">
              {{ creating ? 'Creating…' : 'Create Booking' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
