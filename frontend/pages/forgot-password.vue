<script setup lang="ts">
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2, Mail } from 'lucide-vue-next'

definePageMeta({
  layout: 'auth',
})

useHead({
  title: 'Forgot Password — FrontDesk AI',
})

const { apiFetch } = useApi()

const email = ref('')
const errorMessage = ref<string | null>(null)
const isSubmitting = ref(false)
const isSubmitted = ref(false)

const emailError = computed(() => {
  if (!email.value) return ''
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value) ? '' : 'Enter a valid email address.'
})

async function handleSubmit() {
  errorMessage.value = null

  if (!email.value.trim()) {
    errorMessage.value = 'Please enter your email address.'
    return
  }

  if (emailError.value) {
    errorMessage.value = emailError.value
    return
  }

  isSubmitting.value = true
  try {
    await apiFetch('/auth/forgot-password', {
      method: 'POST',
      body: { email: email.value.trim() },
    })
    isSubmitted.value = true
  } catch (err: unknown) {
    const fetchError = err as { data?: { detail?: string; message?: string }; message?: string }
    errorMessage.value =
      fetchError?.data?.detail ||
      fetchError?.data?.message ||
      'Unable to process your request. Please try again.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div>
    <div class="mb-6 text-center">
      <h1 class="text-2xl font-semibold tracking-tight text-ink">
        Forgot your password?
      </h1>
      <p class="mt-1.5 text-sm text-ink-muted">
        Enter your email and we'll send you a link to reset it
      </p>
    </div>

    <div
      v-if="isSubmitted"
      role="status"
      class="space-y-4 rounded-lg border border-border bg-surface p-4 text-center"
    >
      <div class="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-accent/10 text-accent">
        <CheckCircle2 class="h-5 w-5" aria-hidden="true" />
      </div>
      <div class="space-y-1">
        <p class="text-sm font-medium text-ink">
          Check your email
        </p>
        <p class="text-sm text-ink-muted">
          If an account exists for <span class="font-medium text-ink">{{ email.trim() }}</span>, we've sent password reset instructions.
        </p>
      </div>
      <NuxtLink
        to="/login"
        class="inline-flex items-center justify-center gap-1.5 text-sm font-medium text-accent hover:text-accent-hover focus:outline-none focus:underline"
      >
        <ArrowLeft class="h-4 w-4" aria-hidden="true" />
        <span>Back to sign in</span>
      </NuxtLink>
    </div>

    <template v-else>
      <div
        v-if="errorMessage"
        role="alert"
        class="mb-5 flex items-start gap-2.5 rounded-lg border border-status-danger/30 bg-status-danger/10 p-3 text-sm text-status-danger"
      >
        <AlertCircle class="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{{ errorMessage }}</span>
      </div>

      <form class="space-y-4" novalidate @submit.prevent="handleSubmit">
        <div>
          <label for="forgot-email" class="block text-sm font-medium text-ink">
            Email address
          </label>
          <div class="relative mt-1.5">
            <Mail
              class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
              aria-hidden="true"
            />
            <input
              id="forgot-email"
              v-model="email"
              type="email"
              name="email"
              autocomplete="email"
              required
              placeholder="you@company.com"
              class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              :aria-invalid="Boolean(emailError)"
              :aria-describedby="emailError ? 'forgot-email-error' : undefined"
            >
          </div>
          <p v-if="emailError" id="forgot-email-error" class="mt-1 text-xs text-status-danger">
            {{ emailError }}
          </p>
        </div>

        <button
          type="submit"
          :disabled="isSubmitting"
          class="mt-2 flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-accent-hover focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <Loader2 v-if="isSubmitting" class="h-4 w-4 animate-spin" aria-hidden="true" />
          <span>{{ isSubmitting ? 'Sending link...' : 'Send reset link' }}</span>
        </button>
      </form>

      <p class="mt-6 text-center text-sm text-ink-muted">
        Remembered your password?
        <NuxtLink
          to="/login"
          class="font-medium text-accent hover:text-accent-hover focus:outline-none focus:underline"
        >
          Sign in
        </NuxtLink>
      </p>
    </template>
  </div>
</template>
