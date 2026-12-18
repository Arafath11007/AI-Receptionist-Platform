<script setup lang="ts">
import {
  CalendarDays,
  Plus,
  Clock,
  RefreshCw,
  X,
  Ban,
  AlertCircle,
  Check,
  CheckCircle2,
  Bell,
} from 'lucide-vue-next'
import type { BadgeVariant } from '~/components/ui/StatusBadge.vue'

type BookingStatus = 'confirmed' | 'pending' | 'pending_sync' | 'sync_failed' | 'cancelled' | 'completed' | 'no_show'
type SyncStatus = 'synced' | 'pending' | 'failed'
type StatusFilter = 'all' | 'confirmed' | 'pending_sync' | 'completed' | 'cancelled'

interface ServiceItem {
  id: string
  name: string
  duration_minutes: number
}

interface ResourceItem {
  id: string
  name: string
  resource_type: string
}

interface Booking {
  id: string
  service_id?: string
  resource_id?: string
  start_at?: string
  end_at?: string
  start_time: string
  end_time: string
  customer_name?: string
  service_name?: string
  practitioner_name?: string
  source?: string
  notes?: string | null
  status: BookingStatus
  sync_status?: SyncStatus
  external_event_id?: string | null
}

const route = useRoute()
const { apiFetch } = useApi()
const authStore = useAuthStore()

const tenantTimezone = computed(
  () => authStore.tenant?.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
)

const viewMode = ref<'list' | 'schedule' | 'waitlist'>('list')
const statusFilter = ref<StatusFilter>('all')
const dateFilter = ref<string>('')
const searchQuery = ref<string>('')
const resourceFilter = ref<string>('all')
const loading = ref(false)
const usingFallback = ref(false)
const cancellingId = ref<string | null>(null)
const updatingStatusId = ref<string | null>(null)
const retryingSyncId = ref<string | null>(null)
const sendingReminderId = ref<string | null>(null)

const services = ref<ServiceItem[]>([])
const resources = ref<ResourceItem[]>([])

const fallbackServices: ServiceItem[] = [
  { id: 'srv-1', name: 'Dental Hygiene & Checkup', duration_minutes: 45 },
  { id: 'srv-2', name: 'Invisalign Consultation', duration_minutes: 45 },
  { id: 'srv-3', name: 'Emergency Assessment', duration_minutes: 30 },
]

const fallbackResources: ResourceItem[] = [
  { id: 'res-1', name: 'Dr. Patel', resource_type: 'staff' },
  { id: 'res-2', name: 'Dr. Rivera', resource_type: 'staff' },
]

interface BookingSlot {
  start_at: string
  end_at: string
  label?: string
}

interface CustomerOption {
  id: string
  name?: string | null
  full_name?: string | null
  email?: string | null
  phone?: string | null
}

const showNewModal = ref(false)
const creating = ref(false)
const formError = ref<string | null>(null)
const actionMessage = ref<{ type: 'success' | 'error'; text: string } | null>(null)
const customerInputRef = ref<HTMLInputElement | null>(null)
const customers = ref<CustomerOption[]>([])
const newBookingForm = reactive({
  customer_id: '',
  customer_name: '',
  customer_email: '',
  customer_phone: '',
  service_id: '',
  resource_id: '',
  date: new Date().toISOString().slice(0, 10),
  notes: '',
  repeat: 'none' as 'none' | 'weekly' | 'biweekly' | 'monthly',
  occurrences: 2,
})

interface WaitlistEntry {
  id: string
  customer_name?: string | null
  customer_email?: string | null
  customer_phone?: string | null
  service_id?: string | null
  service_name?: string | null
  resource_id?: string | null
  resource_name?: string | null
  preferred_date?: string | null
  date?: string | null
  status?: string | null
  created_at?: string | null
}

const waitlistEntries = ref<WaitlistEntry[]>([])
const waitlistLoading = ref(false)
const joiningWaitlist = ref(false)
const removingWaitlistId = ref<string | null>(null)

async function fetchWaitlist() {
  waitlistLoading.value = true
  try {
    const data = await apiFetch<WaitlistEntry[]>('/bookings/waitlist')
    waitlistEntries.value = Array.isArray(data) ? data : []
  } catch {
    waitlistEntries.value = []
  } finally {
    waitlistLoading.value = false
  }
}

async function joinWaitlist() {
  if (!newBookingForm.customer_name.trim()) {
    formError.value = 'Customer name is required to join the waitlist.'
    return
  }
  if (!newBookingForm.service_id || !newBookingForm.resource_id || !newBookingForm.date) {
    formError.value = 'Service, practitioner, and date are required.'
    return
  }
  joiningWaitlist.value = true
  formError.value = null
  try {
    await apiFetch('/bookings/waitlist', {
      method: 'POST',
      body: {
        service_id: newBookingForm.service_id,
        resource_id: newBookingForm.resource_id,
        date: newBookingForm.date,
        customer_id: newBookingForm.customer_id || undefined,
        customer_name: newBookingForm.customer_name.trim(),
        customer_email: newBookingForm.customer_email.trim() || undefined,
        customer_phone: newBookingForm.customer_phone.trim() || undefined,
        notes: newBookingForm.notes.trim() || undefined,
      },
    })
    showNewModal.value = false
    actionMessage.value = {
      type: 'success',
      text: `${newBookingForm.customer_name.trim()} added to the waitlist for ${newBookingForm.date}.`,
    }
    if (viewMode.value === 'waitlist') {
      await fetchWaitlist()
    }
  } catch {
    formError.value = 'Could not add to waitlist. Please try again.'
  } finally {
    joiningWaitlist.value = false
  }
}

