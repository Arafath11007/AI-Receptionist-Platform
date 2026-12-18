const env = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env ?? {}

export default defineNuxtConfig({
  experimental: { appManifest: false },
  compatibilityDate: '2025-01-01',
  devtools: { enabled: true },

  modules: [
    '@nuxtjs/tailwindcss',
    '@pinia/nuxt',
  ],

  runtimeConfig: {
    public: {
      apiBase: env.NUXT_PUBLIC_API_BASE || 'http://localhost:8001/api/v1',
      wsBase: env.NUXT_PUBLIC_WS_BASE || '',
    },
  },

  css: ['~/assets/css/main.css'],

  app: {
    head: {
      title: 'FrontDesk AI — AI Receptionist Platform',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'description', content: 'AI Receptionist & Front Desk Management Platform' },
      ],
      htmlAttrs: {
        lang: 'en',
      },
    },
  },

  typescript: {
    strict: true,
    typeCheck: false,
  },
})
