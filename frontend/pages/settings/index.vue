<script setup lang="ts">
import {
  Building2,
  Calendar,
  CreditCard,
  GitBranch,
  Loader2,
  Lock,
  Mail,
  MessageCircle,
  Phone,
  Plus,
  RefreshCw,
  Save,
  ShieldCheck,
  Trash2,
  UserPlus,
  Users,
} from 'lucide-vue-next'
import { useAuthStore } from '~/stores/auth'

type SettingsTab = 'profile' | 'branches' | 'team' | 'roles' | 'billing'

const authStore = useAuthStore()
const activeTab = ref<SettingsTab>('profile')

const tabs: { id: SettingsTab; label: string; icon: Component }[] = [
  { id: 'profile', label: 'Business Profile', icon: Building2 },
  { id: 'branches', label: 'Branches', icon: GitBranch },
  { id: 'team', label: 'Team & Roles', icon: Users },
  { id: 'roles', label: 'Roles & Permissions', icon: ShieldCheck },
  { id: 'billing', label: 'Channels & Usage', icon: CreditCard },
]

interface BusinessProfile {
  id: string
  tenant_id: string
  industry: string | null
  greeting: string | null
  tone: string
  escalation_email: string | null
  business_hours_json: Record<string, unknown>
}

interface TenantMe {
  id: string
  name: string
  slug: string
  plan: string
  status: string
  business_profile?: BusinessProfile | null
}

interface Branch {
  id: string
  tenant_id: string
  name: string
  timezone: string
  address: string | null
  is_default: boolean
  created_at: string
}

interface TenantUser {
  id: string
  email: string
  full_name?: string | null
  role: 'owner' | 'admin' | 'staff' | string
  branch_id?: string | null
  is_active: boolean
  created_at?: string
}

type PermissionAction = 'view' | 'create' | 'edit' | 'delete'
type PermissionModuleKey =
  | 'inbox'
  | 'bookings'
  | 'customers'
  | 'knowledge'
  | 'catalogue'
  | 'analytics'
  | 'settings'

type RolePermissionsMatrix = Record<PermissionModuleKey, Record<PermissionAction, boolean>>

interface RoleItem {
  id: string
  name: string
  slug: string
  description?: string | null
  is_system: boolean
  permissions: RolePermissionsMatrix
}

interface AuditEvent {
  id: string
  timestamp: string
  actor: string
  action: string
  resource: string
  status: 'success' | 'warning' | 'error'
}

const FALLBACK_AUDIT_EVENTS: AuditEvent[] = [
  {
    id: 'evt-1',
    timestamp: '2026-12-16 11:42 UTC',
    actor: 'owner@acmedental.example.com',
    action: 'Updated AI Receptionist Prompt',
    resource: 'ai-config/default',
    status: 'success',
  },
  {
    id: 'evt-2',
    timestamp: '2026-12-16 10:15 UTC',
    actor: 'system:webhook',
    action: 'Verified WhatsApp Business Webhook',
    resource: 'channel/whatsapp',
    status: 'success',
  },
  {
    id: 'evt-3',
    timestamp: '2026-12-15 17:30 UTC',
    actor: 'admin@acmedental.example.com',
    action: 'Escalation Rule Threshold Modified',
    resource: 'policies/escalation',
    status: 'warning',
  },
  {
    id: 'evt-4',
    timestamp: '2026-12-15 09:05 UTC',
    actor: 'system:dns-check',
    action: 'Email Forwarding DNS Pending',
    resource: 'channel/email',
    status: 'warning',
  },
]

interface TenantUsage {
  plan: string
  status?: string
  billing_period?: string
  conversations_used: number
  conversations_limit: number
  ai_messages_used?: number
  ai_messages_limit?: number
  seats_used?: number
  seats_limit?: number
}

const FALLBACK_USAGE: TenantUsage = {
  plan: 'Pro',
  status: 'Active',
  billing_period: 'Dec 1 – Dec 31, 2026',
  conversations_used: 1420,
  conversations_limit: 5000,
  ai_messages_used: 4890,
  ai_messages_limit: 20000,
  seats_used: 6,
  seats_limit: 15,
}

const { apiFetch } = useApi()
const auditEvents = ref<AuditEvent[]>(FALLBACK_AUDIT_EVENTS)
const auditLoading = ref(true)
const auditUsingFallback = ref(false)

const usage = ref<TenantUsage>(FALLBACK_USAGE)
const usageLoading = ref(true)
const usageUsingFallback = ref(false)

async function loadUsage() {
  usageLoading.value = true
  usageUsingFallback.value = false
  try {
    const data = await apiFetch<TenantUsage>('/tenants/me/usage')
    if (data && typeof data.conversations_used === 'number') {
      usage.value = data
    } else {
      usage.value = FALLBACK_USAGE
      usageUsingFallback.value = true
    }
  } catch {
    usage.value = FALLBACK_USAGE
    usageUsingFallback.value = true
  } finally {
    usageLoading.value = false
  }
}

function usagePercent(used: number, limit: number) {
  if (!limit || limit <= 0) return 0
  return Math.min(100, Math.round((used / limit) * 100))
}

async function loadAuditEvents() {
  auditLoading.value = true
  auditUsingFallback.value = false
  try {
    const data = await apiFetch<AuditEvent[] | { items?: AuditEvent[] }>('/audit-events')
    const items = Array.isArray(data) ? data : (data.items ?? [])
    auditEvents.value = items.length ? items : FALLBACK_AUDIT_EVENTS
  } catch {
    auditEvents.value = FALLBACK_AUDIT_EVENTS
    auditUsingFallback.value = true
  } finally {
    auditLoading.value = false
  }
}

const editingChannel = ref<string | null>(null)
const channelSaving = ref(false)
const channelMessage = ref<string | null>(null)
const channelForm = reactive<{
  is_enabled: boolean
  config: Record<string, string>
}>({
  is_enabled: false,
  config: {},
})

async function fetchChannels() {
  try {
    const data = await apiFetch<Array<{ channel: string; is_enabled: boolean; config: Record<string, string> }>>('/tenants/me/channels')
    for (const item of data) {
      const target = channels.value.find((c) => c.key === item.channel)
      if (target) {
        target.is_enabled = item.is_enabled
        target.config = item.config || {}
        target.status = item.is_enabled ? 'success' : 'neutral'
        target.statusLabel = item.is_enabled ? 'Connected' : 'Not configured'
      }
    }
  } catch {
    // Keep defaults if offline
  }
}

function openChannelConfig(ch: { key: string; is_enabled?: boolean; config?: Record<string, string> }) {
  editingChannel.value = editingChannel.value === ch.key ? null : ch.key
  channelMessage.value = null
  channelForm.is_enabled = Boolean(ch.is_enabled)
  channelForm.config = { ...(ch.config || {}) }
}

async function saveChannelConfig(channelKey: string) {
  channelSaving.value = true
  channelMessage.value = null
  try {
    const updated = await apiFetch<{ channel: string; is_enabled: boolean; config: Record<string, string> }>(
      `/tenants/me/channels/${channelKey}`,
      {
        method: 'PUT',
        body: {
          is_enabled: channelForm.is_enabled,
          config: channelForm.config,
        },
      },
    )
    const target = channels.value.find((c) => c.key === channelKey)
    if (target) {
      target.is_enabled = updated.is_enabled
      target.config = updated.config || {}
      target.status = updated.is_enabled ? 'success' : 'neutral'
      target.statusLabel = updated.is_enabled ? 'Connected' : 'Not configured'
    }
    channelMessage.value = `${channelKey.toUpperCase()} configuration saved.`
    editingChannel.value = null
  } catch (err: unknown) {
    const apiMsg = (err as { data?: { error?: { message?: string } } })?.data?.error?.message
    channelMessage.value = apiMsg || (err instanceof Error ? err.message : 'Failed to save channel.')
  } finally {
    channelSaving.value = false
  }
}

