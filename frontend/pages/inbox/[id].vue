<script setup lang="ts">
const route = useRoute()
const conversationId = computed(() => String(route.params.id))
</script>

<template>
  <div class="space-y-4">
    <div>
      <h1 class="text-xl font-semibold tracking-tight text-slate-900">Unified Inbox</h1>
      <p class="mt-0.5 text-sm text-slate-500">
        Manage WhatsApp, SMS, and Email conversations with live AI handover controls.
      </p>
    </div>

    <DomainInboxWorkspace :initial-conversation-id="conversationId" />
  </div>
</template>