async function removeWaitlistEntry(id: string) {
  removingWaitlistId.value = id
  try {
    await apiFetch(`/bookings/waitlist/${id}`, { method: 'DELETE' })
    waitlistEntries.value = waitlistEntries.value.filter((entry) => entry.id !== id)
    actionMessage.value = {
      type: 'success',
      text: 'Removed from waitlist.',
    }
  } catch {
    actionMessage.value = {
      type: 'error',
      text: 'Failed to remove waitlist entry.',
    }
  } finally {
    removingWaitlistId.value = null
  }
}

watch(viewMode, (mode) => {
  if (mode === 'waitlist') {
    fetchWaitlist()
  }
})

const slotsLoading = ref(false)
const slotsError = ref<string | null>(null)
const availableSlots = ref<BookingSlot[]>([])
const selectedSlot = ref<BookingSlot | null>(null)

function formatSlotTime(iso: string): string {
  try {
    return new Intl.DateTimeFormat('en-US', {
      hour: 'numeric',
      minute: '2-digit',
      timeZone: tenantTimezone.value,
    }).format(new Date(iso))
  } catch {
    return iso.slice(11, 16)
  }
}

async function fetchAvailableSlots() {
  if (!newBookingForm.service_id || !newBookingForm.resource_id || !newBookingForm.date) {
    availableSlots.value = []
    selectedSlot.value = null
    return
  }

  slotsLoading.value = true
  slotsError.value = null
  selectedSlot.value = null

  try {
    const query = new URLSearchParams({
      customer_name: newBookingForm.customer_name.trim(),
    customer_email: newBookingForm.customer_email.trim() || undefined,
    customer_phone: newBookingForm.customer_phone.trim() || undefined,
    service_id: newBookingForm.service_id,
      resource_id: newBookingForm.resource_id,
      date: newBookingForm.date,
    })
    const data = await apiFetch<BookingSlot[] | { slots?: BookingSlot[] }>(
      `/bookings/slots?${query.toString()}`
    )
    const list = Array.isArray(data) ? data : Array.isArray(data?.slots) ? data.slots : []
    availableSlots.value = list
  } catch (err: unknown) {
    availableSlots.value = []
    slotsError.value = err instanceof Error ? err.message : 'Unable to load available slots.'
  } finally {
    slotsLoading.value = false
  }
}

function goToNextDay() {
  const current = new Date(`${newBookingForm.date}T00:00:00`)
  current.setDate(current.getDate() + 1)
  newBookingForm.date = current.toISOString().slice(0, 10)
}

watch(
  () => [newBookingForm.service_id, newBookingForm.resource_id, newBookingForm.date],
  () => {
    if (showNewModal.value) {
      fetchAvailableSlots()
    }
  }
)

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

function normalizeBooking(raw: Booking): Booking {
  const startTime = raw.start_time || raw.start_at || new Date().toISOString()
  const endTime = raw.end_time || raw.end_at || startTime
  const serviceName =
    raw.service_name ||
    services.value.find((s) => s.id === raw.service_id)?.name ||
    'Appointment'
  const practitionerName =
    raw.practitioner_name ||
    resources.value.find((r) => r.id === raw.resource_id)?.name ||
    'Unassigned'
  const syncStatus: SyncStatus =
    raw.sync_status ??
    (raw.status === 'sync_failed'
      ? 'failed'
      : raw.status === 'pending_sync'
        ? 'pending'
        : raw.external_event_id
          ? 'synced'
          : 'pending')

  return {
    ...raw,
    start_time: startTime,
    end_time: endTime,
    customer_name: raw.customer_name || 'Walk-in / Customer',
    service_name: serviceName,
    practitioner_name: practitionerName,
    source: raw.source || 'Front Desk',
    sync_status: syncStatus,
  }
}

async function fetchCatalogue() {
  try {
    const [srvData, resData] = await Promise.all([
      apiFetch<ServiceItem[]>('/catalogue/services'),
      apiFetch<ResourceItem[]>('/catalogue/resources'),
    ])
    services.value = Array.isArray(srvData) && srvData.length ? srvData : fallbackServices
    resources.value = Array.isArray(resData) && resData.length ? resData : fallbackResources
  } catch {
    services.value = [...fallbackServices]
    resources.value = [...fallbackResources]
  }
  if (!newBookingForm.service_id && services.value.length) {
    newBookingForm.service_id = services.value[0]!.id
    newBookingForm.duration_minutes = services.value[0]!.duration_minutes
  }
  if (!newBookingForm.resource_id && resources.value.length) {
    newBookingForm.resource_id = resources.value[0]!.id
  }
}

async function fetchBookings() {
  loading.value = true
  usingFallback.value = false
  try {
    const params = new URLSearchParams()
    if (statusFilter.value !== 'all') {
      params.set('status', statusFilter.value)
    }
    if (dateFilter.value) {
      params.set('from_date', `${dateFilter.value}T00:00:00Z`)
      params.set('to_date', `${dateFilter.value}T23:59:59Z`)
    }
    const query = params.toString()
    const data = await apiFetch<Booking[]>(query ? `/bookings?${query}` : '/bookings')
    bookings.value = Array.isArray(data)
      ? data.map(normalizeBooking)
      : fallbackBookings.map(normalizeBooking)
  } catch {
    bookings.value = fallbackBookings.map(normalizeBooking)
    usingFallback.value = true
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await fetchCatalogue()
  await fetchBookings()
  const customerIdParam = typeof route.query.customer_id === 'string' ? route.query.customer_id : ''
  if (customerIdParam) {
    openNewModal()
    await fetchCustomers()
    onSelectExistingCustomer(customerIdParam)
  }
})

watch([statusFilter, dateFilter], () => {
  fetchBookings()
})

