<script setup lang="ts">
import { computed, type Component } from 'vue'
import type { TabId } from '../types'
import { getTabById } from '../config/tabs'
import HomeView from '../views/HomeView.vue'
import CrochetView from '../views/CrochetView.vue'
import WaterView from '../views/WaterView.vue'
import TodoView from '../views/TodoView.vue'
import JournalView from '../views/JournalView.vue'
import RecipeView from '../views/RecipeView.vue'

const viewMap: Record<string, Component> = {
  HomeView,
  CrochetView,
  WaterView,
  TodoView,
  JournalView,
  RecipeView,
}

const props = defineProps<{
  open: boolean
  tabId: TabId | null
  menuAnchor?: { x: number; y: number }
  /** 内容区相对视口的 top，用于把菜单锚点换算到 overlay 坐标系 */
  contentTop?: number
}>()

const emit = defineEmits<{
  (e: 'close'): void
}>()

const tab = computed(() => (props.tabId ? getTabById(props.tabId) : null))
const panelView = computed(() => (tab.value ? viewMap[tab.value.view] : null))

const originStyle = computed(() => {
  const x = props.menuAnchor?.x ?? 28
  const viewportY = props.menuAnchor?.y ?? 32
  const contentTop = props.contentTop ?? 64
  const y = viewportY - contentTop
  return {
    '--origin-x': `${x}px`,
    '--origin-y': `${y}px`,
    '--header-offset': `${contentTop}px`,
  }
})
</script>

<template>
  <Transition name="module-scrim">
    <div
      v-if="open"
      class="module-scrim absolute inset-0 z-30 bg-inverse-surface/35 backdrop-blur-md"
      @click="emit('close')"
    ></div>
  </Transition>
  <Transition name="module-panel">
    <div
      v-if="open && tab && panelView"
      class="module-shell absolute inset-0 z-40 flex flex-col overflow-hidden"
      :style="originStyle"
    >
      <div class="module-origin-capsule pointer-events-none absolute z-20" aria-hidden="true">
        <span class="capsule-dot"></span>
        <span class="capsule-bridge"></span>
      </div>

      <div
        class="module-scroll relative z-10 min-h-0 flex-1 overflow-y-auto bg-background/92 backdrop-blur-2xl"
      >
        <KeepAlive>
          <component :is="panelView" :key="`module-${tab.id}`" />
        </KeepAlive>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.module-shell {
  transform-origin: var(--origin-x) var(--origin-y);
  background: color-mix(in srgb, var(--color-background) 94%, transparent);
  backdrop-filter: blur(28px) saturate(180%);
  -webkit-backdrop-filter: blur(28px) saturate(180%);
  box-shadow:
    0 -1px 0 color-mix(in srgb, var(--color-outline-variant) 25%, transparent),
    0 18px 48px rgba(28, 38, 24, 0.12);
}

.module-origin-capsule {
  left: calc(var(--origin-x) - 20px);
  top: calc(var(--origin-y) - 20px);
  display: flex;
  align-items: center;
}

.capsule-dot {
  width: 40px;
  height: 40px;
  border-radius: 999px;
  background: var(--color-primary-container);
  box-shadow:
    0 2px 12px rgba(56, 90, 48, 0.22),
    inset 0 1px 0 rgba(255, 255, 255, 0.55);
  animation: capsule-pulse 0.48s cubic-bezier(0.32, 0.72, 0, 1);
}

.capsule-bridge {
  width: 56px;
  height: 12px;
  margin-left: -4px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--color-primary-container) 88%, transparent);
  transform-origin: left center;
  animation: bridge-stretch 0.48s cubic-bezier(0.32, 0.72, 0, 1);
}

@keyframes capsule-pulse {
  0% {
    transform: scale(0.82);
    opacity: 0.6;
  }
  100% {
    transform: scale(1);
    opacity: 1;
  }
}

@keyframes bridge-stretch {
  0% {
    transform: scaleX(0.2);
    opacity: 0;
  }
  100% {
    transform: scaleX(1);
    opacity: 1;
  }
}

.module-scrim-enter-active,
.module-scrim-leave-active {
  transition: opacity 0.32s ease;
}

.module-scrim-enter-from,
.module-scrim-leave-to {
  opacity: 0;
}

.module-panel-enter-active {
  transition:
    transform 0.48s cubic-bezier(0.32, 0.72, 0, 1),
    opacity 0.36s ease,
    clip-path 0.48s cubic-bezier(0.32, 0.72, 0, 1);
}

.module-panel-leave-active {
  transition:
    transform 0.34s cubic-bezier(0.32, 0.72, 0, 1),
    opacity 0.24s ease,
    clip-path 0.34s cubic-bezier(0.32, 0.72, 0, 1);
}

.module-panel-enter-from,
.module-panel-leave-to {
  opacity: 0.94;
  transform: scale(0.92);
  clip-path: circle(20px at var(--origin-x) var(--origin-y));
}

.module-panel-enter-to,
.module-panel-leave-from {
  opacity: 1;
  transform: scale(1);
  clip-path: circle(150vmax at var(--origin-x) var(--origin-y));
}

@media (prefers-reduced-motion: reduce) {
  .module-panel-enter-active,
  .module-panel-leave-active {
    transition: opacity 0.2s ease;
  }

  .module-panel-enter-from,
  .module-panel-leave-to {
    transform: none;
    clip-path: none;
  }

  .capsule-dot,
  .capsule-bridge {
    animation: none;
  }
}
</style>
