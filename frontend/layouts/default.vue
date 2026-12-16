<template>
  <div class="flex min-h-screen bg-surface-muted text-ink">
    <LayoutSidebarNav />
    <LayoutMobileNavDrawer />

    <div class="flex min-w-0 flex-1 flex-col">
      <LayoutTopBar />
      <main class="flex-1 p-4 sm:p-6">
        <div class="mx-auto max-w-7xl">
          <slot />
        </div>
      </main>
    </div>
  </div>
</template>
