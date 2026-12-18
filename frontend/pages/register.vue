<script setup lang="ts">
import { AlertCircle, Building2, Loader2, Lock, Mail, User } from 'lucide-vue-next'

definePageMeta({
  layout: 'auth',
})

useHead({
  title: 'Create Account — FrontDesk AI',
})

const authStore = useAuthStore()

const businessName = ref('')
const fullName = ref('')
const email = ref('')
const password = ref('')
const errorMessage = ref<string | null>(null)
const isSubmitting = ref(false)

const emailError = computed(() => {
  if (!email.value) return ''
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value) ? '' : 'Enter a valid email address.'
})

const passwordError = computed(() => {
  if (!password.value) return ''
  return password.value.length >= 8 ? '' : 'Password must be at least 8 characters long.'
})

async function handleSubmit() {
  errorMessage.value = null

  if (!businessName.value.trim() || !fullName.value.trim() || !email.value.trim() || !password.value) {
    errorMessage.value = 'All fields are required.'
    return
  }

  if (emailError.value) {
    errorMessage.value = emailError.value
    return
  }

  if (password.value.length < 8) {
    errorMessage.value = 'Password must be at least 8 characters long.'
    return
  }

  isSubmitting.value = true
  try {
    await authStore.register({
      tenant_name: businessName.value.trim(),
      full_name: fullName.value.trim(),
      email: email.value.trim(),
      password: password.value,
    })
    await navigateTo('/onboarding')
  } catch (err: unknown) {
    const fetchError = err as { data?: { detail?: string; message?: string }; message?: string }
    errorMessage.value =
      fetchError?.data?.detail ||
      fetchError?.data?.message ||
      'Unable to create account. Please check your details and try again.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div>
    <div class="mb-6 text-center">
      <h1 class="text-2xl font-semibold tracking-tight text-ink">
        Create your workspace
      </h1>
      <p class="mt-1.5 text-sm text-ink-muted">
        Set up your business and AI receptionist in minutes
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
        <label for="register-business" class="block text-sm font-medium text-ink">
          Business name
        </label>
        <div class="relative mt-1.5">
          <Building2
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            id="register-business"
            v-model="businessName"
            type="text"
            name="tenant_name"
            autocomplete="organization"
            required
            placeholder="Acme Dental Clinic"
            class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          >
        </div>
      </div>

      <div>
        <label for="register-name" class="block text-sm font-medium text-ink">
          Full name
        </label>
        <div class="relative mt-1.5">
          <User
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            id="register-name"
            v-model="fullName"
            type="text"
            name="full_name"
            autocomplete="name"
            required
            placeholder="Jane Doe"
            class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          >
        </div>
      </div>

      <div>
        <label for="register-email" class="block text-sm font-medium text-ink">
          Work email
        </label>
        <div class="relative mt-1.5">
          <Mail
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            id="register-email"
            v-model="email"
            type="email"
            name="email"
            autocomplete="email"
            required
            placeholder="jane@acmedental.com"
            class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            :aria-invalid="Boolean(emailError)"
            :aria-describedby="emailError ? 'register-email-error' : undefined"
          >
        </div>
        <p v-if="emailError" id="register-email-error" class="mt-1 text-xs text-status-danger">
          {{ emailError }}
        </p>
      </div>

      <div>
        <label for="register-password" class="block text-sm font-medium text-ink">
          Password
        </label>
        <div class="relative mt-1.5">
          <Lock
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
            aria-hidden="true"
          />
          <input
            id="register-password"
            v-model="password"
            type="password"
            name="password"
            autocomplete="new-password"
            required
            minlength="8"
            placeholder="Minimum 8 characters"
            class="block w-full rounded-lg border border-border bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            :aria-invalid="Boolean(passwordError)"
            :aria-describedby="passwordError ? 'register-password-error' : undefined"
          >
        </div>
        <p v-if="passwordError" id="register-password-error" class="mt-1 text-xs text-status-danger">
          {{ passwordError }}
        </p>
      </div>

      <button
        type="submit"
        :disabled="isSubmitting"
        class="mt-2 flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-accent-hover focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
      >
        <Loader2 v-if="isSubmitting" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>{{ isSubmitting ? 'Creating workspace...' : 'Create account' }}</span>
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