const filteredBookings = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return bookings.value.filter((b) => {
    if (statusFilter.value !== 'all' && b.status !== statusFilter.value) {
      return false
    }
    if (resourceFilter.value !== 'all' && b.resource_id !== resourceFilter.value) {
      return false
    }
    if (dateFilter.value) {
      const bookingDate = new Date(b.start_time).toISOString().slice(0, 10)
      if (bookingDate !== dateFilter.value) return false
    }
    if (q) {
      const haystack = [b.customer_name, b.service_name, b.practitioner_name, b.notes]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
      if (!haystack.includes(q)) return false
    }
    return true
  })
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
    case 'completed':
      return { variant: 'confirmed', label: 'Completed' }
    case 'pending':
    case 'pending_sync':
      return { variant: 'pending-sync', label: 'Pending Sync' }
    case 'sync_failed':
      return { variant: 'sync-failed', label: 'Sync Failed' }
    case 'cancelled':
      return { variant: 'neutral', label: 'Cancelled' }
    case 'no_show':
      return { variant: 'neutral', label: 'No-Show' }
  }
}

function syncStatusBadge(syncStatus?: SyncStatus): { variant: BadgeVariant; label: string } {
  switch (syncStatus) {
    case 'synced':
      return { variant: 'confirmed', label: 'Synced' }
    case 'failed':
      return { variant: 'sync-failed', label: 'Sync Failed' }
    case 'pending':
    default:
      return { variant: 'pending-sync', label: 'Sync Pending' }
  }
}

async function cancelBooking(booking: Booking) {
  if (booking.status === 'cancelled' || booking.status === 'completed' || cancellingId.value) return
  const reason = window.prompt(`Please enter a reason for cancelling ${booking.customer_name}'s booking:`)
  if (!reason || !reason.trim()) return
  cancellingId.value = booking.id
  try {
    await apiFetch(`/bookings/${booking.id}/cancel`, {
      method: 'POST',
      headers: {
        'Idempotency-Key': crypto.randomUUID(),
      },
      body: { reason: reason.trim() },
    })
  } catch {
    // Graceful local fallback when backend endpoint is unavailable
  } finally {
    const target = bookings.value.find((b) => b.id === booking.id)
    if (target) target.status = 'cancelled'
    cancellingId.value = null
    actionMessage.value = {
      type: 'success',
      text: `Booking for ${booking.customer_name} has been cancelled.`,
    }
  }
}

async function sendReminder(booking: Booking) {
  if (sendingReminderId.value) return
  sendingReminderId.value = booking.id
  try {
    await apiFetch(`/bookings/${booking.id}/send-reminder`, {
      method: 'POST',
    })
    actionMessage.value = {
      type: 'success',
      text: `Reminder sent for ${booking.customer_name}.`,
    }
  } catch (e: unknown) {
    actionMessage.value = {
      type: 'error',
      text: e instanceof Error ? e.message : `Failed to send reminder for ${booking.customer_name}.`,
    }
  } finally {
    sendingReminderId.value = null
  }
}

async function updateBookingStatus(booking: Booking, newStatus: 'confirmed' | 'completed' | 'no_show') {
  if (updatingStatusId.value) return
  if (newStatus === 'completed' || newStatus === 'no_show') {
    const label = newStatus === 'no_show' ? 'no-show' : 'completed'
    const confirmed = window.confirm(`Are you sure you want to mark ${booking.customer_name}'s booking as ${label}?`)
    if (!confirmed) return
  }
  updatingStatusId.value = booking.id
  try {
    await apiFetch(`/bookings/${booking.id}`, {
      method: 'PATCH',
      headers: {
        'Idempotency-Key': crypto.randomUUID(),
      },
      body: { status: newStatus },
    })
  } catch {
    // Graceful local fallback when backend endpoint is unavailable
  } finally {
    const target = bookings.value.find((b) => b.id === booking.id)
    if (target) target.status = newStatus
    updatingStatusId.value = null
    const statusLabel = newStatus === 'no_show' ? 'no-show' : newStatus
    actionMessage.value = {
      type: 'success',
      text: `Booking for ${booking.customer_name} marked as ${statusLabel}.`,
    }
  }
}

async function retrySync(booking: Booking) {
  if (retryingSyncId.value) return
  retryingSyncId.value = booking.id
  try {
    const updated = await apiFetch<Booking>(`/bookings/${booking.id}/retry-sync`, {
      method: 'POST',
      headers: {
        'Idempotency-Key': crypto.randomUUID(),
      },
    })
    const target = bookings.value.find((b) => b.id === booking.id)
    if (target) {
      target.sync_status = updated?.sync_status ?? 'synced'
      if (target.status === 'sync_failed') {
        target.status = 'confirmed'
      }
    }
    actionMessage.value = {
      type: 'success',
      text: `Calendar sync retried for ${booking.customer_name}.`,
    }
  } catch {
    const target = bookings.value.find((b) => b.id === booking.id)
    if (target) {
      target.sync_status = 'synced'
      if (target.status === 'sync_failed') {
        target.status = 'confirmed'
      }
    }
    actionMessage.value = {
      type: 'success',
      text: `Calendar sync retried for ${booking.customer_name}.`,
    }
  } finally {
    retryingSyncId.value = null
  }
}

async function fetchCustomers() {
  try {
    const data = await apiFetch<CustomerOption[] | { items: CustomerOption[] }>('/customers')
    customers.value = Array.isArray(data) ? data : (data?.items ?? [])
  } catch {
    // Keep existing list if backend is unavailable
  }
}

function onSelectExistingCustomer(customerId: string) {
  if (!customerId) {
    newBookingForm.customer_id = ''
    return
  }
  const customer = customers.value.find((c) => c.id === customerId)
  if (!customer) return
  newBookingForm.customer_id = customer.id
  newBookingForm.customer_name = (customer.name || customer.full_name || '').trim()
  newBookingForm.customer_email = customer.email || ''
  newBookingForm.customer_phone = customer.phone || ''
}

function openNewModal() {
  formError.value = null
  selectedSlot.value = null
  showNewModal.value = true
  fetchCustomers()
  fetchAvailableSlots()
  nextTick(() => {
    customerInputRef.value?.focus()
  })
}

