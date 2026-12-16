import { defineStore } from 'pinia'

export const useUIStore = defineStore('ui', {
  state: () => ({
    sidebarCollapsed: false,
    mobileNavOpen: false,
    aiOnline: true,
    activeWorkspace: 'Acme Dental Clinic',
    activeBranch: 'Main Street Branch',
    escalationCount: 3,
  }),
  actions: {
    toggleSidebar() {
      this.sidebarCollapsed = !this.sidebarCollapsed
    },
    openMobileNav() {
      this.mobileNavOpen = true
    },
    closeMobileNav() {
      this.mobileNavOpen = false
    },
    toggleAiStatus() {
      this.aiOnline = !this.aiOnline
    },
  },
})
