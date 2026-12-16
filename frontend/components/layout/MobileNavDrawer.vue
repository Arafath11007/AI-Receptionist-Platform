<script setup lang="ts">
import {
  LayoutDashboard,
  Inbox,
  AlertTriangle,
  CalendarDays,
  Bot,
  BookOpen,
  Settings,
  X,
} from 'lucide-vue-next'
import { useUIStore } from '~/stores/ui'

const ui = useUIStore()
const route = useRoute()

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/inbox', label: 'Unified Inbox', icon: Inbox },
  { to: '/escalations', label: 'Escalations', icon: AlertTriangle, badge: true },
  { to: '/bookings', label: 'Bookings', icon: CalendarDays },
  { to: '/ai/instructions', label: 'AI Instructions', icon: Bot },
  { to: '/ai/knowledge', label: 'Knowledge', icon: BookOpen },
  { to: '/settings', label: 'Settings', icon: Settings },
]

const isActive = (path: string) => {
  if (path === '/') return route.path === '/'
  return route.path.startsWith(path)
}

watch(
  () => route.fullPath,
  () => {
    ui.closeMobileNav()
  }
)
</script>

<template>
  <Teleport to="body">
    <div
      v-if="ui.mobileNavOpen"
      class="fixed inset-0 z-50 lg:hidden"
      role="dialog"
      aria-modal="true"
      aria-label="Mobile Navigation"
    >
      <!-- Backdrop -->
      <div
        class="fixed inset-0 bg-slate-900/40 backdrop-blur-xs"
        @click="ui.closeMobileNav"
      />

      <!-- Drawer -->
      <div class="fixed inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-surface shadow-xl">
        <div class="flex h-16 items-center justify-between border-b border-border px-4">
          <div class="flex items-center gap-2.5">
            <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-white font-semibold text-sm">
              FD
            </div>
            <span class="text-sm font-semibold text-ink">FrontDesk AI</span>
          </div>
          <button
            type="button"
            class="inline-flex h-8 w-8 items-center justify-center rounded-md text-ink-subtle hover:bg-surface-subtle hover:text-ink"
            aria-label="Close navigation menu"
            @click="ui.closeMobileNav"
          >
            <X class="h-5 w-5" />
          </button>
        </div>

        <nav class="flex-1 overflow-y-auto px-3 py-4">
          <ul class="space-y-1">
            <li v-for="item in navItems" :key="item.to">
              <NuxtLink
                :to="item.to"
                class="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors"
                :class="
                  isActive(item.to)
                    ? 'bg-accent-light text-accent'
                    : 'text-ink-muted hover:bg-surface-subtle hover:text-ink'
                "
              >
                <component :is="item.icon" class="h-4 w-4 shrink-0" aria-hidden="true" />
                <span class="flex-1">{{ item.label }}</span>
                <span
                  v-if="item.badge && ui.escalationCount > 0"
                  class="inline-flex h-5 min-w-[20px] items-center justify-center rounded-full bg-amber-100 px-1.5 text-xs font-semibold text-amber-800"
                >
                  {{ ui.escalationCount }}
                </span>
              </NuxtLink>
            </li>
          </ul>
        </nav>
      </div>
    </div>
  </Teleport>
</template>