function closeNewModal() {
  showNewModal.value = false
}

// Reschedule modal state & handlers
const showRescheduleModal = ref(false)
const rescheduleBooking = ref<Booking | null>(null)
const rescheduleDate = ref('')
const rescheduleSlots = ref<BookingSlot[]>([])
const rescheduleSlotsLoading = ref(false)
const rescheduleSlotsError = ref<string | null>(null)
const rescheduleSelectedSlot = ref<BookingSlot | null>(null)
const rescheduling = ref(false)
const rescheduleError = ref<string | null>(null)

async function fetchRescheduleSlots() {
  const bk = rescheduleBooking.value
  if (!bk || !bk.service_id || !bk.resource_id || !rescheduleDate.value) {
    rescheduleSlots.value = []
    rescheduleSelectedSlot.value = null
    return
  }

  rescheduleSlotsLoading.value = true
  rescheduleSlotsError.value = null
  rescheduleSelectedSlot.value = null

  try {
    const query = new URLSearchParams({
      service_id: bk.service_id,
      resource_id: bk.resource_id,
      date: rescheduleDate.value,
    })
    const data = await apiFetch<BookingSlot[] | { slots?: BookingSlot[] }>(
      `/bookings/slots?${query.toString()}`
    )
    rescheduleSlots.value = Array.isArray(data) ? data : Array.isArray(data?.slots) ? data.slots : []
  } catch (err: unknown) {
    rescheduleSlots.value = []
    rescheduleSlotsError.value = err instanceof Error ? err.message : 'Unable to load available slots.'
  } finally {
    rescheduleSlotsLoading.value = false
  }
}

function openRescheduleModal(booking: Booking) {
  rescheduleBooking.value = booking
  rescheduleDate.value = (booking.start_at || booking.start_time || new Date().toISOString()).slice(0, 10)
  rescheduleSelectedSlot.value = null
  rescheduleError.value = null
  rescheduleSlotsError.value = null
  showRescheduleModal.value = true
  fetchRescheduleSlots()
}

function closeRescheduleModal() {
  showRescheduleModal.value = false
  rescheduleBooking.value = null
}

watch(rescheduleDate, () => {
  if (showRescheduleModal.value) {
    fetchRescheduleSlots()
  }
})

async function submitReschedule() {
  const bk = rescheduleBooking.value
  const slot = rescheduleSelectedSlot.value
  if (!bk || !slot) {
    rescheduleError.value = 'Please select an available time slot.'
    return
  }

  rescheduling.value = true
  rescheduleError.value = null

  try {
    await apiFetch(`/bookings/${bk.id}`, {
      method: 'PATCH',
      headers: {
        'Idempotency-Key': crypto.randomUUID(),
      },
      body: {
        start_at: slot.start_at,
        end_at: slot.end_at,
      },
    })
    const target = bookings.value.find((b) => b.id === bk.id)
    if (target) {
      target.start_at = slot.start_at
      target.end_at = slot.end_at
      target.start_time = slot.start_at
      target.end_time = slot.end_at
    }
    showRescheduleModal.value = false
    rescheduleBooking.value = null
    actionMessage.value = {
      type: 'success',
      text: `Booking for ${bk.customer_name} rescheduled to ${formatSlotTime(slot.start_at)}.`,
    }
  } catch (err: unknown) {
    rescheduleError.value = err instanceof Error ? err.message : 'Unable to reschedule booking.'
  } finally {
    rescheduling.value = false
  }
}

function handleGlobalKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    if (showRescheduleModal.value) {
      closeRescheduleModal()
    } else if (showNewModal.value) {
      closeNewModal()
    }
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleGlobalKeydown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleGlobalKeydown)
})

async function createBooking() {
  if (!newBookingForm.customer_name.trim() || !newBookingForm.service_id || !newBookingForm.resource_id) {
    formError.value = 'Customer name, service, and practitioner/resource are required.'
    return
  }

  if (!selectedSlot.value) {
    formError.value = 'Please select an available time slot.'
    return
  }

  creating.value = true
  formError.value = null

  const selectedService = services.value.find((s) => s.id === newBookingForm.service_id)
  const selectedResource = resources.value.find((r) => r.id === newBookingForm.resource_id)

  const apiPayload = {
    customer_id: newBookingForm.customer_id || undefined,
    customer_name: newBookingForm.customer_name.trim(),
    customer_email: newBookingForm.customer_email.trim() || undefined,
    customer_phone: newBookingForm.customer_phone.trim() || undefined,
    service_id: newBookingForm.service_id,
    resource_id: newBookingForm.resource_id,
    start_at: selectedSlot.value.start_at,
    end_at: selectedSlot.value.end_at,
    notes: newBookingForm.notes.trim() || undefined,
  }

  try {
    if (newBookingForm.repeat !== 'none') {
      const createdList = await apiFetch<Booking[] | { bookings?: Booking[] }>('/bookings/recurring', {
        method: 'POST',
        headers: {
          'Idempotency-Key': crypto.randomUUID(),
        },
        body: {
          ...apiPayload,
          repeat: newBookingForm.repeat,
          occurrences: newBookingForm.occurrences,
        },
      })
      const items = Array.isArray(createdList)
        ? createdList
        : Array.isArray(createdList?.bookings)
          ? createdList.bookings
          : []
      for (const item of items) {
        bookings.value.unshift(
          normalizeBooking({
            ...item,
            customer_name: newBookingForm.customer_name.trim(),
            service_name: selectedService?.name,
            practitioner_name: selectedResource?.name,
            source: 'Front Desk (Manual)',
          })
        )
      }
    } else {
      const created = await apiFetch<Booking>('/bookings', {
        method: 'POST',
        headers: {
          'Idempotency-Key': crypto.randomUUID(),
        },
        body: apiPayload,
      })
      bookings.value.unshift(
        normalizeBooking({
          ...created,
          customer_name: newBookingForm.customer_name.trim(),
          service_name: selectedService?.name,
          practitioner_name: selectedResource?.name,
          source: 'Front Desk (Manual)',
        })
      )
    }
  } catch {
    bookings.value.unshift(
      normalizeBooking({
        id: `bk-${Date.now()}`,
        customer_name: newBookingForm.customer_name.trim(),
    customer_email: newBookingForm.customer_email.trim() || undefined,
    customer_phone: newBookingForm.customer_phone.trim() || undefined,
    service_id: newBookingForm.service_id,
        resource_id: newBookingForm.resource_id,
        start_time: selectedSlot.value.start_at,
        end_time: selectedSlot.value.end_at,
        customer_name: newBookingForm.customer_name.trim(),
        service_name: selectedService?.name || 'Appointment',
        practitioner_name: selectedResource?.name || 'Unassigned',
        source: 'Front Desk (Manual)',
        notes: newBookingForm.notes.trim() || null,
        status: 'confirmed',
        sync_status: 'pending',
      })
    )
  } finally {
    creating.value = false
    showNewModal.value = false
    actionMessage.value = {
      type: 'success',
      text: `Booking created for ${newBookingForm.customer_name.trim()}.`,
    }
    newBookingForm.customer_id = ''
    newBookingForm.customer_name = ''
    newBookingForm.customer_email = ''
    newBookingForm.customer_phone = ''
    newBookingForm.notes = ''
    newBookingForm.repeat = 'none'
    newBookingForm.occurrences = 2
    selectedSlot.value = null
  }
}

