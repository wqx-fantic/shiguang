<script setup lang="ts">
import { usePageChrome } from '../composables/usePageChrome'

defineProps<{
  title: string
  subtitle?: string
  /** 大标题上方眉题，如 Life Chronicle */
  eyebrow?: string
}>()

const { action } = usePageChrome()
</script>

<template>
  <header class="page-title">
    <div class="page-title__row">
      <div class="page-title__text">
        <span v-if="eyebrow" class="stitch-eyebrow page-title__eyebrow">{{ eyebrow }}</span>
        <h1 class="page-title__h">{{ title }}</h1>
      </div>
      <div v-if="$slots.default || action" class="page-title__actions">
        <slot>
          <button
            v-if="action"
            type="button"
            class="page-title__action press-spring"
            :aria-label="action.ariaLabel ?? action.label"
            @click="action.onClick"
          >
            <span
              v-if="action.icon"
              class="material-symbols-outlined page-title__action-icon"
            >{{ action.icon }}</span>
            {{ action.label }}
          </button>
        </slot>
      </div>
    </div>
    <p v-if="subtitle" class="page-title__sub">{{ subtitle }}</p>
  </header>
</template>

<style scoped>
.page-title {
  padding: calc(var(--safe-top) + 10px) 4px 12px;
}

.page-title__row {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
}

.page-title__text {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.page-title__eyebrow {
  display: block;
  margin-bottom: 2px;
}

.page-title__h {
  margin: 0;
  font-family: var(--font-display);
  font-size: 30px;
  font-weight: 600;
  letter-spacing: -0.3px;
  line-height: 38px;
  color: var(--color-on-surface);
}

.page-title__actions {
  display: flex;
  align-items: center;
  gap: 4px;
  padding-bottom: 2px;
}

.page-title__action {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 40px;
  padding: 0 14px;
  border-radius: 999px;
  background: var(--color-primary);
  font-family: var(--font-label);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.1px;
  color: var(--color-on-primary);
  box-shadow: 0 1px 2px rgba(44, 70, 53, 0.12);
}

.page-title__action:active {
  opacity: 0.92;
}

.page-title__action-icon {
  font-size: 18px;
}

.page-title__sub {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 16px;
  letter-spacing: 0.2px;
  color: var(--text-muted, #6e716e);
}
</style>