onMounted(() => {
  fetchChannels()
  fetchGoogleCalendarStatus()
  loadTenantProfile()
  loadBranches()
  loadUsers()
  loadAuditEvents()
  loadUsage()
  loadBillingPlans()
  loadSubscription()
})

interface BillingPlan {
  id: string
  name: string
  price?: number | string
  interval?: string
  features?: string[]
}

interface BillingSubscription {
  plan: string
  status?: string
  current_period_end?: string
}

const DEFAULT_BILLING_PLANS: BillingPlan[] = [
  { id: 'starter', name: 'Starter' },
  { id: 'pro', name: 'Pro' },
  { id: 'enterprise', name: 'Enterprise' },
]

const billingPlans = ref<BillingPlan[]>(DEFAULT_BILLING_PLANS)
const subscription = ref<BillingSubscription | null>(null)
const billingLoading = ref(false)
const checkoutLoadingPlan = ref<string | null>(null)
const billingMessage = ref<string | null>(null)
const billingError = ref<string | null>(null)

const currentPlanName = computed(() => {
  const raw = subscription.value?.plan || usage.value.plan || 'starter'
  return raw.charAt(0).toUpperCase() + raw.slice(1)
})

async function loadBillingPlans() {
  billingLoading.value = true
  try {
    const res = await apiFetch<BillingPlan[] | { plans?: BillingPlan[] }>('/billing/plans')
    const list = Array.isArray(res) ? res : res?.plans
    if (Array.isArray(list) && list.length > 0) {
      billingPlans.value = list
    }
  } catch {
    // Keep default plans if endpoint is unavailable
  } finally {
    billingLoading.value = false
  }
}

async function loadSubscription() {
  try {
    const res = await apiFetch<BillingSubscription | { subscription?: BillingSubscription }>('/billing/subscription')
    const sub = 'subscription' in res && res.subscription ? res.subscription : (res as BillingSubscription)
    if (sub && sub.plan) {
      subscription.value = sub
    }
  } catch {
    // Fallback to usage.plan
  }
}

async function upgradePlan(planId: string) {
  checkoutLoadingPlan.value = planId
  billingMessage.value = null
  billingError.value = null
  try {
    const res = await apiFetch<{ checkout_url?: string; plan?: string }>('/billing/checkout', {
      method: 'POST',
      body: { plan: planId },
    })
    if (res?.checkout_url && /^https?:\/\//i.test(res.checkout_url)) {
      window.location.href = res.checkout_url
      return
    }
    await loadSubscription()
    const planLabel = billingPlans.value.find((p) => p.id === planId)?.name || planId
    billingMessage.value = `Plan updated to ${planLabel}.`
  } catch (err) {
    const apiMsg = (err as { data?: { error?: { message?: string } } })?.data?.error?.message
    billingError.value = apiMsg || (err instanceof Error ? err.message : 'Failed to update plan.')
  } finally {
    checkoutLoadingPlan.value = null
  }
}

const googleCalendarConnected = ref(false)
const googleCalendarLoading = ref(false)
const googleCalendarActionLoading = ref(false)
const googleCalendarMessage = ref<string | null>(null)

async function fetchGoogleCalendarStatus() {
  googleCalendarLoading.value = true
  try {
    const res = await apiFetch<{ connected: boolean }>('/integrations/google-calendar/status')
    googleCalendarConnected.value = Boolean(res?.connected)
  } catch {
    googleCalendarConnected.value = false
  } finally {
    googleCalendarLoading.value = false
  }
}

async function connectGoogleCalendar() {
  googleCalendarActionLoading.value = true
  googleCalendarMessage.value = null
  try {
    const res = await apiFetch<{ auth_url: string }>('/integrations/google-calendar/auth-url')
    if (res?.auth_url) {
      window.open(res.auth_url, '_blank', 'noopener,noreferrer')
    }
  } catch (err: unknown) {
    const apiMsg = (err as { data?: { detail?: string } })?.data?.detail
    googleCalendarMessage.value = apiMsg || (err instanceof Error ? err.message : 'Failed to start Google Calendar connection.')
  } finally {
    googleCalendarActionLoading.value = false
  }
}

async function disconnectGoogleCalendar() {
  googleCalendarActionLoading.value = true
  googleCalendarMessage.value = null
  try {
    await apiFetch('/integrations/google-calendar', { method: 'DELETE' })
    googleCalendarConnected.value = false
    googleCalendarMessage.value = 'Google Calendar disconnected.'
  } catch (err: unknown) {
    const apiMsg = (err as { data?: { detail?: string } })?.data?.detail
    googleCalendarMessage.value = apiMsg || (err instanceof Error ? err.message : 'Failed to disconnect Google Calendar.')
  } finally {
    googleCalendarActionLoading.value = false
  }
}

function auditBadgeVariant(status: AuditEvent['status']) {
  if (status === 'success') return 'confirmed' as const
  if (status === 'warning') return 'escalated' as const
  return 'sync-failed' as const
}

// --- Business Profile ---
const profileLoading = ref(true)
const profileSaving = ref(false)
const profileSuccess = ref<string | null>(null)
const profileError = ref<string | null>(null)

const profile = reactive({
  businessName: '',
  industry: 'Healthcare & Clinics',
  tone: 'warm',
  greeting: '',
  escalationEmail: '',
  hours: 'Mon–Fri, 8:00 AM – 6:00 PM',
})

const industries = [
  'Healthcare & Clinics',
  'Dental Practice',
  'Salon & Spa',
  'Legal & Consulting',
  'Home Services',
  'Hospitality & Restaurants',
  'Other',
]

const tones = [
  { value: 'warm', label: 'Warm & Friendly' },
  { value: 'professional', label: 'Professional & Formal' },
  { value: 'concise', label: 'Concise & Direct' },
]

async function loadTenantProfile() {
  profileLoading.value = true
  profileError.value = null
  try {
    const data = await apiFetch<TenantMe>('/tenants/me')
    if (data) {
      profile.businessName = data.name || ''
      const bp = data.business_profile
      if (bp) {
        if (bp.industry) profile.industry = bp.industry
        if (bp.tone) profile.tone = bp.tone
        if (bp.greeting) profile.greeting = bp.greeting
        if (bp.escalation_email) profile.escalationEmail = bp.escalation_email
        const hoursSummary =
          (bp.business_hours_json?.summary as string | undefined) ||
          (bp.business_hours_json?.hours as string | undefined)
        if (hoursSummary) profile.hours = hoursSummary
      }
    }
  } catch (err: unknown) {
    profileError.value =
      err instanceof Error ? err.message : 'Unable to load business profile.'
  } finally {
    profileLoading.value = false
  }
}

async function saveProfile() {
  profileSaving.value = true
  profileSuccess.value = null
  profileError.value = null
  try {
    await apiFetch('/tenants/me/profile', {
      method: 'PATCH',
      body: {
        industry: profile.industry || null,
        tone: profile.tone,
        greeting: profile.greeting.trim() || null,
        escalation_email: profile.escalationEmail.trim() || null,
        business_hours_json: {
          summary: profile.hours.trim(),
        },
      },
    })
    profileSuccess.value = 'Business profile saved.'
  } catch (err: unknown) {
    const apiMsg = (err as { data?: { error?: { message?: string } } })?.data?.error?.message
    profileError.value =
      apiMsg || (err instanceof Error ? err.message : 'Failed to save business profile.')
  } finally {
    profileSaving.value = false
  }
}

// --- Branches ---
const branches = ref<Branch[]>([])
const branchesLoading = ref(true)
const branchCreating = ref(false)
const branchError = ref<string | null>(null)
const branchSuccess = ref<string | null>(null)

const newBranch = reactive({
  name: '',
  timezone: 'America/New_York',
  address: '',
  is_default: false,
})

