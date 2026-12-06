<script setup lang="ts">
import { ref } from 'vue'
import { useAiChat } from '../composables/useAiChat'

defineProps<{
  title?: string | null
}>()

defineEmits<{
  (e: 'menu'): void
}>()

const { togglePanel } = useAiChat()

const menuButtonRef = ref<HTMLButtonElement | null>(null)

function getMenuAnchor() {
  const el = menuButtonRef.value
  if (!el) return null
  const rect = el.getBoundingClientRect()
  return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 }
}

defineExpose({ getMenuAnchor })
</script>

<template>
  <header
    data-app-topbar
    class="app-topbar z-50 flex w-full shrink-0 flex-col bg-surface shadow-sm"
  >
    <div class="app-topbar__inner flex h-16 w-full items-center px-4">
      <button
        ref="menuButtonRef"
        data-menu-anchor
        class="menu-entry-btn flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-on-surface-variant transition-colors hover:bg-surface-container-high active:scale-95"
        aria-label="打开菜单"
        @click="$emit('menu')"
      >
        <span class="material-symbols-outlined">menu</span>
      </button>
      <h1 class="flex-1 text-center font-display text-lg font-bold tracking-tight text-primary">
        {{ title ?? '拾光' }}
      </h1>
      <button
        class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-primary transition-colors hover:bg-surface-container-high active:scale-95"
        aria-label="打开 AI 助手"
        @click="togglePanel"
      >
        <span class="material-symbols-outlined">auto_awesome</span>
      </button>
    </div>
  </header>
</template>

<style scoped>
.app-topbar {
  position: relative;
  flex-shrink: 0;
  z-index: 50;
  width: 100%;
  padding-top: var(--safe-top);
  padding-left: var(--safe-left);
  padding-right: var(--safe-right);
}

@media (min-width: 600px) {
  .app-topbar {
    max-width: none;
  }
}

.menu-entry-btn {
  position: relative;
  z-index: 51;
}
</style>
