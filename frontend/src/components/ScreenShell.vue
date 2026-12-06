<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  title: string
  eyebrow?: string
  subtitle?: string
}>()

const scrollEl = ref<HTMLElement | null>(null)
const scrolled = ref(false)

function onScroll() {
  scrolled.value = (scrollEl.value?.scrollTop ?? 0) > 44
}
</script>

<template>
  <div class="screen">
    <header class="compact-nav glass-nav" :class="{ shown: scrolled }">
      <div class="nav-inner">
        <span class="nav-title">{{ title }}</span>
        <div class="nav-actions">
          <slot name="actions" />
        </div>
      </div>
    </header>
    <div ref="scrollEl" class="scroll" @scroll.passive="onScroll">
      <div class="content">
        <header class="page-head">
          <p v-if="eyebrow" class="eyebrow">{{ eyebrow }}</p>
          <h1 class="large-title">{{ title }}</h1>
          <p v-if="subtitle" class="subtitle">{{ subtitle }}</p>
          <slot name="hero" />
        </header>
        <slot />
      </div>
    </div>
  </div>
</template>

<style scoped>
.screen {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
}

.content {
  padding: calc(env(safe-area-inset-top) + 16px) 16px 30px;
}

.page-head {
  margin-bottom: clamp(22px, 4vw, 30px);
}

.eyebrow {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--text-3);
}

.large-title {
  margin-top: 8px;
  font-size: clamp(32px, 7vw, 38px);
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.05;
}

.subtitle {
  margin-top: 10px;
  max-width: 38ch;
  font-size: 15px;
  color: var(--text-2);
  line-height: 1.65;
}

.compact-nav {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  z-index: 50;
  height: calc(44px + env(safe-area-inset-top));
  padding-top: env(safe-area-inset-top);
  border-bottom: 1px solid transparent;
  box-shadow: none;
  opacity: 0;
  pointer-events: none;
  transition:
    opacity 0.25s ease,
    border-color 0.25s ease,
    box-shadow 0.25s ease;
}

.compact-nav.shown {
  opacity: 1;
  pointer-events: auto;
  border-bottom-color: var(--hairline);
  box-shadow: 0 1px 12px rgba(0, 0, 0, 0.04);
}

.nav-inner {
  height: 44px;
  padding: 0 12px 0 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.nav-title {
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.nav-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}
</style>
