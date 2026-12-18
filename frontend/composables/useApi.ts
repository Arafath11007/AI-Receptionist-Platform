import type { NitroFetchOptions, NitroFetchRequest } from 'nitropack'

/**
 * Typed $fetch wrapper that injects NUXT_PUBLIC_API_BASE and
 * the Authorization: Bearer <token> header when authenticated.
 */
export function useApi() {
  const config = useRuntimeConfig()
  const authStore = useAuthStore()

  const baseURL = (config.public.apiBase as string) || 'http://localhost:8000/api/v1'

  async function apiFetch<T>(
    request: NitroFetchRequest,
    options: NitroFetchOptions<NitroFetchRequest> = {},
  ): Promise<T> {
    const headers = new Headers(options.headers as HeadersInit | undefined)

    if (authStore.accessToken && !headers.has('Authorization')) {
      headers.set('Authorization', `Bearer ${authStore.accessToken}`)
    }

    if (
      authStore.user?.role === 'super_admin' &&
      authStore.activeTenantId &&
      !headers.has('X-Tenant-Id')
    ) {
      headers.set('X-Tenant-Id', authStore.activeTenantId)
    }

    if (!headers.has('Accept')) {
      headers.set('Accept', 'application/json')
    }

    return await $fetch<T>(request, {
      baseURL,
      ...options,
      headers,
    })
  }

  return {
    baseURL,
    apiFetch,
  }
}
