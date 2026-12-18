<script setup lang="ts">
import { AlertCircle, Loader2, Lock, User } from 'lucide-vue-next'
import type { AuthResponse } from '~/stores/auth'

definePageMeta({
  layout: 'auth',
})

useHead({
  title: 'Accept Invite — FrontDesk AI',
})

const route = useRoute()
const authStore = useAuthStore()
const { apiFetch } = useApi()

const token = computed(() => (typeof route.query.token === 'string' ? route.query.token.trim() : ''))

const fullName = ref('')
const password = ref('')
const errorMessage = ref<string | null>(null)
const isSubmitting = ref(false)

async function handleSubmit() {
  errorMessage.value = null

  if (!token.value) {
    errorMessage.value = 'Invite token is missing or invalid. Please check your invitation email.'
    return
  }

  if (!fullName.value.trim()) {
    errorMessage.value = 'Please enter your full name.'
    return
  }

  if (!password.value || password.value.length < 8) {
    errorMessage.value = 'Password must be at least 8 characters.'
    return
  }

  isSubmitting.value = true
  try {
    const response = await apiFetch<AuthResponse>('/auth/accept-invite', {
      method: 'POST',
      body: {
        token: token.value,
        full_name: fullName.value.trim(),
        password: password.value,
      },
    })
    authStore.setSession(response)
    await navigateTo('/')
  } catch (err: unknown) {
    const fetchError = err as { data?: { detail?: string; message?: string }; message?: string }
    errorMessage.value =
      fetchError?.data?.detail ||
      fetchError?.data?.message ||
      'Unable to accept invite. The link may have expired.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div>
    <div class="mb-6 text-center">
      <h1 class="text-2xl font-semibold tracking-tight text-ink">
        Accept your invitation
      </h1>
      <p class="mt-1.5 text-sm text-ink-muted">
        Complete your profile to join your team on FrontDesk AI
      </p>
    </div>

    <div
      v-if="!token"
      role="alert"
      class="mb-5 flex items-start gap-2.5 rounded-lg border border-status-danger/30 bg-status-danger/10 p-3 text-sm text-status-danger"
    >
      <AlertCircle class="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>This invitation link is missing a token. Please open the link from your email again.</span>
    </div>

    <div
      v-else-if="errorMessage"
      role="alert"
      class="mb-5 flex items-start gap-2.5 rounded-lg border border-status-danger/30 bg-status-danger/10 p-3 text-sm text-status-danger"
    >
      <AlertCircle class="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{{ errorMessage }}</span>
    </div>

    <form class="space-y-4" novalidate @submit.prevent="handleSubmit">
      <div>
        <label for="invite-full-name" class="block text-sm font-medium text-ink">
          Full name
        </label>
        <div class="relative mt-1.5">
          <User
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            id="invite-full-name"
            v-model="fullName"
            type="text"
            name="full_name"
            autocomplete="name"
            required
            placeholder="Alex Rivera"
            class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          >
        </div>
      </div>

      <div>
        <label for="invite-password" class="block text-sm font-medium text-ink">
          Password
        </label>
        <div class="relative mt-1.5">
          <Lock
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            id="invite-password"
            v-model="password"
            type="password"
            name="password"
            autocomplete="new-password"
            required
            minlength="8"
            placeholder="At least 8 characters"
            class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          >
        </div>
      </div>

      <button
        type="submit"
        :disabled="isSubmitting || !token"
        class="mt-2 flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-accent-hover focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
      >
        <Loader2 v-if="isSubmitting" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>{{ isSubmitting ? 'Joining team...' : 'Join team' }}</span>
      </button>
    </form>

    <p class="mt-6 text-center text-sm text-ink-muted">
      Already have an account?
      <NuxtLink
        to="/login"
        class="font-medium text-accent hover:text-accent-hover focus:outline-none focus:underline"
      >
        Sign in
      </NuxtLink>
    </p>
  </div>
</template>
