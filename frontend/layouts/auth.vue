<script setup lang="ts">
import { Sparkles } from 'lucide-vue-next'
</script>

<template>
  <div class="min-h-screen bg-surface-muted flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8">
    <div class="sm:mx-auto sm:w-full sm:max-w-md">
      <div class="flex items-center justify-center gap-2.5">
        <div class="flex h-10 w-10 items-center justify-center rounded-xl bg-accent text-white shadow-sm">
          <Sparkles class="h-5 w-5" aria-hidden="true" />
        </div>
        <span class="text-xl font-semibold tracking-tight text-ink">
          FrontDesk AI
        </span>
      </div>
    </div>

    <main class="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
      <div class="bg-surface py-8 px-6 shadow-sm border border-border rounded-2xl sm:px-10">
        <slot />
      </div>
    </main>

    <footer class="mt-8 text-center text-xs text-ink-subtle">
      &copy; {{ new Date().getFullYear() }} FrontDesk AI. All rights reserved.
    </footer>
  </div>
</template>
