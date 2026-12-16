<script setup lang="ts">
export type BadgeVariant =
  | 'ai-active'
  | 'human-takeover'
  | 'escalated'
  | 'confirmed'
  | 'pending-sync'
  | 'sync-failed'
  | 'neutral'

const props = withDefaults(
  defineProps<{
    variant?: BadgeVariant
    label: string
    dot?: boolean
  }>(),
  {
    variant: 'neutral',
    dot: false,
  }
)

const variantClasses: Record<BadgeVariant, string> = {
  'ai-active': 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  'human-takeover': 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  escalated: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  confirmed: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  'pending-sync': 'bg-slate-100 text-slate-700 ring-slate-500/20',
  'sync-failed': 'bg-red-50 text-red-700 ring-red-600/20',
  neutral: 'bg-slate-100 text-slate-700 ring-slate-500/20',
}

const dotClasses: Record<BadgeVariant, string> = {
  'ai-active': 'bg-emerald-500',
  'human-takeover': 'bg-indigo-500',
  escalated: 'bg-amber-500',
  confirmed: 'bg-emerald-500',
  'pending-sync': 'bg-slate-400',
  'sync-failed': 'bg-red-500',
  neutral: 'bg-slate-400',
}
</script>

<template>
  <span
    class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset"
    :class="variantClasses[props.variant]"
  >
    <span
      v-if="props.dot"
      class="h-1.5 w-1.5 rounded-full"
      :class="dotClasses[props.variant]"
      aria-hidden="true"
    />
    {{ props.label }}
  </span>
</template>
