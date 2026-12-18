<script setup lang="ts">
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2, Lock } from 'lucide-vue-next'

definePageMeta({
  layout: 'auth',
})

useHead({
  title: 'Reset Password — FrontDesk AI',
})

const route = useRoute()
const { apiFetch } = useApi()

const token = computed(() => (typeof route.query.token === 'string' ? route.query.token.trim() : ''))

const newPassword = ref('')
const confirmPassword = ref('')
const errorMessage = ref<string | null>(null)
const isSubmitting = ref(false)
const isResetSuccess = ref(false)

async function handleSubmit() {
  errorMessage.value = null

  if (!token.value) {
    errorMessage.value = 'Reset token is missing or invalid. Please request a new password reset link.'
    return
  }

  if (!newPassword.value || newPassword.value.length < 8) {
    errorMessage.value = 'Password must be at least 8 characters.'
    return
  }

  if (newPassword.value !== confirmPassword.value) {
    errorMessage.value = 'Passwords do not match.'
    return
  }

  isSubmitting.value = true
  try {
    await apiFetch('/auth/reset-password', {
      method: 'POST',
      body: {
        token: token.value,
        new_password: newPassword.value,
      },
    })
    isResetSuccess.value = true
  } catch (err: unknown) {
    const fetchError = err as { data?: { detail?: string; message?: string }; message?: string }
    errorMessage.value =
      fetchError?.data?.detail ||
      fetchError?.data?.message ||
      'Unable to reset your password. The link may have expired.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div>
    <div class="mb-6 text-center">
      <h1 class="text-2xl font-semibold tracking-tight text-ink">
        Set a new password
      </h1>
      <p class="mt-1.5 text-sm text-ink-muted">
        Choose a strong password for your account
      </p>
    </div>

    <div
      v-if="isResetSuccess"
      role="status"
      class="space-y-4 rounded-lg border border-border bg-surface p-4 text-center"
    >
      <div class="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-accent/10 text-accent">
        <CheckCircle2 class="h-5 w-5" aria-hidden="true" />
      </div>
      <div class="space-y-1">
        <p class="text-sm font-medium text-ink">
          Password updated
        </p>
        <p class="text-sm text-ink-muted">
          Your password has been reset. You can now sign in with your new password.
        </p>
      </div>
      <NuxtLink
        to="/login"
        class="inline-flex w-full items-center justify-center rounded-lg bg-accent px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-accent-hover focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2"
      >
        Continue to sign in
      </NuxtLink>
    </div>

    <template v-else>
      <div
        v-if="!token"
        role="alert"
        class="mb-5 flex items-start gap-2.5 rounded-lg border border-status-danger/30 bg-status-danger/10 p-3 text-sm text-status-danger"
      >
        <AlertCircle class="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <span>This password reset link is missing a token. Please request a new one.</span>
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
          <label for="reset-new-password" class="block text-sm font-medium text-ink">
            New password
          </label>
          <div class="relative mt-1.5">
            <Lock
              class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
              aria-hidden="true"
            />
            <input
              id="reset-new-password"
              v-model="newPassword"
              type="password"
              name="new_password"
              autocomplete="new-password"
              required
              minlength="8"
              placeholder="At least 8 characters"
              class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            >
          </div>
        </div>

        <div>
          <label for="reset-confirm-password" class="block text-sm font-medium text-ink">
            Confirm password
          </label>
          <div class="relative mt-1.5">
            <Lock
              class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
              aria-hidden="true"
            />
            <input
              id="reset-confirm-password"
              v-model="confirmPassword"
              type="password"
              name="confirm_password"
              autocomplete="new-password"
              required
              minlength="8"
              placeholder="Re-enter your password"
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
          <span>{{ isSubmitting ? 'Resetting password...' : 'Reset password' }}</span>
        </button>
      </form>

      <p class="mt-6 text-center text-sm text-ink-muted">
        <NuxtLink
          to="/login"
          class="inline-flex items-center gap-1.5 font-medium text-accent hover:text-accent-hover focus:outline-none focus:underline"
        >
          <ArrowLeft class="h-4 w-4" aria-hidden="true" />
          <span>Back to sign in</span>
        </NuxtLink>
      </p>
    </template>
  </div>
</template>
