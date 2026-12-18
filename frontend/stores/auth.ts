import { defineStore } from 'pinia'

export interface AuthUser {
  id: string
  email: string
  full_name: string
  role: string
  tenant_id?: string
}

export interface AuthTenant {
  id: string
  name: string
  slug?: string
  industry?: string
  timezone?: string
  plan?: string
}

export interface LoginPayload {
  email: string
  password: string
}

export interface RegisterPayload {
  tenant_name: string
  full_name: string
  email: string
  password: string
}

export interface AuthResponse {
  access_token: string
  token_type?: string
  user: AuthUser
  tenant?: AuthTenant | null
}

const TOKEN_COOKIE_KEY = 'frontdesk_access_token'
const ACTIVE_TENANT_COOKIE_KEY = 'frontdesk_active_tenant_id'

export const useAuthStore = defineStore('auth', () => {
  const tokenCookie = useCookie<string | null>(TOKEN_COOKIE_KEY, {
    sameSite: 'lax',
    default: () => null,
  })
  const activeTenantId = useCookie<string | null>(ACTIVE_TENANT_COOKIE_KEY, {
    sameSite: 'lax',
    default: () => null,
  })

  const user = ref<AuthUser | null>(null)
  const tenant = ref<AuthTenant | null>(null)
  const accessToken = ref<string | null>(tokenCookie.value)
  const loading = ref(false)

  const isAuthenticated = computed(() => Boolean(accessToken.value && user.value))
  const isImpersonating = computed(
    () =>
      user.value?.role === 'super_admin' &&
      Boolean(activeTenantId.value) &&
      activeTenantId.value !== user.value?.tenant_id,
  )

  function setSession(payload: AuthResponse) {
    accessToken.value = payload.access_token
    tokenCookie.value = payload.access_token
    user.value = payload.user
    tenant.value = payload.tenant ?? null
  }

  function clearSession() {
    accessToken.value = null
    tokenCookie.value = null
    activeTenantId.value = null
    user.value = null
    tenant.value = null
  }

  async function login(credentials: LoginPayload): Promise<AuthResponse> {
    loading.value = true
    try {
      const { apiFetch } = useApi()
      const response = await apiFetch<AuthResponse>('/auth/login', {
        method: 'POST',
        body: credentials,
      })
      setSession(response)
      return response
    } finally {
      loading.value = false
    }
  }

  async function register(payload: RegisterPayload): Promise<AuthResponse> {
    loading.value = true
    try {
      const { apiFetch } = useApi()
      const response = await apiFetch<AuthResponse>('/auth/register', {
        method: 'POST',
        body: payload,
      })
      setSession(response)
      return response
    } finally {
      loading.value = false
    }
  }

  async function fetchMe(): Promise<AuthUser | null> {
    if (!accessToken.value) {
      return null
    }
    loading.value = true
    try {
      const { apiFetch } = useApi()
      const response = await apiFetch<{ user: AuthUser; tenant?: AuthTenant | null } | AuthUser>(
        '/auth/me',
        { method: 'GET' },
      )
      if ('user' in response) {
        user.value = response.user
        if (response.user.role !== 'super_admin') {
          activeTenantId.value = null
        }
        if (response.tenant !== undefined) {
          tenant.value = response.tenant
        }
        return response.user
      }
      user.value = response
      if (response.role !== 'super_admin') {
        activeTenantId.value = null
      }
      return response
    } catch (error) {
      clearSession()
      throw error
    } finally {
      loading.value = false
    }
  }

  async function logout(redirectToLogin = true): Promise<void> {
    try {
      if (accessToken.value) {
        const { apiFetch } = useApi()
        await apiFetch('/auth/logout', { method: 'POST' }).catch(() => undefined)
      }
    } finally {
      clearSession()
      if (redirectToLogin) {
        await navigateTo('/login')
      }
    }
  }

  async function switchTenantContext(targetTenantId: string): Promise<void> {
    const { apiFetch } = useApi()
    const response = await apiFetch<{ tenant?: AuthTenant | null } | AuthTenant>(
      `/admin/tenants/${targetTenantId}/context`,
      { method: 'POST' },
    )
    activeTenantId.value = targetTenantId
    if (response && 'tenant' in response) {
      tenant.value = response.tenant ?? null
    } else if (response && 'id' in response) {
      tenant.value = response
    }
  }

  async function clearTenantContext(): Promise<void> {
    try {
      const { apiFetch } = useApi()
      await apiFetch('/admin/tenants/context', { method: 'DELETE' }).catch(() => undefined)
    } finally {
      activeTenantId.value = null
      await fetchMe().catch(() => undefined)
    }
  }

  return {
    user,
    tenant,
    accessToken,
    activeTenantId,
    loading,
    isAuthenticated,
    isImpersonating,
    login,
    register,
    logout,
    fetchMe,
    setSession,
    clearSession,
    switchTenantContext,
    clearTenantContext,
  }
})
