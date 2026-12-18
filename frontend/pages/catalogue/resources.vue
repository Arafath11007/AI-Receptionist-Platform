<script setup lang="ts">
import { Plus, UserCheck, DoorOpen, Wrench, X, AlertCircle, CalendarClock, Copy, Trash2 } from 'lucide-vue-next'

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
  const nextActive = !(resource.is_active ?? resource.active)
  resource.is_active = nextActive
  resource.active = nextActive
  try {
    await apiFetch(`/catalogue/resources/${resource.id}`, {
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
interface ScheduleDay {
  day_of_week: number
  label: string
  is_open: boolean
  start_time: string
  end_time: string
}

const WEEKDAYS: Array<{ day_of_week: number; label: string }> = [
  { day_of_week: 0, label: 'Mon' },
  { day_of_week: 1, label: 'Tue' },
  { day_of_week: 2, label: 'Wed' },
  { day_of_week: 3, label: 'Thu' },
  { day_of_week: 4, label: 'Fri' },
  { day_of_week: 5, label: 'Sat' },
  { day_of_week: 6, label: 'Sun' },
]

function createDefaultSchedule(): ScheduleDay[] {
  return WEEKDAYS.map(({ day_of_week, label }) => ({
    day_of_week,
    label,
    is_open: day_of_week < 5,
    start_time: '09:00',
    end_time: '17:00',
  }))
}

const showScheduleDrawer = ref(false)
const scheduleResource = ref<ResourceItem | null>(null)
const scheduleLoading = ref(false)
const scheduleSaving = ref(false)
const scheduleError = ref<string | null>(null)
const scheduleDays = ref<ScheduleDay[]>(createDefaultSchedule())

interface ResourceException {
  id: string
  start_at: string
  end_at: string
  is_available: boolean
  reason: string | null
}

const exceptions = ref<ResourceException[]>([])
const exceptionsLoading = ref(false)
const exceptionsError = ref<string | null>(null)
const exceptionSaving = ref(false)
const deletingExceptionId = ref<string | null>(null)
const exceptionForm = reactive({
  start_at: '',
  end_at: '',
  reason: '',
})

async function fetchExceptions(resourceId: string) {
  exceptionsLoading.value = true
  exceptionsError.value = null
  try {
    const data = await apiFetch<
      ResourceException[] | { exceptions?: ResourceException[] }
    >(`/catalogue/resources/${resourceId}/exceptions`)
    exceptions.value = Array.isArray(data)
      ? data
      : Array.isArray(data?.exceptions)
        ? data.exceptions
        : []
  } catch (err: unknown) {
    exceptions.value = []
    exceptionsError.value =
      err instanceof Error ? err.message : 'Failed to load time-off exceptions.'
  } finally {
    exceptionsLoading.value = false
  }
}

async function addException() {
  if (!scheduleResource.value) return
  if (!exceptionForm.start_at || !exceptionForm.end_at) {
    exceptionsError.value = 'Please provide both start and end date/time.'
    return
  }
  const startDate = new Date(exceptionForm.start_at)
  const endDate = new Date(exceptionForm.end_at)
  if (Number.isNaN(startDate.getTime()) || Number.isNaN(endDate.getTime()) || endDate <= startDate) {
    exceptionsError.value = 'End date/time must be after start date/time.'
    return
  }

  exceptionSaving.value = true
  exceptionsError.value = null
  try {
    await apiFetch(`/catalogue/resources/${scheduleResource.value.id}/exceptions`, {
      method: 'POST',
      body: {
        start_at: startDate.toISOString(),
        end_at: endDate.toISOString(),
        is_available: false,
        reason: exceptionForm.reason.trim() || null,
      },
    })
    exceptionForm.start_at = ''
    exceptionForm.end_at = ''
    exceptionForm.reason = ''
    await fetchExceptions(scheduleResource.value.id)
  } catch (err: unknown) {
    exceptionsError.value =
      err instanceof Error ? err.message : 'Failed to add time-off exception.'
  } finally {
    exceptionSaving.value = false
  }
}

async function deleteException(excId: string) {
  if (!scheduleResource.value) return
  deletingExceptionId.value = excId
  exceptionsError.value = null
  try {
    await apiFetch(`/catalogue/resources/${scheduleResource.value.id}/exceptions/${excId}`, {
      method: 'DELETE',
    })
    exceptions.value = exceptions.value.filter((exc) => exc.id !== excId)
  } catch (err: unknown) {
    exceptionsError.value =
      err instanceof Error ? err.message : 'Failed to delete time-off exception.'
  } finally {
    deletingExceptionId.value = null
  }
}

function formatExceptionRange(startAt: string, endAt: string): string {
  const fmt = new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
  const start = new Date(startAt)
  const end = new Date(endAt)
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return `${startAt} – ${endAt}`
  }
  return `${fmt.format(start)} – ${fmt.format(end)}`
}

async function openScheduleDrawer(resource: ResourceItem) {
  scheduleResource.value = resource
  scheduleError.value = null
  scheduleDays.value = createDefaultSchedule()
  exceptions.value = []
  exceptionsError.value = null
  exceptionForm.start_at = ''
  exceptionForm.end_at = ''
  exceptionForm.reason = ''
  showScheduleDrawer.value = true
  scheduleLoading.value = true
  void fetchExceptions(resource.id)

  try {
    const data = await apiFetch<
      | ScheduleDay[]
      | { schedules?: Partial<ScheduleDay>[]; working_hours?: Partial<ScheduleDay>[] }
    >(`/catalogue/resources/${resource.id}/schedule`)

    const rows = Array.isArray(data)
      ? data
      : Array.isArray(data?.schedules)
        ? data.schedules
        : Array.isArray(data?.working_hours)
          ? data.working_hours
          : []

    if (rows.length > 0) {
      scheduleDays.value = WEEKDAYS.map(({ day_of_week, label }) => {
        const match = rows.find((r) => r.day_of_week === day_of_week)
        return {
          day_of_week,
          label,
          is_open: match?.is_open ?? day_of_week < 5,
          start_time: match?.start_time ? match.start_time.slice(0, 5) : '09:00',
          end_time: match?.end_time ? match.end_time.slice(0, 5) : '17:00',
        }
      })
    }
  } catch {
    // Keep default schedule if endpoint is not yet populated or offline
  } finally {
    scheduleLoading.value = false
  }
}

function closeScheduleDrawer() {
  showScheduleDrawer.value = false
  scheduleResource.value = null
  scheduleError.value = null
  exceptions.value = []
  exceptionsError.value = null
}

function copyMondayToWeekdays() {
  const monday = scheduleDays.value[0]
  if (!monday) return
  for (let i = 1; i <= 4; i++) {
    const day = scheduleDays.value[i]
    if (day) {
      day.is_open = monday.is_open
      day.start_time = monday.start_time
      day.end_time = monday.end_time
    }
  }
}

async function saveSchedule() {
  if (!scheduleResource.value) return
  scheduleSaving.value = true
  scheduleError.value = null

  const payload = scheduleDays.value.map((d) => ({
    day_of_week: d.day_of_week,
    is_open: d.is_open,
    start_time: d.start_time,
    end_time: d.end_time,
  }))

  try {
    await apiFetch(`/catalogue/resources/${scheduleResource.value.id}/schedule`, {
      method: 'PUT',
      body: { schedules: payload },
    })
    closeScheduleDrawer()
  } catch (err: unknown) {
    scheduleError.value =
      err instanceof Error ? err.message : 'Failed to save schedule. Please try again.'
  } finally {
    scheduleSaving.value = false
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
      <div v-if="resources.length === 0" class="flex flex-col items-center justify-center p-10 text-center">
        <UserCheck class="h-8 w-8 text-ink-muted" aria-hidden="true" />
        <p class="mt-3 text-sm font-medium text-ink">No resources configured yet</p>
        <p class="mt-1 text-xs text-ink-muted">
          Add practitioners, treatment rooms, or shared equipment to manage availability.
        </p>
        <button type="button" class="btn-secondary mt-4" @click="openModal">
          <Plus class="h-4 w-4" aria-hidden="true" />
          New Resource
        </button>
      </div>
      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-border text-left text-sm">
          <thead class="bg-surface-muted text-xs font-medium text-ink-subtle">
            <tr>
              <th scope="col" class="px-5 py-3.5">Resource Name</th>
              <th scope="col" class="px-5 py-3.5">Type</th>
              <th scope="col" class="px-5 py-3.5 text-right">Active</th>
              <th scope="col" class="px-5 py-3.5 text-right">Schedule</th>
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
                  :aria-checked="res.is_active ?? res.active"
                  :aria-label="`Toggle ${res.name} active status`"
                  class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2"
                  :class="(res.is_active ?? res.active) ? 'bg-accent' : 'bg-slate-200'"
                  @click="toggleActive(res)"
                >
                  <span
                    class="pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition duration-200"
                    :class="(res.is_active ?? res.active) ? 'translate-x-4' : 'translate-x-0'"
                  />
                </button>
              </td>
              <td class="whitespace-nowrap px-5 py-4 text-right">
                <button
                  type="button"
                  :disabled="!(res.is_active ?? res.active)"
                  :title="(res.is_active ?? res.active) ? 'Configure weekly schedule' : 'Activate resource to configure schedule'"
                  class="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
                  @click="openScheduleDrawer(res)"
                >
                  <CalendarClock class="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                  Configure Schedule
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
          <div v-if="formError" class="rounded-md bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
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

    <!-- Configure Schedule Slide-Over Drawer -->
    <div
      v-if="showScheduleDrawer"
      class="fixed inset-0 z-50 flex justify-end bg-black/40"
      role="dialog"
      aria-modal="true"
      aria-labelledby="schedule-drawer-title"
      @keydown.escape="closeScheduleDrawer"
    >
      <div class="flex h-full w-full max-w-xl flex-col bg-surface shadow-xl">
        <div class="flex items-center justify-between border-b border-border px-6 py-4">
          <div>
            <h2 id="schedule-drawer-title" class="text-base font-semibold text-ink">
              Configure Schedule
            </h2>
            <p v-if="scheduleResource" class="mt-0.5 text-xs text-ink-muted">
              {{ scheduleResource.name }}
            </p>
          </div>
          <button
            type="button"
            class="rounded-md p-1 text-ink-muted hover:bg-surface-muted hover:text-ink"
            aria-label="Close schedule drawer"
            @click="closeScheduleDrawer"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div class="flex-1 overflow-y-auto px-6 py-5">
          <div class="mb-4 flex items-center justify-between">
            <p class="text-xs text-ink-muted">
              Set weekly working hours for this resource.
            </p>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-muted"
              @click="copyMondayToWeekdays"
            >
              <Copy class="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
              Copy Monday to weekdays
            </button>
          </div>

          <div v-if="scheduleError" class="mb-4 rounded-md bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
            {{ scheduleError }}
          </div>

          <div v-if="scheduleLoading" class="space-y-3">
            <div v-for="n in 7" :key="n" class="h-12 animate-pulse rounded-lg bg-surface-muted" />
          </div>

          <div v-else class="divide-y divide-border rounded-lg border border-border">
            <div
              v-for="day in scheduleDays"
              :key="day.day_of_week"
              class="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
            >
              <div class="flex items-center gap-3">
                <span class="w-10 text-sm font-medium text-ink">{{ day.label }}</span>
                <button
                  type="button"
                  role="switch"
                  :aria-checked="day.is_open"
                  :aria-label="`Toggle ${day.label} open`"
                  class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2"
                  :class="day.is_open ? 'bg-accent' : 'bg-slate-200'"
                  @click="day.is_open = !day.is_open"
                >
                  <span
                    class="pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition duration-200"
                    :class="day.is_open ? 'translate-x-4' : 'translate-x-0'"
                  />
                </button>
                <span class="text-xs text-ink-muted">
                  {{ day.is_open ? 'Open' : 'Closed' }}
                </span>
              </div>

              <div v-if="day.is_open" class="flex items-center gap-2">
                <input
                  v-model="day.start_time"
                  type="time"
                  :aria-label="`${day.label} start time`"
                  class="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none"
                />
                <span class="text-xs text-ink-muted">to</span>
                <input
                  v-model="day.end_time"
                  type="time"
                  :aria-label="`${day.label} end time`"
                  class="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none"
                />
              </div>
              <div v-else class="text-xs italic text-ink-subtle">
                Unavailable
              </div>
            </div>
          </div>

          <!-- Time-Off & Exceptions -->
          <div class="mt-6 border-t border-border pt-5">
            <h3 class="text-sm font-semibold text-ink">Time-Off &amp; Exceptions</h3>
            <p class="mt-0.5 text-xs text-ink-muted">
              Block specific dates or times when this resource is unavailable.
            </p>

            <div
              v-if="exceptionsError"
              class="mt-3 rounded-md bg-red-50 px-3 py-2 text-xs text-red-700"
              role="alert"
            >
              {{ exceptionsError }}
            </div>

            <div v-if="exceptionsLoading" class="mt-3 space-y-2">
              <div v-for="n in 2" :key="n" class="h-10 animate-pulse rounded-lg bg-surface-muted" />
            </div>

            <div v-else-if="exceptions.length > 0" class="mt-3 divide-y divide-border rounded-lg border border-border">
              <div
                v-for="exc in exceptions"
                :key="exc.id"
                class="flex items-center justify-between gap-3 px-3 py-2.5"
              >
                <div class="min-w-0">
                  <p class="text-xs font-medium text-ink">
                    {{ formatExceptionRange(exc.start_at, exc.end_at) }}
                  </p>
                  <p v-if="exc.reason" class="mt-0.5 truncate text-xs text-ink-muted">
                    {{ exc.reason }}
                  </p>
                </div>
                <button
                  type="button"
                  class="inline-flex shrink-0 items-center gap-1 rounded-md border border-border px-2 py-1 text-xs font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                  :disabled="deletingExceptionId === exc.id"
                  :aria-label="`Delete exception ${exc.reason || formatExceptionRange(exc.start_at, exc.end_at)}`"
                  @click="deleteException(exc.id)"
                >
                  <Trash2 class="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{{ deletingExceptionId === exc.id ? 'Deleting…' : 'Delete' }}</span>
                </button>
              </div>
            </div>

            <p v-else class="mt-3 text-xs italic text-ink-subtle">
              No time-off exceptions scheduled.
            </p>

            <form class="mt-4 grid grid-cols-1 gap-2.5 rounded-lg border border-border bg-surface-muted/40 p-3 sm:grid-cols-2" @submit.prevent="addException">
              <div>
                <label for="exc-start" class="mb-1 block text-[11px] font-medium text-ink-muted">
                  Start
                </label>
                <input
                  id="exc-start"
                  v-model="exceptionForm.start_at"
                  type="datetime-local"
                  required
                  class="w-full rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none"
                />
              </div>
              <div>
                <label for="exc-end" class="mb-1 block text-[11px] font-medium text-ink-muted">
                  End
                </label>
                <input
                  id="exc-end"
                  v-model="exceptionForm.end_at"
                  type="datetime-local"
                  required
                  class="w-full rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none"
                />
              </div>
              <div class="sm:col-span-2 flex items-end gap-2">
                <div class="flex-1">
                  <label for="exc-reason" class="mb-1 block text-[11px] font-medium text-ink-muted">
                    Reason (optional)
                  </label>
                  <input
                    id="exc-reason"
                    v-model="exceptionForm.reason"
                    type="text"
                    placeholder="e.g. Annual leave, Maintenance"
                    class="w-full rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none"
                  />
                </div>
                <button
                  type="submit"
                  class="btn-primary shrink-0 py-1.5 text-xs"
                  :disabled="exceptionSaving"
                >
                  {{ exceptionSaving ? 'Adding…' : 'Add Time-Off' }}
                </button>
              </div>
            </form>
          </div>
        </div>

        <div class="flex justify-end gap-2 border-t border-border px-6 py-4">
          <button
            type="button"
            class="rounded-lg border border-border px-4 py-2 text-xs font-medium text-ink-muted hover:bg-surface-muted"
            @click="closeScheduleDrawer"
          >
            Cancel
          </button>
          <button
            type="button"
            class="btn-primary"
            :disabled="scheduleSaving || scheduleLoading"
            @click="saveSchedule"
          >
            {{ scheduleSaving ? 'Saving…' : 'Save Schedule' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