const timezones = [
  'America/New_York',
  'America/Chicago',
  'America/Denver',
  'America/Los_Angeles',
  'Europe/London',
  'Europe/Berlin',
  'Asia/Dubai',
  'Asia/Singapore',
  'Australia/Sydney',
  'UTC',
]

async function loadBranches() {
  branchesLoading.value = true
  branchError.value = null
  try {
    const data = await apiFetch<Branch[]>('/tenants/me/branches')
    branches.value = Array.isArray(data) ? data : []
  } catch (err: unknown) {
    branchError.value = err instanceof Error ? err.message : 'Failed to load branches.'
  } finally {
    branchesLoading.value = false
  }
}

async function createBranch() {
  if (!newBranch.name.trim()) {
    branchError.value = 'Branch name is required.'
    return
  }
  branchCreating.value = true
  branchError.value = null
  branchSuccess.value = null
  try {
    const created = await apiFetch<Branch>('/tenants/me/branches', {
      method: 'POST',
      body: {
        name: newBranch.name.trim(),
        timezone: newBranch.timezone,
        address: newBranch.address.trim() || null,
        is_default: newBranch.is_default,
      },
    })
    if (created) {
      branches.value.push(created)
    } else {
      await loadBranches()
    }
    newBranch.name = ''
    newBranch.address = ''
    newBranch.is_default = false
    branchSuccess.value = 'Branch created.'
  } catch (err: unknown) {
    branchError.value = err instanceof Error ? err.message : 'Failed to create branch.'
  } finally {
    branchCreating.value = false
  }
}

// --- Team & Roles ---
const users = ref<TenantUser[]>([])
const usersLoading = ref(true)
const userCreating = ref(false)
const updatingUserId = ref<string | null>(null)
const teamError = ref<string | null>(null)
const teamSuccess = ref<string | null>(null)

const newUser = reactive({
  full_name: '',
  email: '',
  role: 'staff' as string,
  branch_id: '' as string,
  password: '',
})

async function loadUsers() {
  usersLoading.value = true
  teamError.value = null
  try {
    const data = await apiFetch<TenantUser[] | { items?: TenantUser[] }>('/tenants/me/users')
    users.value = Array.isArray(data) ? data : (data?.items ?? [])
  } catch (err: unknown) {
    teamError.value = err instanceof Error ? err.message : 'Failed to load team members.'
  } finally {
    usersLoading.value = false
  }
}

async function inviteUser() {
  if (!newUser.email.trim()) {
    teamError.value = 'Email is required.'
    return
  }
  userCreating.value = true
  teamError.value = null
  teamSuccess.value = null
  try {
    const created = await apiFetch<TenantUser>('/tenants/me/users', {
      method: 'POST',
      body: {
        email: newUser.email.trim(),
        full_name: newUser.full_name.trim() || undefined,
        role: newUser.role,
        branch_id: newUser.branch_id || null,
        ...(newUser.password ? { password: newUser.password } : {}),
      },
    })
    if (created) {
      users.value.push(created)
    } else {
      await loadUsers()
    }
    newUser.full_name = ''
    newUser.email = ''
    newUser.role = 'staff'
    newUser.branch_id = ''
    newUser.password = ''
    teamSuccess.value = 'Team member added.'
  } catch (err: unknown) {
    teamError.value = err instanceof Error ? err.message : 'Failed to add team member.'
  } finally {
    userCreating.value = false
  }
}

async function updateUser(
  user: TenantUser,
  patch: { role?: string; is_active?: boolean; branch_id?: string | null }
) {
  updatingUserId.value = user.id
  teamError.value = null
  teamSuccess.value = null
  try {
    const updated = await apiFetch<TenantUser>(`/tenants/me/users/${user.id}`, {
      method: 'PATCH',
      body: patch,
    })
    const idx = users.value.findIndex((u) => u.id === user.id)
    if (idx !== -1) {
      users.value[idx] = updated ? updated : { ...users.value[idx], ...patch }
    }
    teamSuccess.value = 'Team member updated.'
  } catch (err: unknown) {
    teamError.value = err instanceof Error ? err.message : 'Failed to update team member.'
  } finally {
    updatingUserId.value = null
  }
}

// --- Roles & Permissions ---
const permissionModules: { key: PermissionModuleKey; label: string; description: string }[] = [
  { key: 'inbox', label: 'Inbox', description: 'Live conversations, handoffs & messaging' },
  { key: 'bookings', label: 'Bookings', description: 'Appointments, calendar & scheduling' },
  { key: 'customers', label: 'Customers', description: 'Customer profiles & interaction history' },
  { key: 'knowledge', label: 'Knowledge', description: 'AI knowledge base & FAQ documents' },
  { key: 'catalogue', label: 'Catalogue', description: 'Services, pricing & durations' },
  { key: 'analytics', label: 'Analytics', description: 'Reports, usage & performance metrics' },
  { key: 'settings', label: 'Settings', description: 'Business profile, branches, team & billing' },
]

const permissionActions: { key: PermissionAction; label: string }[] = [
  { key: 'view', label: 'View' },
  { key: 'create', label: 'Create' },
  { key: 'edit', label: 'Edit' },
  { key: 'delete', label: 'Delete' },
]

function createEmptyMatrix(defaultValue = false): RolePermissionsMatrix {
  return {
    inbox: { view: defaultValue, create: defaultValue, edit: defaultValue, delete: defaultValue },
    bookings: { view: defaultValue, create: defaultValue, edit: defaultValue, delete: defaultValue },
    customers: { view: defaultValue, create: defaultValue, edit: defaultValue, delete: defaultValue },
    knowledge: { view: defaultValue, create: defaultValue, edit: defaultValue, delete: defaultValue },
    catalogue: { view: defaultValue, create: defaultValue, edit: defaultValue, delete: defaultValue },
    analytics: { view: defaultValue, create: defaultValue, edit: defaultValue, delete: defaultValue },
    settings: { view: defaultValue, create: defaultValue, edit: defaultValue, delete: defaultValue },
  }
}

const defaultSystemRoles: RoleItem[] = [
  {
    id: 'role-owner',
    name: 'Owner',
    slug: 'owner',
    description: 'Full access to all workspace modules and billing.',
    is_system: true,
    permissions: createEmptyMatrix(true),
  },
  {
    id: 'role-admin',
    name: 'Admin',
    slug: 'admin',
    description: 'Manage operations, team members, and settings.',
    is_system: true,
    permissions: {
      ...createEmptyMatrix(true),
      settings: { view: true, create: true, edit: true, delete: false },
    },
  },
  {
    id: 'role-staff',
    name: 'Staff',
    slug: 'staff',
    description: 'Handle day-to-day inbox conversations and bookings.',
    is_system: true,
    permissions: {
      inbox: { view: true, create: true, edit: true, delete: false },
      bookings: { view: true, create: true, edit: true, delete: false },
      customers: { view: true, create: true, edit: true, delete: false },
      knowledge: { view: true, create: false, edit: false, delete: false },
      catalogue: { view: true, create: false, edit: false, delete: false },
      analytics: { view: true, create: false, edit: false, delete: false },
      settings: { view: false, create: false, edit: false, delete: false },
    },
  },
]

const roles = ref<RoleItem[]>(structuredClone(defaultSystemRoles))
const rolesLoading = ref(false)
const selectedRoleId = ref<string>(defaultSystemRoles[0].id)
const editableMatrix = ref<RolePermissionsMatrix>(
  structuredClone(defaultSystemRoles[0].permissions)
)
const roleSaving = ref(false)
const roleDeleting = ref(false)
const roleCreating = ref(false)
const showCreateRoleForm = ref(false)
const newRoleForm = reactive({
  name: '',
  description: '',
})
const rolesError = ref<string | null>(null)
const rolesSuccess = ref<string | null>(null)

