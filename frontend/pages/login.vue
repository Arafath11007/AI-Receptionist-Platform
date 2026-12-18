<script setup lang="ts">
import { AlertCircle, Loader2, Lock, Mail } from 'lucide-vue-next'

definePageMeta({
  layout: 'auth',
})

useHead({
  title: 'Sign In — FrontDesk AI',
})

const authStore = useAuthStore()

const email = ref('')
const password = ref('')
const errorMessage = ref<string | null>(null)
const isSubmitting = ref(false)

const emailError = computed(() => {
  if (!email.value) return ''
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value) ? '' : 'Enter a valid email address.'
})

async function handleSubmit() {
  errorMessage.value = null

  if (!email.value.trim() || !password.value) {
    errorMessage.value = 'Please enter both your email and password.'
    return
  }

  if (emailError.value) {
    errorMessage.value = emailError.value
    return
  }

  isSubmitting.value = true
  try {
    await authStore.login({
      email: email.value.trim(),
      password: password.value,
    })
    await navigateTo('/dashboard')
  } catch (err: unknown) {
    const fetchError = err as { data?: { detail?: string; message?: string }; message?: string }
    errorMessage.value =
      fetchError?.data?.detail ||
      fetchError?.data?.message ||
      'Invalid email or password. Please try again.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div>
    <div class="mb-6 text-center">
      <h1 class="text-2xl font-semibold tracking-tight text-ink">
        Welcome back
      </h1>
      <p class="mt-1.5 text-sm text-ink-muted">
        Sign in to manage your AI receptionist
      </p>
    </div>

    <div
      v-if="errorMessage"
      role="alert"
      class="mb-5 flex items-start gap-2.5 rounded-lg border border-status-danger/30 bg-status-danger/10 p-3 text-sm text-status-danger"
    >
      <AlertCircle class="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
      <span>{{ errorMessage }}</span>
    </div>

    <form class="space-y-4" novalidate @submit.prevent="handleSubmit">
      <div>
        <label for="login-email" class="block text-sm font-medium text-ink">
          Email address
        </label>
        <div class="relative mt-1.5">
          <Mail
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            id="login-email"
            v-model="email"
            type="email"
            name="email"
            autocomplete="email"
            required
            placeholder="you@company.com"
            class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            :aria-invalid="Boolean(emailError)"
            :aria-describedby="emailError ? 'login-email-error' : undefined"
          >
        </div>
        <p v-if="emailError" id="login-email-error" class="mt-1 text-xs text-status-danger">
          {{ emailError }}
        </p>
      </div>

      <div>
        <div class="flex items-center justify-between">
          <label for="login-password" class="block text-sm font-medium text-ink">
            Password
          </label>
          <NuxtLink
            to="/forgot-password"
            class="text-xs font-medium text-accent hover:text-accent-hover focus:outline-none focus:underline"
          >
            Forgot password?
          </NuxtLink>
        </div>
        <div class="relative mt-1.5">
          <Lock
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            id="login-password"
            v-model="password"
            type="password"
            name="password"
            autocomplete="current-password"
            required
            placeholder="••••••••"
            class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          >
        </div>
      </div>

      <button
        type="submit"
        :disabled="isSubmitting"
        class="mt-2 flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-accent-hover focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
      >
        <Loader2 v-if="isSubmitting" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>{{ isSubmitting ? 'Signing in...' : 'Sign in' }}</span>
      </button>
    </form>

    <p class="mt-6 text-center text-sm text-ink-muted">
      Don't have an account?
      <NuxtLink
        to="/register"
        class="font-medium text-accent hover:text-accent-hover focus:outline-none focus:underline"
      >
        Create one
      </NuxtLink>
    </p>
  </div>
</template>
