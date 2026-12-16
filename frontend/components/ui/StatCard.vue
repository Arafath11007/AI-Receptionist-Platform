<script setup lang="ts">
defineProps<{
  label: string
  value: string | number
  delta?: string
  deltaType?: 'positive' | 'negative' | 'neutral'
}>()
</script>

<template>
  <div class="card rounded-xl border border-border p-5">
    <p class="text-sm font-medium text-ink-muted">{{ label }}</p>
    <div class="mt-3 flex items-baseline justify-between gap-2">
      <p class="text-2xl font-semibold tracking-tight tabular-nums text-ink">{{ value }}</p>
      <span
        v-if="delta"
        class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium tabular-nums"
        :class="{
          'bg-emerald-50 text-emerald-700': deltaType === 'positive',
          'bg-amber-50 text-amber-700': deltaType === 'negative',
          'bg-slate-100 text-ink-muted': !deltaType || deltaType === 'neutral',
        }"
      >
        {{ delta }}
      </span>
    </div>
  </div>
</template>