const isSuperAdmin = computed(() => authStore.user?.role === 'super_admin')
const canManageCustomRoles = computed(() =>
  ['super_admin', 'owner', 'admin'].includes(authStore.user?.role ?? '')
)
const selectedRole = computed(
  () => roles.value.find((r) => r.id === selectedRoleId.value) ?? null
)
const canEditSelectedRole = computed(() => {
  if (!selectedRole.value) return false
  if (selectedRole.value.is_system) return isSuperAdmin.value
  return canManageCustomRoles.value
})
const canDeleteSelectedRole = computed(() => {
  if (!selectedRole.value) return false
  if (selectedRole.value.is_system) return isSuperAdmin.value
  return canManageCustomRoles.value
})

function selectRole(role: RoleItem) {
  selectedRoleId.value = role.id
  editableMatrix.value = structuredClone(role.permissions)
  rolesError.value = null
  rolesSuccess.value = null
}

async function loadRoles() {
  rolesLoading.value = true
  rolesError.value = null
  try {
    const data = await apiFetch<RoleItem[] | { items?: RoleItem[] }>('/tenants/me/roles')
    const list = Array.isArray(data) ? data : (data?.items ?? [])
    if (list.length) {
      roles.value = list
      const current = list.find((r) => r.id === selectedRoleId.value) ?? list[0]
      selectRole(current)
    }
  } catch {
    // Fallback to built-in system roles if custom roles endpoint is not yet enabled
    if (!roles.value.length) {
      roles.value = structuredClone(defaultSystemRoles)
      selectRole(roles.value[0])
    }
  } finally {
    rolesLoading.value = false
  }
}

async function createCustomRole() {
  if (!newRoleForm.name.trim()) {
    rolesError.value = 'Role name is required.'
    return
  }
  roleCreating.value = true
  rolesError.value = null
  rolesSuccess.value = null
  const slug = newRoleForm.name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_|_$/g, '')
  const payload = {
    name: newRoleForm.name.trim(),
    slug,
    description: newRoleForm.description.trim() || undefined,
    permissions: createEmptyMatrix(false),
  }
  try {
    const created = await apiFetch<RoleItem>('/tenants/me/roles', {
      method: 'POST',
      body: payload,
    })
    const roleItem: RoleItem = created ?? {
      id: `custom-${Date.now()}`,
      name: payload.name,
      slug: payload.slug,
      description: payload.description ?? null,
      is_system: false,
      permissions: payload.permissions,
    }
    roles.value.push(roleItem)
    selectRole(roleItem)
    newRoleForm.name = ''
    newRoleForm.description = ''
    showCreateRoleForm.value = false
    rolesSuccess.value = `Custom role "${roleItem.name}" created.`
  } catch (err: unknown) {
    rolesError.value = err instanceof Error ? err.message : 'Failed to create custom role.'
  } finally {
    roleCreating.value = false
  }
}

async function saveRolePermissions() {
  if (!selectedRole.value || !canEditSelectedRole.value) return
  roleSaving.value = true
  rolesError.value = null
  rolesSuccess.value = null
  try {
    const updated = await apiFetch<RoleItem>(`/tenants/me/roles/${selectedRole.value.id}`, {
      method: 'PATCH',
      body: { permissions: editableMatrix.value },
    })
    const idx = roles.value.findIndex((r) => r.id === selectedRole.value?.id)
    if (idx !== -1) {
      roles.value[idx] = updated ?? {
        ...roles.value[idx],
        permissions: structuredClone(editableMatrix.value),
      }
    }
    rolesSuccess.value = `Permissions updated for ${selectedRole.value.name}.`
  } catch (err: unknown) {
    rolesError.value = err instanceof Error ? err.message : 'Failed to save permissions.'
  } finally {
    roleSaving.value = false
  }
}

async function deleteCustomRole() {
  if (!selectedRole.value || !canDeleteSelectedRole.value) return
  const target = selectedRole.value
  roleDeleting.value = true
  rolesError.value = null
  rolesSuccess.value = null
  try {
    await apiFetch(`/tenants/me/roles/${target.id}`, { method: 'DELETE' })
    roles.value = roles.value.filter((r) => r.id !== target.id)
    if (roles.value.length) {
      selectRole(roles.value[0])
    }
    rolesSuccess.value = `Role "${target.name}" deleted.`
  } catch (err: unknown) {
    rolesError.value = err instanceof Error ? err.message : 'Failed to delete role.'
  } finally {
    roleDeleting.value = false
  }
}

const channels = ref<
  Array<{
    key: string
    name: string
    identifier: string
    status: 'success' | 'neutral' | 'ai-active' | 'pending-sync'
    statusLabel: string
    icon: typeof MessageCircle
    is_enabled: boolean
    config: Record<string, string>
  }>