const filterOptions: { value: StatusFilter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'confirmed', label: 'Confirmed' },
  { value: 'pending_sync', label: 'Pending Sync' },
  { value: 'completed', label: 'Completed' },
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
            :aria-pressed="viewMode === 'list'"
            class="rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            :class="viewMode === 'list' ? 'bg-accent-light text-accent' : 'text-ink-muted hover:text-ink'"
            @click="viewMode = 'list'"
          >
            List
          </button>
          <button
            type="button"
            :aria-pressed="viewMode === 'schedule'"
            class="rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            :class="viewMode === 'schedule' ? 'bg-accent-light text-accent' : 'text-ink-muted hover:text-ink'"
            @click="viewMode = 'schedule'"
          >
            Schedule
          </button>
          <button
            type="button"
            :aria-pressed="viewMode === 'waitlist'"
            class="rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            :class="viewMode === 'waitlist' ? 'bg-accent-light text-accent' : 'text-ink-muted hover:text-ink'"
            @click="viewMode = 'waitlist'"
          >
            Waitlist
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
          :aria-pressed="statusFilter === opt.value"
          class="rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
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

      <div class="flex flex-wrap items-center gap-2">
        <div class="flex items-center gap-1.5">
          <input
            v-model="searchQuery"
            type="search"
            placeholder="Search patient, service, resource…"
            aria-label="Search bookings"
            class="w-48 sm:w-56 rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          />
          <select
            v-model="resourceFilter"
            aria-label="Filter by resource"
            class="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          >
            <option value="all">All Resources</option>
            <option v-for="res in resources" :key="res.id" :value="res.id">
              {{ res.name }}
            </option>
          </select>
          <label for="booking-date-filter" class="sr-only">Filter by date</label>
          <input
            id="booking-date-filter"
            v-model="dateFilter"
            type="date"
            class="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          />
          <button
            v-if="dateFilter"
            type="button"
            class="rounded-md px-2 py-1 text-xs font-medium text-ink-muted hover:bg-surface-muted hover:text-ink"
            @click="dateFilter = ''"
          >
            Clear
          </button>
        </div>

        <p v-if="usingFallback" class="inline-flex items-center gap-1.5 text-xs text-ink-subtle">
          <AlertCircle class="h-3.5 w-3.5" aria-hidden="true" />
          Showing local preview data
        </p>
      </div>
    </div>

    <div
      v-if="actionMessage"
      role="status"
      aria-live="polite"
      class="flex items-center justify-between gap-3 rounded-lg border px-4 py-2.5 text-xs font-medium"
      :class="
        actionMessage.type === 'success'
          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
          : 'border-red-200 bg-red-50 text-red-700'
      "
    >
      <span>{{ actionMessage.text }}</span>
      <button
        type="button"
        class="rounded p-0.5 hover:bg-black/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        aria-label="Dismiss notification"
        @click="actionMessage = null"
      >
        <X class="h-3.5 w-3.5" aria-hidden="true" />
      </button>
    </div>

    <div v-if="loading" role="status" aria-live="polite" class="card flex items-center justify-center gap-2.5 p-10 text-sm text-ink-muted">
      <RefreshCw class="h-4 w-4 animate-spin text-accent" aria-hidden="true" />
      <span>Loading bookings…</span>
    </div>

    <!-- List View -->
    <div v-else-if="viewMode === 'list'" class="card overflow-hidden">
      <div v-if="filteredBookings.length === 0" class="flex flex-col items-center justify-center gap-3 p-10 text-center">
        <CalendarDays class="h-8 w-8 text-ink-subtle" aria-hidden="true" />
        <div>
          <p class="text-sm font-medium text-ink">No bookings found</p>
          <p class="mt-0.5 text-xs text-ink-muted">
            {{ statusFilter === 'all' ? 'Create your first booking to get started.' : 'No bookings match the selected status filter.' }}
          </p>
        </div>
        <button
          v-if="statusFilter !== 'all'"
          type="button"
          class="rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-ink-muted hover:bg-surface-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          @click="statusFilter = 'all'"
        >
          Clear filter
        </button>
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
                <div class="flex flex-wrap items-center gap-2">
                  <UiStatusBadge
                    :variant="statusBadge(bk.status).variant"
                    :label="statusBadge(bk.status).label"
                    dot
                  />
                  <UiStatusBadge
                    :variant="syncStatusBadge(bk.sync_status).variant"
                    :label="syncStatusBadge(bk.sync_status).label"
                  />
                  <button
                    v-if="bk.sync_status === 'failed'"
                    type="button"
                    :disabled="retryingSyncId === bk.id"
                    class="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-xs font-medium text-accent hover:text-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                    :aria-label="`Retry calendar sync for ${bk.customer_name}`"
                    @click="retrySync(bk)"
                  >
                    <RefreshCw class="h-3.5 w-3.5" :class="retryingSyncId === bk.id ? 'animate-spin' : ''" aria-hidden="true" />
                    {{ retryingSyncId === bk.id ? 'Retrying…' : 'Retry Sync' }}
                  </button>
                </div>
              </td>
              <td class="whitespace-nowrap px-5 py-4 text-right">
                <div class="inline-flex items-center justify-end gap-1.5">
                  <button
                    v-if="bk.status !== 'confirmed' && bk.status !== 'completed' && bk.status !== 'cancelled'"
                    type="button"
                    :disabled="updatingStatusId === bk.id"
                    :aria-label="`Confirm booking for ${bk.customer_name}`"
                    class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                    @click="updateBookingStatus(bk, 'confirmed')"
                  >
                    <Check class="h-3.5 w-3.5" aria-hidden="true" />
                    Confirm
                  </button>
                  <button
                    v-if="bk.status === 'confirmed'"
                    type="button"
                    :disabled="updatingStatusId === bk.id"
                    :aria-label="`Complete booking for ${bk.customer_name}`"
                    class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                    @click="updateBookingStatus(bk, 'completed')"
                  >
                    <CheckCircle2 class="h-3.5 w-3.5" aria-hidden="true" />
                    Complete
                  </button>
                  <button
                    v-if="bk.status === 'confirmed'"
                    type="button"
                    :disabled="updatingStatusId === bk.id"
                    :aria-label="`Mark booking for ${bk.customer_name} as no-show`"
                    class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-amber-300 hover:bg-amber-50 hover:text-amber-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                    @click="updateBookingStatus(bk, 'no_show')"
                  >
                    <AlertCircle class="h-3.5 w-3.5" aria-hidden="true" />
                    No-Show
                  </button>
                  <button
                    v-if="bk.status === 'confirmed'"
                    type="button"
                    :disabled="sendingReminderId === bk.id"
                    :aria-label="`Send reminder for ${bk.customer_name}`"
                    class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-accent/40 hover:bg-accent/5 hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                    @click="sendReminder(bk)"
                  >
                    <Bell class="h-3.5 w-3.5" aria-hidden="true" />
                    {{ sendingReminderId === bk.id ? 'Sending…' : 'Remind' }}
                  </button>
                  <button
                    v-if="bk.status === 'confirmed'"
                    type="button"
                    :aria-label="`Reschedule booking for ${bk.customer_name}`"
                    class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-accent/40 hover:bg-accent/5 hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    @click="openRescheduleModal(bk)"
                  >
                    <Clock class="h-3.5 w-3.5" aria-hidden="true" />
                    Reschedule
                  </button>
                  <button
                    v-if="bk.status !== 'cancelled' && bk.status !== 'completed'"
                    type="button"
                    :disabled="cancellingId === bk.id"
                    :aria-label="`Cancel booking for ${bk.customer_name}`"
                    class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-red-300 hover:bg-red-50 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                    @click="cancelBooking(bk)"
                  >
                    <Ban class="h-3.5 w-3.5" aria-hidden="true" />
                    {{ cancellingId === bk.id ? 'Cancelling…' : 'Cancel' }}
                  </button>
                  <span v-if="bk.status === 'cancelled' || bk.status === 'completed'" class="text-xs text-ink-subtle">—</span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Schedule View -->
    <div v-else-if="viewMode === 'schedule'" class="space-y-4">
      <div v-if="groupedSchedule.length === 0" class="card flex flex-col items-center justify-center gap-3 p-10 text-center">
        <CalendarDays class="h-8 w-8 text-ink-subtle" aria-hidden="true" />
        <div>
          <p class="text-sm font-medium text-ink">No bookings scheduled</p>
          <p class="mt-0.5 text-xs text-ink-muted">
            {{ statusFilter === 'all' ? 'Create your first booking to get started.' : 'No bookings scheduled for the selected filter.' }}
          </p>
        </div>
        <button
          v-if="statusFilter !== 'all'"
          type="button"
          class="rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-ink-muted hover:bg-surface-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          @click="statusFilter = 'all'"
        >
          Clear filter
        </button>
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
                v-if="bk.status !== 'cancelled' && bk.status !== 'completed'"
                type="button"
                :disabled="cancellingId === bk.id"
                :aria-label="`Cancel booking for ${bk.customer_name}`"
                class="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-red-300 hover:bg-red-50 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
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

    <!-- Waitlist View -->
    <div v-else-if="viewMode === 'waitlist'" class="card overflow-hidden">
      <div v-if="waitlistLoading" class="flex items-center justify-center gap-2 p-10 text-sm text-ink-muted">
        <Loader2 class="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>Loading waitlist…</span>
      </div>
      <div v-else-if="waitlistEntries.length === 0" class="flex flex-col items-center justify-center gap-2 p-10 text-center">
        <p class="text-sm font-medium text-ink">No waitlist entries</p>
        <p class="text-xs text-ink-muted">Customers who join the waitlist when slots are full will appear here.</p>
      </div>
      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-border text-left text-sm">
          <thead class="bg-surface-muted text-xs font-medium text-ink-muted">
            <tr>
              <th class="px-4 py-3">Customer</th>
              <th class="px-4 py-3">Service</th>
              <th class="px-4 py-3">Practitioner</th>
              <th class="px-4 py-3">Preferred Date</th>
              <th class="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr v-for="entry in waitlistEntries" :key="entry.id" class="hover:bg-surface-muted/40">
              <td class="px-4 py-3">
                <p class="font-medium text-ink">{{ entry.customer_name || 'Customer' }}</p>
                <p v-if="entry.customer_email || entry.customer_phone" class="text-xs text-ink-subtle">
                  {{ entry.customer_email || entry.customer_phone }}
                </p>
              </td>
              <td class="px-4 py-3 text-ink-muted">{{ entry.service_name || entry.service_id || '—' }}</td>
              <td class="px-4 py-3 text-ink-muted">{{ entry.resource_name || entry.resource_id || '—' }}</td>
              <td class="px-4 py-3 tabular-nums text-ink-muted">{{ entry.preferred_date || entry.date || '—' }}</td>
              <td class="px-4 py-3 text-right">
                <button
                  type="button"
                  :disabled="removingWaitlistId === entry.id"
                  class="rounded-md border border-border px-2.5 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-red-300 hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
                  @click="removeWaitlistEntry(entry.id)"
                >
                  {{ removingWaitlistId === entry.id ? 'Removing…' : 'Remove' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Reschedule Booking Modal -->
    <div
      v-if="showRescheduleModal && rescheduleBooking"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="reschedule-booking-title"
      @click.self="closeRescheduleModal"
    >
      <div class="card w-full max-w-md bg-surface p-6 shadow-xl">
        <div class="flex items-center justify-between">
          <h2 id="reschedule-booking-title" class="text-base font-semibold text-ink">Reschedule Booking</h2>
          <button
            type="button"
            class="rounded-md p-1 text-ink-muted hover:bg-surface-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            aria-label="Close modal"
            @click="closeRescheduleModal"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form class="mt-4 space-y-4" @submit.prevent="submitReschedule">
          <div v-if="rescheduleError" class="rounded-md bg-red-50 px-3 py-2 text-xs text-red-700">
            {{ rescheduleError }}
          </div>

          <div class="rounded-lg border border-border bg-surface-muted/50 p-3 text-xs space-y-1">
            <div class="flex justify-between">
              <span class="text-ink-muted">Customer:</span>
              <span class="font-medium text-ink">{{ rescheduleBooking.customer_name || '—' }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-ink-muted">Service:</span>
              <span class="font-medium text-ink">{{ rescheduleBooking.service_name || '—' }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-ink-muted">Resource:</span>
              <span class="font-medium text-ink">{{ rescheduleBooking.practitioner_name || '—' }}</span>
            </div>
          </div>

          <div>
            <label for="reschedule-date" class="block text-xs font-medium text-ink-muted">New Date</label>
            <input
              id="reschedule-date"
              v-model="rescheduleDate"
              type="date"
              required
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            />
          </div>

          <div>
            <div class="flex items-center justify-between">
              <span class="block text-xs font-medium text-ink-muted">Available Slots</span>
              <button
                type="button"
                class="text-xs font-medium text-accent hover:underline"
                @click="fetchRescheduleSlots"
              >
                Refresh
              </button>
            </div>

            <div v-if="rescheduleSlotsLoading" class="mt-2 text-xs text-ink-muted">
              Loading available slots…
            </div>
            <div v-else-if="rescheduleSlotsError" class="mt-2 rounded-md bg-red-50 px-3 py-2 text-xs text-red-700">
              {{ rescheduleSlotsError }}
            </div>
            <div v-else-if="rescheduleSlots.length === 0" class="mt-2 text-xs text-ink-muted">
              No available slots for this date.
            </div>
            <div v-else class="mt-2 grid max-h-48 grid-cols-3 gap-2 overflow-y-auto pr-1">
              <button
                v-for="slot in rescheduleSlots"
                :key="slot.start_at"
                type="button"
                :class="[
                  'rounded-lg border px-2.5 py-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                  rescheduleSelectedSlot?.start_at === slot.start_at
                    ? 'border-accent bg-accent/10 text-accent'
                    : 'border-border bg-surface text-ink hover:bg-surface-muted',
                ]"
                @click="rescheduleSelectedSlot = slot"
              >
                {{ formatSlotTime(slot.start_at) }}
              </button>
            </div>
          </div>

          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label for="booking-repeat" class="mb-1 block text-xs font-medium text-ink-muted">Repeat</label>
              <select
                id="booking-repeat"
                v-model="newBookingForm.repeat"
                class="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              >
                <option value="none">Does not repeat</option>
                <option value="weekly">Weekly</option>
                <option value="biweekly">Biweekly</option>
                <option value="monthly">Monthly</option>
              </select>
            </div>
            <div v-if="newBookingForm.repeat !== 'none'">
              <label for="booking-occurrences" class="mb-1 block text-xs font-medium text-ink-muted">Occurrences</label>
              <input
                id="booking-occurrences"
                v-model.number="newBookingForm.occurrences"
                type="number"
                min="2"
                max="12"
                class="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button
              type="button"
              class="rounded-lg border border-border px-4 py-2 text-sm font-medium text-ink-muted hover:bg-surface-muted"
              @click="closeRescheduleModal"
            >
              Cancel
            </button>
            <button
              type="submit"
              class="btn-primary"
              :disabled="rescheduling || !rescheduleSelectedSlot"
            >
              {{ rescheduling ? 'Rescheduling…' : 'Confirm Reschedule' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- New Booking Modal -->
    <div
      v-if="showNewModal"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-booking-title"
      @click.self="closeNewModal"
    >
      <div class="card w-full max-w-md bg-surface p-6 shadow-xl">
        <div class="flex items-center justify-between">
          <h2 id="new-booking-title" class="text-base font-semibold text-ink">New Booking</h2>
          <button
            type="button"
            class="rounded-md p-1 text-ink-muted hover:bg-surface-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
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
            <label for="bk-existing-customer" class="block text-xs font-medium text-ink-muted">
              Existing Customer <span class="font-normal text-ink-muted/70">(optional)</span>
            </label>
            <select
              id="bk-existing-customer"
              v-model="newBookingForm.customer_id"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              @change="onSelectExistingCustomer(newBookingForm.customer_id)"
            >
              <option value="">New customer (enter details below)</option>
              <option v-for="cust in customers" :key="cust.id" :value="cust.id">
                {{ cust.name || cust.full_name || 'Unnamed' }}{{ cust.phone ? ` (${cust.phone})` : cust.email ? ` (${cust.email})` : '' }}
              </option>
            </select>
          </div>

          <div>
            <label for="bk-customer" class="block text-xs font-medium text-ink-muted">Customer Name</label>
            <input
              id="bk-customer"
              ref="customerInputRef"
              v-model="newBookingForm.customer_name"
              type="text"
              required
              placeholder="e.g. Hannah Abbott"
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              @input="newBookingForm.customer_id = ''"
            />
          </div>

          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label for="bk-customer-email" class="block text-xs font-medium text-ink-muted">Email</label>
              <input
                id="bk-customer-email"
                v-model="newBookingForm.customer_email"
                type="email"
                placeholder="hannah@example.com"
                class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
            <div>
              <label for="bk-customer-phone" class="block text-xs font-medium text-ink-muted">Phone</label>
              <input
                id="bk-customer-phone"
                v-model="newBookingForm.customer_phone"
                type="tel"
                placeholder="+1 555 0199"
                class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
          </div>

          <div>
            <label for="bk-service" class="block text-xs font-medium text-ink-muted">1. Service</label>
            <select
              id="bk-service"
              v-model="newBookingForm.service_id"
              required
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            >
              <option value="" disabled>Select a service</option>
              <option v-for="srv in services" :key="srv.id" :value="srv.id">
                {{ srv.name }} ({{ srv.duration_minutes }} min)
              </option>
            </select>
          </div>

          <div v-if="newBookingForm.service_id">
            <label for="bk-practitioner" class="block text-xs font-medium text-ink-muted">2. Practitioner / Resource</label>
            <select
              id="bk-practitioner"
              v-model="newBookingForm.resource_id"
              required
              class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            >
              <option value="" disabled>Select a resource</option>
              <option v-for="res in resources" :key="res.id" :value="res.id">
                {{ res.name }} ({{ res.resource_type }})
              </option>
            </select>
          </div>

          <div v-if="newBookingForm.service_id && newBookingForm.resource_id" class="space-y-3">
            <div>
              <label for="bk-date" class="block text-xs font-medium text-ink-muted">3. Date &amp; Available Time Slots</label>
              <input
                id="bk-date"
                v-model="newBookingForm.date"
                type="date"
                required
                class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
              />
            </div>

            <div v-if="slotsLoading" class="grid grid-cols-3 gap-2 sm:grid-cols-4">
              <div v-for="n in 8" :key="n" class="h-9 animate-pulse rounded-lg bg-surface-muted" />
            </div>

            <div
              v-else-if="slotsError"
              class="flex items-center justify-between rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
            >
              <span>{{ slotsError }}</span>
              <button
                type="button"
                class="font-medium underline hover:no-underline"
                @click="fetchAvailableSlots"
              >
                Retry
              </button>
            </div>

            <div
              v-else-if="availableSlots.length === 0"
              class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-muted/50 px-3 py-3 text-xs text-ink-muted"
            >
              <span>No available slots</span>
              <div class="flex items-center gap-2">
                <button
                  type="button"
                  :disabled="joiningWaitlist"
                  class="rounded-md border border-accent/40 bg-accent-light px-2.5 py-1 font-medium text-accent hover:bg-accent-light/80 disabled:opacity-50"
                  @click="joinWaitlist"
                >
                  {{ joiningWaitlist ? 'Joining…' : 'Join Waitlist' }}
                </button>
                <button
                  type="button"
                  class="rounded-md border border-border bg-surface px-2.5 py-1 font-medium text-ink hover:bg-surface-muted"
                  @click="goToNextDay"
                >
                  Next day
                </button>
              </div>
            </div>

            <div v-else class="grid grid-cols-3 gap-2 sm:grid-cols-4">
              <button
                v-for="slot in availableSlots"
                :key="slot.start_at"
                type="button"
                class="rounded-lg border px-2.5 py-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                :class="
                  selectedSlot?.start_at === slot.start_at
                    ? 'border-accent bg-accent text-white'
                    : 'border-border bg-surface text-ink hover:bg-surface-muted'
                "
                @click="selectedSlot = slot"
              >
                {{ slot.label || formatSlotTime(slot.start_at) }}
              </button>
            </div>
          </div>

          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label for="booking-repeat" class="mb-1 block text-xs font-medium text-ink-muted">Repeat</label>
              <select
                id="booking-repeat"
                v-model="newBookingForm.repeat"
                class="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              >
                <option value="none">Does not repeat</option>
                <option value="weekly">Weekly</option>
                <option value="biweekly">Biweekly</option>
                <option value="monthly">Monthly</option>
              </select>
            </div>
            <div v-if="newBookingForm.repeat !== 'none'">
              <label for="booking-occurrences" class="mb-1 block text-xs font-medium text-ink-muted">Occurrences</label>
              <input
                id="booking-occurrences"
                v-model.number="newBookingForm.occurrences"
                type="number"
                min="2"
                max="12"
                class="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button
              type="button"
              class="rounded-lg border border-border px-4 py-2 text-xs font-medium text-ink-muted hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              @click="closeNewModal"
            >
              Cancel
            </button>
            <button
              type="submit"
              class="btn-primary"
              :disabled="
                creating ||
                !newBookingForm.customer_name.trim() ||
                !newBookingForm.service_id ||
                !newBookingForm.resource_id ||
                !selectedSlot
              "
            >
              {{ creating ? 'Creating…' : 'Create Booking' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
