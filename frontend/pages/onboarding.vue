<script setup lang="ts">
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Bot,
  Building2,
  Check,
  Loader2,
  MessageSquare,
  Phone,
  Mail,
} from 'lucide-vue-next'

definePageMeta({
  layout: 'auth',
})

useHead({
  title: 'Onboarding — FrontDesk AI',
})

const authStore = useAuthStore()
const { apiFetch } = useApi()

const currentStep = ref(1)
const isSaving = ref(false)
const errorMessage = ref<string | null>(null)

const steps = [
  { id: 1, title: 'Business Profile', icon: Building2 },
  { id: 2, title: 'AI Persona', icon: Bot },
  { id: 3, title: 'First Channel', icon: MessageSquare },
]

// Step 1: Business Profile & Timezone
const businessName = ref(authStore.tenant?.name || '')
const industry = ref(authStore.tenant?.industry || 'Healthcare & Clinics')
const timezone = ref(authStore.tenant?.timezone || 'America/New_York')

const industries = [
  'Healthcare & Clinics',
  'Dental Practice',
  'Salon & Spa',
  'Legal & Consulting',
  'Home Services',
  'Hospitality & Restaurants',
  'Other',
]

const timezones = [
  'America/New_York',
  'America/Chicago',
  'America/Denver',
  'America/Los_Angeles',
  'Europe/London',
  'Europe/Berlin',
  'Asia/Dubai',
  'Asia/Singapore',
  'Australia/Sydney',
]

// Step 2: AI Receptionist Persona & Greeting
const receptionistName = ref('Aria')
const tone = ref<'warm' | 'professional' | 'concise'>('warm')
const greetingMessage = ref(
  'Hello! Thank you for reaching out. I am Aria, your virtual receptionist. How can I help you today?',
)

// Step 3: Connect First Channel placeholder
const selectedChannel = ref<'whatsapp' | 'sms' | 'email' | null>('whatsapp')

function nextStep() {
  errorMessage.value = null
  if (currentStep.value === 1 && !businessName.value.trim()) {
    errorMessage.value = 'Please enter your business name.'
    return
  }
  if (currentStep.value < 3) {
    currentStep.value += 1
  }
}

function prevStep() {
  errorMessage.value = null
  if (currentStep.value > 1) {
    currentStep.value -= 1
  }
}

const isLoadingTenant = ref(false)

interface TenantMeResponse {
  id: string
  name: string
  slug: string
  plan: string
  status: string
  business_profile?: {
    id: string
    tenant_id: string
    industry: string | null
    greeting: string | null
    tone: string
    escalation_email: string | null
    business_hours_json: Record<string, unknown>
  } | null
}

onMounted(async () => {
  isLoadingTenant.value = true
  try {
    const tenant = await apiFetch<TenantMeResponse>('/tenants/me')
    if (tenant) {
      if (tenant.name) businessName.value = tenant.name
      if (tenant.business_profile?.industry) industry.value = tenant.business_profile.industry
      if (tenant.business_profile?.greeting) greetingMessage.value = tenant.business_profile.greeting
      if (
        tenant.business_profile?.tone === 'warm' ||
        tenant.business_profile?.tone === 'professional' ||
        tenant.business_profile?.tone === 'concise'
      ) {
        tone.value = tenant.business_profile.tone
      }
    }
  } catch {
    // Keep defaults if tenant fetch fails
  } finally {
    isLoadingTenant.value = false
  }
})

async function completeOnboarding() {
  errorMessage.value = null
  isSaving.value = true
  try {
    await apiFetch('/tenants/me/profile', {
      method: 'PATCH',
      body: {
        industry: industry.value,
        tone: tone.value,
        greeting: greetingMessage.value.trim(),
      },
    })

    const branchName = businessName.value.trim()
      ? `${businessName.value.trim()} — Main`
      : 'Main Branch'

    await apiFetch('/tenants/me/branches', {
      method: 'POST',
      body: {
        name: branchName,
        timezone: timezone.value,
        is_default: true,
      },
    })

    await navigateTo('/dashboard')
  } catch (err: unknown) {
    const message =
      err instanceof Error ? err.message : 'Failed to save onboarding settings. Please try again.'
    errorMessage.value = message
  } finally {
    isSaving.value = false
  }
}
</script>

