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
})
