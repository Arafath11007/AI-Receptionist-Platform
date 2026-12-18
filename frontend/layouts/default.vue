<script setup lang="ts">
import { ShieldAlert } from 'lucide-vue-next'

const authStore = useAuthStore()

async function handleExitTenant() {
  await authStore.clearTenantContext()
  await navigateTo('/admin')
}
</script>

<template>
  <div class="flex min-h-screen bg-surface-muted text-ink">
    <LayoutSidebarNav />
    <LayoutMobileNavDrawer />

    <div class="flex min-w-0 flex-1 flex-col">
      <div
        v-if="authStore.isImpersonating"
        role="status"
        aria-live="polite"
        class="flex flex-wrap items-center justify-between gap-2 border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-950 sm:px-6"
      >
        <div class="flex items-center gap-2">
          <ShieldAlert class="h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <span>
            Viewing as Tenant:
            <strong class="font-semibold">{{ authStore.tenant?.name || authStore.activeTenantId }}</strong>
          </span>
        </div>
        <div class="flex items-center gap-2">
          <NuxtLink
            to="/admin"
            class="rounded border border-amber-300 bg-white px-2.5 py-1 font-medium text-amber-900 transition-colors hover:bg-amber-100 focus:outline-none focus:ring-2 focus:ring-amber-500"
          >
            Switch Tenant
          </NuxtLink>
          <button
            type="button"
            class="rounded bg-amber-900 px-2.5 py-1 font-medium text-white transition-colors hover:bg-amber-800 focus:outline-none focus:ring-2 focus:ring-amber-500"
            @click="handleExitTenant"
          >
            Exit Tenant
          </button>
        </div>
      </div>

      <LayoutTopBar />
      <main class="flex-1 p-4 sm:p-6">
        <div class="mx-auto max-w-7xl">
          <slot />
        </div>
      </main>
    </div>
  </div>
</template>