<template>
  <div>
    <div class="mb-6">
      <h1 class="text-xl font-semibold tracking-tight text-ink text-center">
        Set up your workspace
      </h1>
      <p class="mt-1 text-xs text-ink-muted text-center">
        Step {{ currentStep }} of {{ steps.length }}
      </p>

      <!-- Progress Indicator -->
      <nav aria-label="Onboarding progress" class="mt-5">
        <ol class="flex items-center justify-between gap-2">
          <li
            v-for="step in steps"
            :key="step.id"
            :aria-current="currentStep === step.id ? 'step' : undefined"
            class="flex flex-1 flex-col items-center gap-1.5"
          >
            <div
              class="flex h-8 w-8 items-center justify-center rounded-full border text-xs font-medium transition"
              :class="[
                currentStep > step.id
                  ? 'border-status-active bg-status-active text-white'
                  : currentStep === step.id
                    ? 'border-accent bg-accent text-white'
                    : 'border-border bg-surface-muted text-ink-subtle',
              ]"
            >
              <Check v-if="currentStep > step.id" class="h-4 w-4" aria-hidden="true" />
              <span v-else>{{ step.id }}</span>
            </div>
            <span
              class="text-[11px] font-medium text-center"
              :class="currentStep >= step.id ? 'text-ink' : 'text-ink-subtle'"
            >
              {{ step.title }}
            </span>
          </li>
        </ol>
      </nav>
    </div>

    <div
      v-if="errorMessage"
      role="alert"
      class="mb-4 flex items-start gap-2.5 rounded-lg border border-status-danger/30 bg-status-danger/10 p-3 text-sm text-status-danger"
    >
      <AlertCircle class="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{{ errorMessage }}</span>
    </div>

    <!-- Step 1: Business Profile & Timezone -->
    <div v-if="currentStep === 1" class="space-y-4">
      <div>
        <label for="onboard-business" class="block text-sm font-medium text-ink">
          Business name
        </label>
        <input
          id="onboard-business"
          v-model="businessName"
          type="text"
          required
          placeholder="Acme Dental Clinic"
          class="mt-1.5 block w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
        >
      </div>

      <div>
        <label for="onboard-industry" class="block text-sm font-medium text-ink">
          Industry
        </label>
        <select
          id="onboard-industry"
          v-model="industry"
          class="mt-1.5 block w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
        >
          <option v-for="item in industries" :key="item" :value="item">
            {{ item }}
          </option>
        </select>
      </div>

      <div>
        <label for="onboard-timezone" class="block text-sm font-medium text-ink">
          Primary timezone
        </label>
        <select
          id="onboard-timezone"
          v-model="timezone"
          class="mt-1.5 block w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
        >
          <option v-for="tz in timezones" :key="tz" :value="tz">
            {{ tz }}
          </option>
        </select>
      </div>
    </div>

    <!-- Step 2: AI Receptionist Persona & Greeting -->
    <div v-else-if="currentStep === 2" class="space-y-4">
      <div>
        <label for="onboard-ai-name" class="block text-sm font-medium text-ink">
          Receptionist name
        </label>
        <input
          id="onboard-ai-name"
          v-model="receptionistName"
          type="text"
          placeholder="Aria"
          class="mt-1.5 block w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
        >
      </div>

      <div role="group" aria-labelledby="onboard-tone-label">
        <span id="onboard-tone-label" class="block text-sm font-medium text-ink">Tone of voice</span>
        <div class="mt-1.5 grid grid-cols-3 gap-2">
          <button
            v-for="option in (['warm', 'professional', 'concise'] as const)"
            :key="option"
            type="button"
            :aria-pressed="tone === option"
            class="rounded-lg border px-3 py-2 text-xs font-medium capitalize transition focus:outline-none focus:ring-2 focus:ring-accent/20"
            :class="
              tone === option
                ? 'border-accent bg-accent-light text-accent'
                : 'border-border bg-surface text-ink-muted hover:bg-surface-muted'
            "
            @click="tone = option"
          >
            {{ option }}
          </button>
        </div>
      </div>

      <div>
        <label for="onboard-greeting" class="block text-sm font-medium text-ink">
          Default greeting
        </label>
        <textarea
          id="onboard-greeting"
          v-model="greetingMessage"
          rows="3"
          class="mt-1.5 block w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
        />
      </div>
    </div>

    <!-- Step 3: Connect First Channel (Placeholder) -->
    <div v-else class="space-y-3">
      <p class="text-sm text-ink-muted">
        Choose a primary channel to connect first. You can configure credentials and additional channels anytime in Settings.
      </p>

      <div class="space-y-2.5">
        <button
          type="button"
          :aria-pressed="selectedChannel === 'whatsapp'"
          class="flex w-full items-center gap-3 rounded-xl border p-3.5 text-left transition focus:outline-none focus:ring-2 focus:ring-accent/20"
          :class="
            selectedChannel === 'whatsapp'
              ? 'border-accent bg-accent-light/50'
              : 'border-border bg-surface hover:bg-surface-muted'
          "
          @click="selectedChannel = 'whatsapp'"
        >
          <div class="flex h-9 w-9 items-center justify-center rounded-lg bg-status-active/10 text-status-active">
            <MessageSquare class="h-4 w-4" aria-hidden="true" />
          </div>
          <div class="flex-1">
            <div class="text-sm font-medium text-ink">WhatsApp Business</div>
            <div class="text-xs text-ink-subtle">Automated replies &amp; booking links</div>
          </div>
        </button>

        <button
          type="button"
          :aria-pressed="selectedChannel === 'sms'"
          class="flex w-full items-center gap-3 rounded-xl border p-3.5 text-left transition focus:outline-none focus:ring-2 focus:ring-accent/20"
          :class="
            selectedChannel === 'sms'
              ? 'border-accent bg-accent-light/50'
              : 'border-border bg-surface hover:bg-surface-muted'
          "
          @click="selectedChannel = 'sms'"
        >
          <div class="flex h-9 w-9 items-center justify-center rounded-lg bg-accent-light text-accent">
            <Phone class="h-4 w-4" aria-hidden="true" />
          </div>
          <div class="flex-1">
            <div class="text-sm font-medium text-ink">SMS / Voice</div>
            <div class="text-xs text-ink-subtle">Two-way text &amp; missed-call text-back</div>
          </div>
        </button>

        <button
          type="button"
          :aria-pressed="selectedChannel === 'email'"
          class="flex w-full items-center gap-3 rounded-xl border p-3.5 text-left transition focus:outline-none focus:ring-2 focus:ring-accent/20"
          :class="
            selectedChannel === 'email'
              ? 'border-accent bg-accent-light/50'
              : 'border-border bg-surface hover:bg-surface-muted'
          "
          @click="selectedChannel = 'email'"
        >
          <div class="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
            <Mail class="h-4 w-4" aria-hidden="true" />
          </div>
          <div class="flex-1">
            <div class="text-sm font-medium text-ink">Support Email</div>
            <div class="text-xs text-ink-subtle">Triage &amp; respond to inbound inquiries</div>
          </div>
        </button>
      </div>
    </div>

    <!-- Navigation Controls -->
    <div class="mt-6 flex items-center justify-between gap-3 pt-2 border-t border-border">
      <button
        v-if="currentStep > 1"
        type="button"
        class="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3.5 py-2 text-sm font-medium text-ink hover:bg-surface-muted focus:outline-none focus:ring-2 focus:ring-accent/20"
        @click="prevStep"
      >
        <ArrowLeft class="h-4 w-4" aria-hidden="true" />
        Back
      </button>
      <div v-else />

      <button
        v-if="currentStep < 3"
        type="button"
        class="inline-flex items-center gap-1.5 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-accent-hover focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2"
        @click="nextStep"
      >
        Continue
        <ArrowRight class="h-4 w-4" aria-hidden="true" />
      </button>

      <button
        v-else
        type="button"
        :disabled="isSaving"
        class="inline-flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-accent-hover focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
        @click="completeOnboarding"
      >
        <Loader2 v-if="isSaving" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>{{ isSaving ? 'Finishing...' : 'Go to Dashboard' }}</span>
      </button>
    </div>
  </div>
</template>