>([
  {
    key: 'whatsapp',
    name: 'WhatsApp Business',
    identifier: 'WhatsApp Cloud API',
    status: 'neutral',
    statusLabel: 'Not configured',
    icon: MessageCircle,
    is_enabled: false,
    config: {},
  },
  {
    key: 'sms',
    name: 'SMS (Twilio)',
    identifier: 'Twilio Programmable SMS',
    status: 'neutral',
    statusLabel: 'Not configured',
    icon: Phone,
    is_enabled: false,
    config: {},
  },
  {
    key: 'email',
    name: 'Email Forwarding',
    identifier: 'SMTP / SendGrid',
    status: 'neutral',
    statusLabel: 'Not configured',
    icon: Mail,
    is_enabled: false,
    config: {},
  },
])
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">Settings</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Manage your business profile, branches, team roles, and connected channels.
        </p>
      </div>
    </div>

    <!-- Tabs -->
    <div class="border-b border-border">
      <nav class="-mb-px flex gap-6 overflow-x-auto" aria-label="Settings sections">
        <button
          v-for="tab in tabs"
          :key="tab.id"
          type="button"
          class="flex items-center gap-2 whitespace-nowrap border-b-2 px-1 py-3 text-sm font-medium transition-colors"
          :class="
            activeTab === tab.id
              ? 'border-accent text-accent'
              : 'border-transparent text-ink-muted hover:border-border hover:text-ink'
          "
          @click="activeTab = tab.id"
        >
          <component :is="tab.icon" class="h-4 w-4" aria-hidden="true" />
          {{ tab.label }}
        </button>
        <NuxtLink
          to="/catalogue/services"
          class="flex items-center gap-2 whitespace-nowrap border-b-2 border-transparent px-1 py-3 text-sm font-medium text-ink-muted transition-colors hover:border-border hover:text-ink"
        >
          Services
        </NuxtLink>
        <NuxtLink
          to="/catalogue/resources"
          class="flex items-center gap-2 whitespace-nowrap border-b-2 border-transparent px-1 py-3 text-sm font-medium text-ink-muted transition-colors hover:border-border hover:text-ink"
        >
          Resources
        </NuxtLink>
      </nav>
    </div>

    <!-- Tab 1: Business Profile -->
    <section v-if="activeTab === 'profile'" class="card p-6 space-y-5">
      <div class="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex items-center gap-2">
          <Building2 class="h-4 w-4 text-accent" aria-hidden="true" />
          <div>
            <h2 class="text-sm font-semibold text-ink">Business Profile</h2>
            <p class="text-xs text-ink-subtle">
              Configure your AI receptionist persona, escalation contact, and operating hours.
            </p>
          </div>
        </div>
        <button
          type="button"
          class="btn-primary"
          :disabled="profileSaving || profileLoading"
          @click="saveProfile"
        >
          <Loader2 v-if="profileSaving" class="h-4 w-4 animate-spin" aria-hidden="true" />
          <Save v-else class="h-4 w-4" aria-hidden="true" />
          {{ profileSaving ? 'Saving...' : 'Save Profile' }}
        </button>
      </div>

      <div
        v-if="profileError"
        class="rounded-lg border border-status-error/30 bg-status-error/10 px-4 py-3 text-sm text-status-error"
      >
        {{ profileError }}
      </div>
      <div
        v-if="profileSuccess"
        class="rounded-lg border border-status-active/30 bg-status-active/10 px-4 py-3 text-sm text-status-active"
      >
        {{ profileSuccess }}
      </div>

      <div v-if="profileLoading" class="flex items-center gap-2 py-8 text-sm text-ink-muted">
        <Loader2 class="h-4 w-4 animate-spin" aria-hidden="true" />
        Loading business profile...
      </div>

      <div v-else class="grid grid-cols-1 gap-5 md:grid-cols-2">
        <div>
          <label for="biz-name" class="block text-sm font-medium text-ink">Business Name</label>
          <input
            id="biz-name"
            v-model="profile.businessName"
            type="text"
            disabled
            class="input-field mt-1.5 opacity-70 cursor-not-allowed"
          />
        </div>

        <div>
          <label for="biz-industry" class="block text-sm font-medium text-ink">Industry</label>
          <select id="biz-industry" v-model="profile.industry" class="input-field mt-1.5">
            <option v-for="ind in industries" :key="ind" :value="ind">{{ ind }}</option>
          </select>
        </div>

        <div>
          <label for="biz-tone" class="block text-sm font-medium text-ink">AI Receptionist Tone</label>
          <select id="biz-tone" v-model="profile.tone" class="input-field mt-1.5">
            <option v-for="t in tones" :key="t.value" :value="t.value">{{ t.label }}</option>
          </select>
        </div>

        <div>
          <label for="biz-escalation-email" class="block text-sm font-medium text-ink">
            Escalation Email
          </label>
          <input
            id="biz-escalation-email"
            v-model="profile.escalationEmail"
            type="email"
            placeholder="frontdesk@example.com"
            class="input-field mt-1.5"
          />
        </div>

        <div class="md:col-span-2">
          <label for="biz-hours" class="block text-sm font-medium text-ink">Business Hours</label>
          <input
            id="biz-hours"
            v-model="profile.hours"
            type="text"
            placeholder="Mon–Fri, 8:00 AM – 6:00 PM"
            class="input-field mt-1.5"
          />
        </div>

        <div class="md:col-span-2">
          <label for="biz-greeting" class="block text-sm font-medium text-ink">AI Greeting</label>
          <textarea
            id="biz-greeting"
            v-model="profile.greeting"
            rows="3"
            placeholder="Hello! Thank you for reaching out. How can I help you today?"
            class="input-field mt-1.5"
          />
        </div>
      </div>
    </section>

    <!-- Tab 2: Branches -->
    <div v-else-if="activeTab === 'branches'" class="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <section class="card p-6 space-y-4 lg:col-span-2">
        <div class="flex items-center justify-between border-b border-border pb-3">
          <div class="flex items-center gap-2">
            <GitBranch class="h-4 w-4 text-accent" aria-hidden="true" />
            <h2 class="text-sm font-semibold text-ink">Branches</h2>
          </div>
          <button
            type="button"
            class="btn-secondary"
            :disabled="branchesLoading"
            @click="loadBranches"
          >
            <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': branchesLoading }" aria-hidden="true" />
            Refresh
          </button>
        </div>

        <div v-if="branchesLoading" class="flex items-center gap-2 py-6 text-sm text-ink-muted">
          <Loader2 class="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading branches...
        </div>

        <div v-else-if="!branches.length" class="py-6 text-sm text-ink-muted">
          No branches configured yet. Create your first branch on the right.
        </div>

        <ul v-else class="divide-y divide-border">
          <li
            v-for="branch in branches"
            :key="branch.id"
            class="flex items-center justify-between gap-4 py-3.5 first:pt-0 last:pb-0"
          >
            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <p class="truncate text-sm font-medium text-ink">{{ branch.name }}</p>
                <UiStatusBadge v-if="branch.is_default" variant="confirmed" label="Default" />
              </div>
              <p class="truncate text-xs text-ink-subtle">
                {{ branch.timezone }}
                <span v-if="branch.address"> · {{ branch.address }}</span>
              </p>
            </div>
          </li>
        </ul>
      </section>

      <section class="card p-6 space-y-4">
        <div class="flex items-center gap-2 border-b border-border pb-3">
          <Plus class="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 class="text-sm font-semibold text-ink">Add Branch</h2>
        </div>

        <div
          v-if="branchError"
          class="rounded-lg border border-status-error/30 bg-status-error/10 px-3 py-2 text-xs text-status-error"
        >
          {{ branchError }}
        </div>
        <div
          v-if="branchSuccess"
          class="rounded-lg border border-status-active/30 bg-status-active/10 px-3 py-2 text-xs text-status-active"
        >
          {{ branchSuccess }}
        </div>

        <form class="space-y-4" @submit.prevent="createBranch">
          <div>
            <label for="branch-name" class="block text-sm font-medium text-ink">Branch Name</label>
            <input
              id="branch-name"
              v-model="newBranch.name"
              type="text"
              required
              placeholder="Downtown Clinic"
              class="input-field mt-1.5"
            />
          </div>
          <div>
            <label for="branch-tz" class="block text-sm font-medium text-ink">Timezone</label>
            <select id="branch-tz" v-model="newBranch.timezone" class="input-field mt-1.5">
              <option v-for="tz in timezones" :key="tz" :value="tz">{{ tz }}</option>
            </select>
          </div>
          <div>
            <label for="branch-addr" class="block text-sm font-medium text-ink">Address</label>
            <input
              id="branch-addr"
              v-model="newBranch.address"
              type="text"
              placeholder="123 Main St, Suite 200"
              class="input-field mt-1.5"
            />
          </div>
          <label class="flex items-center gap-2 text-sm text-ink">
            <input v-model="newBranch.is_default" type="checkbox" class="rounded border-border" />
            Set as default branch
          </label>
          <button type="submit" class="btn-primary w-full justify-center" :disabled="branchCreating">
            <Loader2 v-if="branchCreating" class="h-4 w-4 animate-spin" aria-hidden="true" />
            <Plus v-else class="h-4 w-4" aria-hidden="true" />
            {{ branchCreating ? 'Creating...' : 'Create Branch' }}
          </button>
        </form>
      </section>
    </div>

    <!-- Tab 3: Team & Roles -->
    <div v-else-if="activeTab === 'team'" class="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <section class="card overflow-hidden lg:col-span-2">
        <div class="flex items-center justify-between border-b border-border px-6 py-4">
          <div class="flex items-center gap-2">
            <Users class="h-4 w-4 text-accent" aria-hidden="true" />
            <div>
              <h2 class="text-sm font-semibold text-ink">Team &amp; Roles</h2>
              <p class="text-xs text-ink-subtle">Manage staff access and permissions</p>
            </div>
          </div>
          <button
            type="button"
            class="btn-secondary"
            :disabled="usersLoading"
            @click="loadUsers"
          >
            <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': usersLoading }" aria-hidden="true" />
            Refresh
          </button>
        </div>

        <div v-if="usersLoading" class="flex items-center gap-2 p-6 text-sm text-ink-muted">
          <Loader2 class="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading team members...
        </div>

        <div v-else-if="!users.length" class="p-6 text-sm text-ink-muted">
          No team members found.
        </div>

        <div v-else class="overflow-x-auto">
          <table class="min-w-full divide-y divide-border text-left text-sm">
            <thead class="bg-surface-subtle text-xs font-medium uppercase tracking-wider text-ink-subtle">
              <tr>
                <th scope="col" class="px-6 py-3">Member</th>
                <th scope="col" class="px-6 py-3">Role</th>
                <th scope="col" class="px-6 py-3">Branch Access</th>
                <th scope="col" class="px-6 py-3">Status</th>
                <th scope="col" class="px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-border bg-surface">
              <tr v-for="user in users" :key="user.id" class="hover:bg-surface-subtle/60">
                <td class="px-6 py-3.5">
                  <p class="font-medium text-ink">{{ user.full_name || user.email }}</p>
                  <p v-if="user.full_name" class="text-xs text-ink-subtle">{{ user.email }}</p>
                </td>
                <td class="px-6 py-3.5">
                  <select
                    :value="user.role"
                    :disabled="user.role === 'owner' || updatingUserId === user.id"
                    aria-label="Member role"
                    class="input-field py-1 text-xs"
                    @change="updateUser(user, { role: ($event.target as HTMLSelectElement).value })"
                  >
                    <option value="owner" disabled>Owner</option>
                    <option value="admin">Admin</option>
                    <option value="staff">Staff</option>
                    <option
                      v-for="customRole in roles.filter((r) => !r.is_system)"
                      :key="customRole.id"
                      :value="customRole.slug"
                    >
                      {{ customRole.name }}
                    </option>
                  </select>
                </td>
                <td class="px-6 py-3.5">
                  <select
                    :value="user.branch_id || ''"
                    :disabled="user.role === 'owner' || updatingUserId === user.id"
                    aria-label="Branch access"
                    class="input-field py-1 text-xs"
                    @change="
                      updateUser(user, {
                        branch_id: ($event.target as HTMLSelectElement).value || null,
                      })
                    "
                  >
                    <option value="">All Branches</option>
                    <option v-for="branch in branches" :key="branch.id" :value="branch.id">
                      {{ branch.name }}
                    </option>
                  </select>
                </td>
                <td class="px-6 py-3.5">
                  <UiStatusBadge
                    :variant="user.is_active ? 'confirmed' : 'neutral'"
                    :label="user.is_active ? 'Active' : 'Inactive'"
                  />
                </td>
                <td class="px-6 py-3.5 text-right">
                  <button
                    v-if="user.role !== 'owner'"
                    type="button"
                    class="btn-secondary py-1 text-xs"
                    :disabled="updatingUserId === user.id"
                    @click="updateUser(user, { is_active: !user.is_active })"
                  >
                    {{ user.is_active ? 'Deactivate' : 'Activate' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="card p-6 space-y-4">
        <div class="flex items-center gap-2 border-b border-border pb-3">
          <UserPlus class="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 class="text-sm font-semibold text-ink">Invite Staff</h2>
        </div>

        <div
          v-if="teamError"
          class="rounded-lg border border-status-error/30 bg-status-error/10 px-3 py-2 text-xs text-status-error"
        >
          {{ teamError }}
        </div>
        <div
          v-if="teamSuccess"
          class="rounded-lg border border-status-active/30 bg-status-active/10 px-3 py-2 text-xs text-status-active"
        >
          {{ teamSuccess }}
        </div>

        <form class="space-y-4" @submit.prevent="inviteUser">
          <div>
            <label for="user-name" class="block text-sm font-medium text-ink">Full Name</label>
            <input
              id="user-name"
              v-model="newUser.full_name"
              type="text"
              placeholder="Jane Doe"
              class="input-field mt-1.5"
            />
          </div>
          <div>
            <label for="user-email" class="block text-sm font-medium text-ink">Email</label>
            <input
              id="user-email"
              v-model="newUser.email"
              type="email"
              required
              placeholder="jane@example.com"
              class="input-field mt-1.5"
            />
          </div>
          <div>
            <label for="user-role" class="block text-sm font-medium text-ink">Role</label>
            <select id="user-role" v-model="newUser.role" class="input-field mt-1.5">
              <option value="staff">Staff</option>
              <option value="admin">Admin</option>
              <option
                v-for="customRole in roles.filter((r) => !r.is_system)"
                :key="customRole.id"
                :value="customRole.slug"
              >
                {{ customRole.name }}
              </option>
            </select>
          </div>
          <div>
            <label for="user-branch" class="block text-sm font-medium text-ink">Branch Access</label>
            <select id="user-branch" v-model="newUser.branch_id" class="input-field mt-1.5">
              <option value="">All Branches</option>
              <option v-for="branch in branches" :key="branch.id" :value="branch.id">
                {{ branch.name }}
              </option>
            </select>
          </div>
          <div>
            <label for="user-password" class="block text-sm font-medium text-ink">
              Temporary Password
            </label>
            <input
              id="user-password"
              v-model="newUser.password"
              type="password"
              placeholder="Optional"
              class="input-field mt-1.5"
            />
          </div>
          <button type="submit" class="btn-primary w-full justify-center" :disabled="userCreating">
            <Loader2 v-if="userCreating" class="h-4 w-4 animate-spin" aria-hidden="true" />
            <UserPlus v-else class="h-4 w-4" aria-hidden="true" />
            {{ userCreating ? 'Adding...' : 'Add Team Member' }}
          </button>
        </form>
      </section>
    </div>

    <!-- Tab 3b: Roles & Permissions -->
    <div v-else-if="activeTab === 'roles'" class="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <!-- Role List -->
      <section class="card overflow-hidden lg:col-span-1">
        <div class="flex items-center justify-between border-b border-border px-5 py-4">
          <div class="flex items-center gap-2">
            <ShieldCheck class="h-4 w-4 text-accent" aria-hidden="true" />
            <div>
              <h2 class="text-sm font-semibold text-ink">Roles</h2>
              <p class="text-xs text-ink-subtle">System &amp; custom access profiles</p>
            </div>
          </div>
          <button
            v-if="canManageCustomRoles"
            type="button"
            class="btn-secondary py-1.5 text-xs"
            @click="showCreateRoleForm = !showCreateRoleForm"
          >
            <Plus class="h-3.5 w-3.5" aria-hidden="true" />
            New Role
          </button>
        </div>

        <form
          v-if="showCreateRoleForm"
          class="space-y-3 border-b border-border bg-surface-subtle/60 p-4"
          @submit.prevent="createCustomRole"
        >
          <div>
            <label for="new-role-name" class="block text-xs font-medium text-ink">Role Name</label>
            <input
              id="new-role-name"
              v-model="newRoleForm.name"
              type="text"
              required
              placeholder="e.g. Branch Manager"
              class="input-field mt-1 py-1.5 text-xs"
            />
          </div>
          <div>
            <label for="new-role-desc" class="block text-xs font-medium text-ink">Description</label>
            <input
              id="new-role-desc"
              v-model="newRoleForm.description"
              type="text"
              placeholder="Optional summary"
              class="input-field mt-1 py-1.5 text-xs"
            />
          </div>
          <div class="flex items-center justify-end gap-2">
            <button
              type="button"
              class="btn-secondary py-1 text-xs"
              @click="showCreateRoleForm = false"
            >
              Cancel
            </button>
            <button type="submit" class="btn-primary py-1 text-xs" :disabled="roleCreating">
              {{ roleCreating ? 'Creating...' : 'Create Role' }}
            </button>
          </div>
        </form>

        <div v-if="rolesLoading" class="flex items-center gap-2 p-5 text-sm text-ink-muted">
          <Loader2 class="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading roles...
        </div>

        <ul v-else class="divide-y divide-border" role="listbox" aria-label="Roles">
          <li v-for="role in roles" :key="role.id">
            <button
              type="button"
              role="option"
              :aria-selected="selectedRoleId === role.id"
              class="flex w-full items-start justify-between gap-3 px-5 py-3.5 text-left transition-colors hover:bg-surface-subtle/60 focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent"
              :class="selectedRoleId === role.id ? 'bg-accent/5' : ''"
              @click="selectRole(role)"
            >
              <div class="min-w-0">
                <p
                  class="truncate text-sm font-medium"
                  :class="selectedRoleId === role.id ? 'text-accent' : 'text-ink'"
                >
                  {{ role.name }}
                </p>
                <p v-if="role.description" class="mt-0.5 line-clamp-2 text-xs text-ink-subtle">
                  {{ role.description }}
                </p>
              </div>
              <span
                v-if="role.is_system"
                class="inline-flex shrink-0 items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 ring-1 ring-inset ring-slate-500/20"
                title="System / Fixed role"
              >
                <Lock class="h-3 w-3" aria-hidden="true" />
                System
              </span>
              <span
                v-else
                class="inline-flex shrink-0 items-center rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700 ring-1 ring-inset ring-indigo-600/20"
              >
                Custom
              </span>
            </button>
          </li>
        </ul>
      </section>

      <!-- Permission Matrix -->
      <section class="card overflow-hidden lg:col-span-2">
        <div v-if="!selectedRole" class="p-6 text-sm text-ink-muted">
          Select a role to view or edit its permissions.
        </div>

        <template v-else>
          <div
            class="flex flex-wrap items-center justify-between gap-3 border-b border-border px-6 py-4"
          >
            <div>
              <div class="flex items-center gap-2">
                <h2 class="text-sm font-semibold text-ink">{{ selectedRole.name }} Permissions</h2>
                <span
                  v-if="selectedRole.is_system"
                  class="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 ring-1 ring-inset ring-slate-500/20"
                >
                  <Lock class="h-3 w-3" aria-hidden="true" />
                  System / Fixed
                </span>
                <span
                  v-else
                  class="inline-flex items-center rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700 ring-1 ring-inset ring-indigo-600/20"
                >
                  Custom Role
                </span>
              </div>
              <p class="mt-0.5 text-xs text-ink-subtle">
                <template v-if="selectedRole.is_system && !isSuperAdmin">
                  System roles are locked and can only be modified by a Super Admin.
                </template>
                <template v-else>
                  Configure module-level CRUD access for this role.
                </template>
              </p>
            </div>

            <div class="flex items-center gap-2">
              <button
                v-if="canDeleteSelectedRole && !selectedRole.is_system"
                type="button"
                class="btn-secondary py-1.5 text-xs text-status-error hover:bg-status-error/10"
                :disabled="roleDeleting"
                @click="deleteCustomRole"
              >
                <Trash2 class="h-3.5 w-3.5" aria-hidden="true" />
                {{ roleDeleting ? 'Deleting...' : 'Delete Role' }}
              </button>
              <button
                v-if="canEditSelectedRole"
                type="button"
                class="btn-primary py-1.5 text-xs"
                :disabled="roleSaving"
                @click="saveRolePermissions"
              >
                <Loader2 v-if="roleSaving" class="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                <Save v-else class="h-3.5 w-3.5" aria-hidden="true" />
                {{ roleSaving ? 'Saving...' : 'Save Permissions' }}
              </button>
            </div>
          </div>

          <div
            v-if="rolesError"
            class="mx-6 mt-4 rounded-lg border border-status-error/30 bg-status-error/10 px-3 py-2 text-xs text-status-error"
          >
            {{ rolesError }}
          </div>
          <div
            v-if="rolesSuccess"
            class="mx-6 mt-4 rounded-lg border border-status-active/30 bg-status-active/10 px-3 py-2 text-xs text-status-active"
          >
            {{ rolesSuccess }}
          </div>

          <div class="overflow-x-auto">
            <table class="min-w-full divide-y divide-border text-left text-sm">
              <thead
                class="bg-surface-subtle text-xs font-medium uppercase tracking-wider text-ink-subtle"
              >
                <tr>
                  <th scope="col" class="px-6 py-3">Module</th>
                  <th
                    v-for="action in permissionActions"
                    :key="action.key"
                    scope="col"
                    class="px-4 py-3 text-center"
                  >
                    {{ action.label }}
                  </th>
                </tr>
              </thead>
              <tbody class="divide-y divide-border bg-surface">
                <tr
                  v-for="mod in permissionModules"
                  :key="mod.key"
                  class="hover:bg-surface-subtle/60"
                >
                  <td class="px-6 py-3.5">
                    <p class="font-medium text-ink">{{ mod.label }}</p>
                    <p class="text-xs text-ink-subtle">{{ mod.description }}</p>
                  </td>
                  <td
                    v-for="action in permissionActions"
                    :key="action.key"
                    class="px-4 py-3.5 text-center"
                  >
                    <input
                      v-model="editableMatrix[mod.key][action.key]"
                      type="checkbox"
                      :disabled="!canEditSelectedRole"
                      :aria-label="`Allow ${action.label} on ${mod.label}`"
                      class="h-4 w-4 rounded border-border text-accent focus:ring-2 focus:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
                    />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </section>
    </div>

    <!-- Tab 4: Channels, Usage & Audit -->
    <div v-else class="space-y-6">
      <!-- Channel Status -->
      <section class="card p-6 space-y-4">
        <div class="border-b border-border pb-3">
          <h2 class="text-sm font-semibold text-ink">Messaging Channels</h2>
          <p class="text-xs text-ink-subtle">Live webhook and provider health status</p>
        </div>

        <ul class="divide-y divide-border">
          <li
            v-for="ch in channels"
            :key="ch.name"
            class="flex items-center justify-between gap-4 py-3.5 first:pt-0 last:pb-0"
          >
            <div class="flex items-center gap-3 min-w-0">
              <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
                <component :is="ch.icon" class="h-4 w-4" aria-hidden="true" />
              </div>
              <div class="min-w-0">
                <p class="truncate text-sm font-medium text-ink">{{ ch.name }}</p>
                <p class="truncate text-xs text-ink-subtle">{{ ch.identifier }}</p>
              </div>
            </div>
            <div class="flex items-center gap-2">
              <UiStatusBadge :variant="ch.status" :label="ch.statusLabel" dot />
              <button
                type="button"
                class="rounded-lg border border-border px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-muted"
                @click="openChannelConfig(ch)"
              >
                {{ editingChannel === ch.key ? 'Close' : 'Configure' }}
              </button>
            </div>
          </li>
        </ul>

        <p v-if="channelMessage" class="text-xs text-ink-muted" role="status">{{ channelMessage }}</p>

        <form
          v-if="editingChannel"
          class="rounded-lg border border-border bg-surface-subtle p-4 space-y-3"
          @submit.prevent="saveChannelConfig(editingChannel)"
        >
          <div class="flex items-center justify-between">
            <h3 class="text-xs font-semibold uppercase tracking-wide text-ink">
              Configure {{ editingChannel }}
            </h3>
            <label class="flex items-center gap-2 text-xs text-ink">
              <input v-model="channelForm.is_enabled" type="checkbox" class="rounded border-border" />
              Enabled
            </label>
          </div>
          <div v-if="editingChannel === 'whatsapp'" class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input v-model="channelForm.config.phone_number_id" type="text" placeholder="Phone Number ID" class="input-field" />
            <input v-model="channelForm.config.access_token" type="password" placeholder="Access Token" class="input-field" />
          </div>
          <div v-else-if="editingChannel === 'sms'" class="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input v-model="channelForm.config.account_sid" type="text" placeholder="Twilio Account SID" class="input-field" />
            <input v-model="channelForm.config.auth_token" type="password" placeholder="Twilio Auth Token" class="input-field" />
            <input v-model="channelForm.config.from_number" type="text" placeholder="From Number (+1...)" class="input-field" />
          </div>
          <div v-else-if="editingChannel === 'email'" class="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input v-model="channelForm.config.smtp_host" type="text" placeholder="SMTP Host" class="input-field" />
            <input v-model="channelForm.config.smtp_user" type="text" placeholder="SMTP User / From" class="input-field" />
            <input v-model="channelForm.config.smtp_password" type="password" placeholder="SMTP Password / API Key" class="input-field" />
          </div>
          <div class="flex justify-end">
            <button type="submit" :disabled="channelSaving" class="btn-primary text-xs">
              {{ channelSaving ? 'Saving…' : 'Save Channel' }}
            </button>
          </div>
        </form>
      </section>

      <!-- Calendar Integrations -->
      <section class="card p-6 space-y-4">
        <div class="border-b border-border pb-3">
          <h2 class="text-sm font-semibold text-ink">Calendar Integrations</h2>
          <p class="text-xs text-ink-subtle">Connect external calendars for live availability and booking sync</p>
        </div>

        <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div class="flex items-center gap-3 min-w-0">
            <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
              <Calendar class="h-4 w-4" aria-hidden="true" />
            </div>
            <div class="min-w-0">
              <p class="truncate text-sm font-medium text-ink">Google Calendar</p>
              <p class="truncate text-xs text-ink-subtle">Two-way appointment sync via OAuth 2.0</p>
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <UiStatusBadge
              :variant="googleCalendarConnected ? 'connected' : 'disconnected'"
              :label="googleCalendarConnected ? 'Connected' : 'Not connected'"
              dot
            />
            <button
              v-if="!googleCalendarConnected"
              type="button"
              :disabled="googleCalendarLoading || googleCalendarActionLoading"
              class="btn-primary text-xs"
              @click="connectGoogleCalendar"
            >
              {{ googleCalendarActionLoading ? 'Connecting…' : 'Connect Google Calendar' }}
            </button>
            <button
              v-else
              type="button"
              :disabled="googleCalendarLoading || googleCalendarActionLoading"
              class="rounded-lg border border-border px-2.5 py-1.5 text-xs font-medium text-ink hover:bg-surface-muted disabled:opacity-50"
              @click="disconnectGoogleCalendar"
            >
              {{ googleCalendarActionLoading ? 'Disconnecting…' : 'Disconnect' }}
            </button>
          </div>
        </div>

        <p v-if="googleCalendarMessage" class="text-xs text-ink-muted" role="status">
          {{ googleCalendarMessage }}
        </p>
      </section>

    <!-- Plan & Usage -->
    <section class="card p-6 space-y-5">
      <div class="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex items-center gap-2">
          <CreditCard class="h-4 w-4 text-accent" aria-hidden="true" />
          <div>
            <h2 class="text-sm font-semibold text-ink">Plan &amp; Usage</h2>
            <p class="text-xs text-ink-subtle">
              Current subscription tier and monthly resource consumption
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <UiStatusBadge
            v-if="usageUsingFallback"
            variant="neutral"
            label="Sample data"
          />
          <UiStatusBadge
            variant="confirmed"
            :label="`${currentPlanName} Plan`"
          />
          <button
            type="button"
            class="btn-secondary"
            :disabled="usageLoading"
            @click="loadUsage"
          >
            <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': usageLoading }" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-5 sm:grid-cols-3">
        <div class="space-y-2">
          <div class="flex items-center justify-between text-sm">
            <span class="font-medium text-ink">Conversations</span>
            <span class="tabular-nums text-xs text-ink-muted">
              {{ usage.conversations_used.toLocaleString() }} / {{ usage.conversations_limit.toLocaleString() }}
            </span>
          </div>
          <div class="h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
            <div
              class="h-full rounded-full bg-accent transition-all"
              :style="{ width: `${usagePercent(usage.conversations_used, usage.conversations_limit)}%` }"
            />
          </div>
        </div>

        <div v-if="usage.ai_messages_used !== undefined && usage.ai_messages_limit !== undefined" class="space-y-2">
          <div class="flex items-center justify-between text-sm">
            <span class="font-medium text-ink">AI Messages</span>
            <span class="tabular-nums text-xs text-ink-muted">
              {{ usage.ai_messages_used.toLocaleString() }} / {{ usage.ai_messages_limit.toLocaleString() }}
            </span>
          </div>
          <div class="h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
            <div
              class="h-full rounded-full bg-accent transition-all"
              :style="{ width: `${usagePercent(usage.ai_messages_used, usage.ai_messages_limit)}%` }"
            />
          </div>
        </div>

        <div v-if="usage.seats_used !== undefined && usage.seats_limit !== undefined" class="space-y-2">
          <div class="flex items-center justify-between text-sm">
            <span class="font-medium text-ink">Team Seats</span>
            <span class="tabular-nums text-xs text-ink-muted">
              {{ usage.seats_used }} / {{ usage.seats_limit }}
            </span>
          </div>
          <div class="h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
            <div
              class="h-full rounded-full bg-accent transition-all"
              :style="{ width: `${usagePercent(usage.seats_used, usage.seats_limit)}%` }"
            />
          </div>
        </div>
      </div>

      <p v-if="usage.billing_period" class="text-xs text-ink-subtle">
        Billing period: {{ usage.billing_period }}
      </p>

      <div class="border-t border-border pt-4 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Upgrade Plan</h3>
            <p class="text-xs text-ink-subtle">Select a tier to upgrade or manage your subscription.</p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <button
              v-for="plan in billingPlans"
              :key="plan.id"
              type="button"
              class="btn-secondary"
              :disabled="checkoutLoadingPlan !== null || (subscription?.plan?.toLowerCase() === plan.id.toLowerCase())"
              @click="upgradePlan(plan.id)"
            >
              <span v-if="checkoutLoadingPlan === plan.id">Processing...</span>
              <span v-else-if="subscription?.plan?.toLowerCase() === plan.id.toLowerCase()">Current: {{ plan.name }}</span>
              <span v-else>Upgrade to {{ plan.name }}</span>
            </button>
          </div>
        </div>
        <p v-if="billingMessage" class="text-xs text-emerald-600" role="status">
          {{ billingMessage }}
        </p>
        <p v-if="billingError" class="text-xs text-rose-600" role="alert">
          {{ billingError }}
        </p>
      </div>
    </section>

    <!-- Audit Trail -->
    <section class="card overflow-hidden">
      <div class="flex flex-col gap-3 border-b border-border px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex items-center gap-2">
          <ShieldCheck class="h-4 w-4 text-accent" aria-hidden="true" />
          <div>
            <h2 class="text-sm font-semibold text-ink">Audit Trail</h2>
            <p class="text-xs text-ink-subtle">Recent configuration, channel, and security events</p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <UiStatusBadge
            v-if="auditUsingFallback"
            variant="neutral"
            label="Sample data"
          />
          <button
            type="button"
            class="btn-secondary"
            :disabled="auditLoading"
            @click="loadAuditEvents"
          >
            <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': auditLoading }" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-border text-left text-sm">
          <thead class="bg-surface-subtle text-xs font-medium uppercase tracking-wider text-ink-subtle">
            <tr>
              <th scope="col" class="px-6 py-3">Timestamp</th>
              <th scope="col" class="px-6 py-3">Actor</th>
              <th scope="col" class="px-6 py-3">Action</th>
              <th scope="col" class="px-6 py-3">Resource</th>
              <th scope="col" class="px-6 py-3">Status</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border bg-surface">
            <tr
              v-for="evt in auditEvents"
              :key="evt.id"
              class="hover:bg-surface-subtle/60 transition-colors"
            >
              <td class="whitespace-nowrap px-6 py-3.5 text-xs text-ink-muted">{{ evt.timestamp }}</td>
              <td class="whitespace-nowrap px-6 py-3.5 font-medium text-ink">{{ evt.actor }}</td>
              <td class="px-6 py-3.5 text-ink">{{ evt.action }}</td>
              <td class="whitespace-nowrap px-6 py-3.5 font-mono text-xs text-ink-subtle">{{ evt.resource }}</td>
              <td class="whitespace-nowrap px-6 py-3.5">
                <UiStatusBadge :variant="auditBadgeVariant(evt.status)" :label="evt.status" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    </div>
  </div>
</template>
