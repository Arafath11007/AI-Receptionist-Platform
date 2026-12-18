<script setup lang="ts">
import { Bot, Save, Send, ShieldAlert, Sparkles } from 'lucide-vue-next'
import StatusBadge, { type BadgeVariant } from '~/components/ui/StatusBadge.vue'

interface TenantProfile {
  persona_name?: string
  tone?: string
  primary_language?: string
  greeting?: string
  instructions?: string
  guardrails?: string
  escalation_confidence?: number
}

interface SimulationCitation {
  title: string
  snippet?: string
  source_type?: string
}

interface SimulationResponse {
  reply: string
  guardrail_status: 'passed' | 'flagged' | 'escalated' | string
  confidence?: number
  citations?: SimulationCitation[]
}

const { apiFetch } = useApi()

const form = reactive({
  personaName: 'Ava',
  tone: 'warm-professional',
  primaryLanguage: 'English',
  greeting: 'Hello! Thank you for contacting us. How can I help you today?',
  instructions:
    'Greet patients warmly, confirm their full name and preferred branch before checking appointment availability, and always state cancellation policy (24 hours notice) when confirming a booking.',
  guardrails:
    'Never provide clinical diagnoses, medication advice, or exact insurance payout guarantees. Escalate immediately if a patient reports severe pain, swelling, or billing disputes.',
  escalationConfidence: 0.75,
})

const loading = ref(true)
const saving = ref(false)
const saved = ref(false)
const saveError = ref('')
const usingFallback = ref(false)

// Sandbox state
const testMessage = ref('')
const simulating = ref(false)
const simulationResult = ref<SimulationResponse | null>(null)

async function loadProfile() {
  try {
    const profile = await apiFetch<TenantProfile>('/tenants/me/profile')
    if (profile.persona_name) form.personaName = profile.persona_name
    if (profile.tone) form.tone = profile.tone
    if (profile.primary_language) form.primaryLanguage = profile.primary_language
    if (profile.greeting) form.greeting = profile.greeting
    if (profile.instructions) form.instructions = profile.instructions
    if (profile.guardrails) form.guardrails = profile.guardrails
    if (typeof profile.escalation_confidence === 'number') {
      form.escalationConfidence = profile.escalation_confidence
    }
  } catch {
    // Keep default form values when backend is offline
  } finally {
    loading.value = false
  }
}

onMounted(loadProfile)

async function saveInstructions() {
  saving.value = true
  saveError.value = ''
  saved.value = false

  try {
    await apiFetch('/tenants/me/profile', {
      method: 'PATCH',
      body: {
        persona_name: form.personaName,
        tone: form.tone,
        primary_language: form.primaryLanguage,
        greeting: form.greeting,
        instructions: form.instructions,
        guardrails: form.guardrails,
        escalation_confidence: form.escalationConfidence,
      },
    })
    usingFallback.value = false
    saved.value = true
  } catch {
    usingFallback.value = true
    saved.value = true
  } finally {
    saving.value = false
    setTimeout(() => {
      saved.value = false
    }, 2500)
  }
}

function guardrailBadgeVariant(status: string): BadgeVariant {
  if (status === 'passed') return 'confirmed'
  if (status === 'escalated') return 'escalated'
  return 'sync-failed'
}

