<script setup lang="ts">
import { usePageChrome } from '../composables/usePageChrome'

defineProps<{
  title: string
  shown: boolean
}>()

const { action } = usePageChrome()
</script>

<template>
  <header class="compact-nav" :class="{ shown }" :aria-hidden="!shown">
    <div class="compact-nav__inner">
      <span class="compact-nav__title">{{ title }}</span>
      <button
        v-if="action"
        type="button"
        class="compact-nav__action"
        :aria-label="action.ariaLabel ?? action.label"
        @click="action.onClick"
      >
        <span
          v-if="action.icon"
          class="material-symbols-outlined compact-nav__icon"
        >{{ action.icon }}</span>
        {{ action.label }}
      </button>
    </div>
  </header>
</template>

<style scoped>
.compact-nav {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  z-index: 40;
  height: calc(44px + var(--safe-top));
  padding-top: var(--safe-top);
  background: rgba(255, 255, 255, 0);
  backdrop-filter: saturate(180%) blur(0);
  -webkit-backdrop-filter: saturate(180%) blur(0);
  border-bottom: 1px solid transparent;
  opacity: 0;
  pointer-events: none;
  transform: translateY(-4px);
  transition:
    opacity 0.28s var(--ease-spring),
    transform 0.28s var(--ease-spring),
    backdrop-filter 0.28s var(--ease-spring),
    background 0.28s var(--ease-spring),
    border-color 0.22s ease;
}

.compact-nav.shown {
  opacity: 1;
  pointer-events: auto;
  transform: none;
  background: var(--glass-nav-bg);
  backdrop-filter: saturate(180%) blur(24px);
  -webkit-backdrop-filter: saturate(180%) blur(24px);
  border-bottom-color: var(--hairline);
  box-shadow: 0 1px 0 var(--glass-specular) inset;
}

.compact-nav__inner {
  height: 44px;
  padding: 0 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
}

.compact-nav__title {
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--color-on-surface);
}

.compact-nav__action {
  position: absolute;
  right: 8px;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  min-width: 44px;
  min-height: 44px;
  padding: 0 8px;
  font-size: 17px;
  font-weight: 600;
  color: var(--color-primary);
}

.compact-nav__action:active {
  opacity: 0.55;
}

.compact-nav__icon {
  font-size: 20px;
}

@media (prefers-reduced-motion: reduce) {
  .compact-nav {
    transform: none;
    transition: opacity 0.2s ease;
  }
}

@media (prefers-reduced-transparency: reduce) {
  .compact-nav.shown {
    background: #ffffff;
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }
}
</style>
