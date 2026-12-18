const PUBLIC_ROUTES = ['/login', '/register']

export default defineNuxtRouteMiddleware(async (to) => {
  const authStore = useAuthStore()

  if (authStore.accessToken && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      // Invalid/expired token is cleared by fetchMe(); redirect handled below.
    }
  }

  if (!PUBLIC_ROUTES.includes(to.path) && !authStore.isAuthenticated) {
    return navigateTo('/login')
  }

  if (authStore.isAuthenticated && authStore.user) {
    const isAdminRoute = to.path === '/admin' || to.path.startsWith('/admin/')
    if (
      authStore.user.role === 'super_admin' &&
      !authStore.activeTenantId &&
      !isAdminRoute &&
      !PUBLIC_ROUTES.includes(to.path)
    ) {
      return navigateTo('/admin')
    }
    if (authStore.user.role !== 'super_admin' && isAdminRoute) {
      return navigateTo('/')
    }
  }
})