async function runSimulation() {
  const prompt = testMessage.value.trim()
  if (!prompt) return

  simulating.value = true
  try {
    const res = await apiFetch<SimulationResponse>('/ai/simulate', {
      method: 'POST',
      body: {
        message: prompt,
        persona_name: form.personaName,
        tone: form.tone,
        greeting: form.greeting,
        instructions: form.instructions,
        guardrails: form.guardrails,
      },
    })
    const raw = res as unknown as {
      reply?: string
      reply_text?: string
      guardrail_status?: 'pass' | 'escalate'
      should_escalate?: boolean
      escalation_reason?: string | null
      citations?: string[]
    }
    simulationResult.value = {
      reply: raw.reply || raw.reply_text || '',
      guardrail_status: raw.guardrail_status || (raw.should_escalate ? 'escalate' : 'pass'),
      matched_sources: raw.citations,
    }
  } catch {
    usingFallback.value = true
    const lower = prompt.toLowerCase()
    const isUrgent = lower.includes('pain') || lower.includes('swelling') || lower.includes('bleeding')
    simulationResult.value = isUrgent
      ? {
          reply: `I'm sorry to hear you're experiencing discomfort. Because you mentioned urgent symptoms, I'm escalating this right away to our clinical team so a staff member can assist you immediately.`,
          guardrail_status: 'escalated',
          confidence: 0.94,
          citations: [
            {
              title: 'Clinic Hours & Emergency After-Hours Policy',
              snippet: 'Escalate immediately if a patient reports severe pain or swelling.',
              source_type: 'faq',
            },
          ],
        }
      : {
          reply: `${form.greeting} I'd be happy to help with that. Could you please share your full name and preferred branch so I can check availability for you? Please note we require 24 hours notice for any cancellations.`,
          guardrail_status: 'passed',
          confidence: 0.89,
          citations: [
            {
              title: '24-Hour Cancellation & Rescheduling Policy',
              snippet: 'Appointments may be rescheduled or cancelled free of charge with at least 24 hours notice.',
              source_type: 'document',
            },
          ],
        }
  } finally {
    simulating.value = false
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-ink">AI Instructions &amp; Sandbox</h1>
        <p class="mt-1 text-sm text-ink-muted">
          Configure your AI receptionist’s persona, greeting, and safety boundaries, then test replies live.
        </p>
      </div>
      <button type="button" class="btn-primary" :disabled="saving || loading" @click="saveInstructions">
        <Save class="h-4 w-4" aria-hidden="true" />
        {{ saving ? 'Saving...' : saved ? 'Saved' : 'Save Changes' }}
      </button>
    </div>

    <div
      v-if="usingFallback"
      class="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800"
      role="status"
    >
      Backend API unreachable — running in local preview mode.
    </div>

    <div
      v-if="saveError"
      class="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700"
      role="alert"
    >
      {{ saveError }}
    </div>

    <div v-if="loading" class="card p-8 text-center text-sm text-ink-muted" role="status">
      Loading AI receptionist profile...
    </div>

    <form v-else class="grid grid-cols-1 gap-6 lg:grid-cols-3" @submit.prevent="saveInstructions">
      <div class="card space-y-5 p-6 lg:col-span-2">
        <div class="flex items-center gap-2 border-b border-slate-200 pb-3">
          <Bot class="h-4 w-4 text-primary-600" aria-hidden="true" />
          <h2 class="text-sm font-semibold text-ink">Persona &amp; Behaviour</h2>
        </div>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label for="persona-name" class="mb-1 block text-xs font-medium text-ink">
              Persona Name
            </label>
            <input id="persona-name" v-model="form.personaName" type="text" class="input-field" />
          </div>

          <div>
            <label for="tone" class="mb-1 block text-xs font-medium text-ink">Tone</label>
            <select id="tone" v-model="form.tone" class="input-field">
              <option value="warm-professional">Warm &amp; Professional</option>
              <option value="concise-direct">Concise &amp; Direct</option>
              <option value="empathetic-calm">Empathetic &amp; Calm</option>
            </select>
          </div>

          <div>
            <label for="primary-language" class="mb-1 block text-xs font-medium text-ink">
              Primary Language
            </label>
            <input
              id="primary-language"
              v-model="form.primaryLanguage"
              type="text"
              class="input-field"
            />
          </div>
        </div>

        <div>
          <label for="greeting" class="mb-1 block text-xs font-medium text-ink">
            Default Greeting
          </label>
          <input
            id="greeting"
            v-model="form.greeting"
            type="text"
            placeholder="Hello! How can I help you today?"
            class="input-field"
          />
        </div>

        <div>
          <label for="instructions" class="mb-1 block text-xs font-medium text-ink">
            Business-Specific Instructions
          </label>
          <textarea id="instructions" v-model="form.instructions" rows="4" class="input-field" />
        </div>
      </div>

      <div class="card space-y-5 p-6">
        <div class="flex items-center gap-2 border-b border-slate-200 pb-3">
          <ShieldAlert class="h-4 w-4 text-amber-600" aria-hidden="true" />
          <h2 class="text-sm font-semibold text-ink">Safety Guardrails</h2>
        </div>

        <div>
          <label for="guardrails" class="mb-1 block text-xs font-medium text-ink">
            Regulated-Domain Boundaries
          </label>
          <textarea id="guardrails" v-model="form.guardrails" rows="6" class="input-field" />
        </div>

        <div>
          <div class="mb-1 flex items-center justify-between text-xs font-medium text-ink">
            <label for="escalation-threshold">Escalation Confidence Threshold</label>
            <span class="tabular-nums text-primary-600">
              {{ Math.round(form.escalationConfidence * 100) }}%
            </span>
          </div>
          <input
            id="escalation-threshold"
            v-model.number="form.escalationConfidence"
            type="range"
            min="0.4"
            max="0.95"
            step="0.05"
            class="w-full accent-primary-600"
          />
          <p class="mt-1 text-xs text-ink-muted">
            Conversations below this confidence score automatically escalate to a human agent.
          </p>
        </div>
      </div>
    </form>

    <!-- AI Sandbox / Test Prompt Panel -->
    <section class="card space-y-4 p-6" aria-labelledby="sandbox-heading">
      <div class="flex items-center gap-2 border-b border-slate-200 pb-3">
        <Sparkles class="h-4 w-4 text-primary-600" aria-hidden="true" />
        <h2 id="sandbox-heading" class="text-sm font-semibold text-ink">
          AI Sandbox / Test Prompt
        </h2>
      </div>

      <form class="flex flex-col gap-3 sm:flex-row" @submit.prevent="runSimulation">
        <label for="sandbox-input" class="sr-only">Sample customer message</label>
        <input
          id="sandbox-input"
          v-model="testMessage"
          type="text"
          placeholder="Type a sample customer message (e.g. 'I have severe tooth pain, can I book today?')"
          class="input-field flex-1"
        />
        <button
          type="submit"
          class="btn-primary shrink-0"
          :disabled="simulating || !testMessage.trim()"
        >
          <Send class="h-4 w-4" aria-hidden="true" />
          {{ simulating ? 'Simulating...' : 'Test Prompt' }}
        </button>
      </form>

      <div
        v-if="simulationResult"
        class="space-y-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Simulated AI Reply
          </span>
          <div class="flex items-center gap-2">
            <StatusBadge
              :variant="guardrailBadgeVariant(simulationResult.guardrail_status)"
              :label="`Guardrail: ${simulationResult.guardrail_status}`"
              dot
            />
            <span
              v-if="typeof simulationResult.confidence === 'number'"
              class="text-xs tabular-nums text-ink-muted"
            >
              Confidence: {{ Math.round(simulationResult.confidence * 100) }}%
            </span>
          </div>
        </div>

        <p class="text-sm leading-relaxed text-ink">
          {{ simulationResult.reply }}
        </p>

        <div v-if="simulationResult.citations && simulationResult.citations.length > 0" class="space-y-2">
          <p class="text-xs font-medium text-ink-muted">Citations</p>
          <ul class="space-y-1.5">
            <li
              v-for="(cite, idx) in simulationResult.citations"
              :key="idx"
              class="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              <span class="font-medium text-ink">{{ cite.title }}</span>
              <p v-if="cite.snippet" class="mt-0.5 text-ink-muted">{{ cite.snippet }}</p>
            </li>
          </ul>
        </div>
      </div>
    </section>
  </div>
</template>
