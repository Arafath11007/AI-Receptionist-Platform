<script setup lang="ts">
import { Menu, Search, Building2, ChevronDown, User, LogOut } from 'lucide-vue-next'
import { useUIStore } from '~/stores/ui'
import { useAuthStore } from '~/stores/auth'

const ui = useUIStore()
const authStore = useAuthStore()

const isSuperAdminWithoutTenant = computed(
  () => authStore.user?.role === 'super_admin' && !authStore.isImpersonating,
)

const workspaceLabel = computed(() => {
  if (isSuperAdminWithoutTenant.value) return 'Platform Admin'
  if (authStore.isImpersonating && authStore.tenant?.name) return authStore.tenant.name
  return ui.activeWorkspace
})

async function handleLogout() {
  authStore.logout()
  await navigateTo('/login')
}
</script>

<template>
  <header class="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between gap-4 border-b border-border bg-surface px-4 sm:px-6">
    <!-- Left: Mobile menu + Workspace/Tenant Indicator -->
    <div class="flex items-center gap-3 min-w-0">
      <button
        type="button"
        class="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border text-ink-muted hover:bg-surface-subtle hover:text-ink lg:hidden"
        aria-label="Open navigation menu"
        @click="ui.openMobileNav"
      >
        <Menu class="h-5 w-5" />
      </button>

      <div class="flex items-center gap-2 min-w-0">
        <div class="hidden sm:flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
          <Building2 class="h-4 w-4" aria-hidden="true" />
        </div>
        <div class="min-w-0">
          <div class="flex items-center gap-1.5">
            <span class="truncate text-sm font-semibold text-ink">{{ workspaceLabel }}</span>
            <ChevronDown class="h-3.5 w-3.5 shrink-0 text-ink-subtle" aria-hidden="true" />
          </div>
          <p class="hidden sm:block truncate text-xs text-ink-subtle">{{ ui.activeBranch }}</p>
        </div>
      </div>
    </div>

    <!-- Right: Search trigger, AI Status Pill, User Menu -->
    <div class="flex items-center gap-2.5 sm:gap-3">
      <!-- Quick Search Trigger -->
      <button
        type="button"
        class="hidden md:inline-flex items-center gap-2 rounded-lg border border-border bg-surface-muted px-3 py-1.5 text-sm text-ink-subtle transition-colors hover:border-border-strong hover:text-ink"
        aria-label="Quick search"
      >
        <Search class="h-4 w-4" aria-hidden="true" />
        <span>Search...</span>
        <kbd class="ml-2 rounded border border-border bg-surface px-1.5 py-0.5 text-[11px] font-medium text-ink-subtle">
          ⌘K
        </kbd>
      </button>

      <!-- AI Receptionist Status Pill -->
      <button
        v-if="!isSuperAdminWithoutTenant"
        type="button"
        class="inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium transition-colors"
        :class="
          ui.aiOnline
            ? 'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
            : 'border-border bg-surface-subtle text-ink-muted hover:bg-slate-200'
        "
        :aria-pressed="ui.aiOnline"
        @click="ui.toggleAiStatus"
      >
        <span
          class="h-2 w-2 rounded-full"
          :class="ui.aiOnline ? 'bg-status-active' : 'bg-slate-400'"
          aria-hidden="true"
        />
        <span>{{ ui.aiOnline ? 'AI Online' : 'AI Paused' }}</span>
      </button>

      <!-- User Menu -->
      <div
        v-if="authStore.isAuthenticated && authStore.user"
        class="flex items-center gap-1.5"
      >
        <div
          class="flex items-center gap-2 rounded-lg border border-border bg-surface p-1.5 pr-2.5 text-sm font-medium text-ink"
        >
          <div class="flex h-7 w-7 items-center justify-center rounded-md bg-accent-light text-accent">
            <User class="h-4 w-4" aria-hidden="true" />
          </div>
          <span class="hidden sm:inline text-xs font-medium text-ink">
            {{ authStore.user.full_name || authStore.user.email }}
          </span>
          <span
            v-if="authStore.user.role"
            class="hidden md:inline-flex items-center rounded-md bg-surface-subtle px-1.5 py-0.5 text-[11px] font-medium capitalize text-ink-muted"
          >
            {{ authStore.user.role }}
          </span>
        </div>

        <button
          type="button"
          class="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border bg-surface text-ink-muted transition-colors hover:bg-surface-subtle hover:text-ink"
          aria-label="Log out"
          title="Log out"
          @click="handleLogout"
        >
          <LogOut class="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </div>
  </header>
</template>
