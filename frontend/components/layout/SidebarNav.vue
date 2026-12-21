<script setup lang="ts">
import {
  LayoutDashboard,
  Inbox,
  AlertTriangle,
  CalendarDays,
  Users,
  BarChart3,
  Bot,
  BookOpen,
  Settings,
  Shield,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-vue-next'
import { useUIStore } from '~/stores/ui'
import { useAuthStore } from '~/stores/auth'

const ui = useUIStore()
const authStore = useAuthStore()
const route = useRoute()

const isSuperAdminWithoutTenant = computed(
  () => authStore.user?.role === 'super_admin' && !authStore.isImpersonating,
)

const navGroups = computed(() => {
  if (isSuperAdminWithoutTenant.value) {
    return [
      {
        label: 'Platform',
        items: [
          { to: '/admin', label: 'Tenant Directory', icon: Shield },
          { to: '/settings', label: 'Settings', icon: Settings },
        ],
      },
    ]
  }

  return [
    {
      label: 'Operations',
      items: [
        { to: '/', label: 'Dashboard', icon: LayoutDashboard },
        { to: '/inbox', label: 'Unified Inbox', icon: Inbox },
        { to: '/escalations', label: 'Escalations', icon: AlertTriangle, badge: true },
        { to: '/bookings', label: 'Bookings', icon: CalendarDays },
        { to: '/customers', label: 'Customers', icon: Users },
        { to: '/analytics', label: 'Analytics', icon: BarChart3 },
      ],
    },
    {
      label: 'AI Receptionist',
      items: [
        { to: '/ai/instructions', label: 'AI Instructions', icon: Bot },
        { to: '/ai/knowledge', label: 'Knowledge', icon: BookOpen },
      ],
    },
    {
      label: 'Management',
      items: [
        { to: '/settings', label: 'Settings', icon: Settings },
        ...(authStore.user?.role === 'super_admin'
          ? [{ to: '/admin', label: 'Tenant Directory', icon: Shield }]
          : []),
      ],
    },
  ]
})

const isActive = (path: string) => {
  if (path === '/') return route.path === '/'
  return route.path.startsWith(path)
}
</script>

<template>
  <aside
    class="hidden lg:flex lg:flex-col lg:shrink-0 border-r border-border bg-surface transition-all duration-200"
    :class="ui.sidebarCollapsed ? 'lg:w-[72px]' : 'lg:w-64'"
    aria-label="Primary Navigation"
  >
    <!-- Brand Header -->
    <div class="flex h-16 items-center justify-between border-b border-border px-4">
      <NuxtLink
        :to="isSuperAdminWithoutTenant ? '/admin' : '/'"
        class="flex items-center gap-2.5 overflow-hidden rounded-md focus-visible:outline-2 focus-visible:outline-accent"
      >
        <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-white font-semibold text-sm">
          FD
        </div>
        <span
          v-if="!ui.sidebarCollapsed"
          class="truncate text-sm font-semibold tracking-tight text-ink"
        >
          FrontDesk AI
        </span>
      </NuxtLink>

      <button
        type="button"
        class="hidden lg:inline-flex h-8 w-8 items-center justify-center rounded-md text-ink-subtle hover:bg-surface-subtle hover:text-ink"
        :aria-label="ui.sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'"
        @click="ui.toggleSidebar"
      >
        <PanelLeftOpen v-if="ui.sidebarCollapsed" class="h-4 w-4" />
        <PanelLeftClose v-else class="h-4 w-4" />
      </button>
    </div>

    <!-- Navigation Groups -->
    <nav class="flex-1 space-y-6 overflow-y-auto px-3 py-4">
      <div v-for="group in navGroups" :key="group.label">
        <p
          v-if="!ui.sidebarCollapsed"
          class="mb-2 px-2.5 text-xs font-medium text-ink-subtle"
        >
          {{ group.label }}
        </p>
        <ul class="space-y-1">
          <li v-for="item in group.items" :key="item.to">
            <NuxtLink
              :to="item.to"
              class="group flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors"
              :class="
                isActive(item.to)
                  ? 'bg-accent-light text-accent'
                  : 'text-ink-muted hover:bg-surface-subtle hover:text-ink'
              "
              :title="ui.sidebarCollapsed ? item.label : undefined"
            >
              <component
                :is="item.icon"
                class="h-4 w-4 shrink-0"
                :class="isActive(item.to) ? 'text-accent' : 'text-ink-subtle group-hover:text-ink'"
                aria-hidden="true"
              />
              <span v-if="!ui.sidebarCollapsed" class="flex-1 truncate">
                {{ item.label }}
              </span>
              <span
                v-if="!ui.sidebarCollapsed && item.badge && ui.escalationCount > 0"
                class="inline-flex h-5 min-w-[20px] items-center justify-center rounded-full bg-amber-100 px-1.5 text-xs font-semibold text-amber-800"
              >
                {{ ui.escalationCount }}
              </span>
            </NuxtLink>
          </li>
        </ul>
      </div>
    </nav>

    <!-- Footer -->
    <div class="border-t border-border p-3">
      <div
        class="flex items-center gap-2.5 rounded-lg bg-surface-muted px-2.5 py-2"
        :class="ui.sidebarCollapsed ? 'justify-center' : ''"
      >
        <span
          class="h-2 w-2 shrink-0 rounded-full"
          :class="ui.aiOnline ? 'bg-status-active' : 'bg-slate-400'"
          aria-hidden="true"
        />
        <div v-if="!ui.sidebarCollapsed" class="min-w-0 flex-1">
          <p class="truncate text-xs font-medium text-ink">
            {{ ui.aiOnline ? 'AI Receptionist Active' : 'AI Paused' }}
          </p>
          <p class="truncate text-[11px] text-ink-subtle">WhatsApp · SMS · Email</p>
        </div>
      </div>
    </div>
  </aside>
</template>
