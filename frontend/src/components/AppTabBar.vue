<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { AI_TAB, MORE_TAB, buildTabBarItems, getTabByPath } from '../config/tabs'
import { useTabConfig } from '../composables/useTabConfig'
import { haptic } from '../utils/haptics'

const route = useRoute()
const { bottomTabs, overflowTabs } = useTabConfig()

const items = computed(() => buildTabBarItems(bottomTabs.value))
const count = computed(() => Math.max(1, items.value.length))

const activeIndex = computed(() => {
  const idx = items.value.findIndex((tab) => isActive(tabTo(tab)))
  return idx >= 0 ? idx : 0
})

const aiIndex = computed(() => items.value.findIndex((tab) => tab.id === AI_TAB.id))
const aiActive = computed(() => activeIndex.value === aiIndex.value && aiIndex.value >= 0)

const pillCore = ref<HTMLElement | null>(null)
const bouncing = ref(false)
const squishing = ref(false)
const inFlight = ref(false)
const causticBloom = ref(false)
const iconKick = ref(-1)
let bounceTimer: ReturnType<typeof setTimeout> | null = null
let flightTimer: ReturnType<typeof setTimeout> | null = null
let causticTimer: ReturnType<typeof setTimeout> | null = null

function tabTo(tab: (typeof items.value)[number]) {
  return 'to' in tab ? tab.to : MORE_TAB.to
}

function isActive(path: string) {
  if (path === MORE_TAB.to) {
    if (route.path === MORE_TAB.to) return true
    return overflowTabs.value.some((tab) => route.path === tab.to || route.path.startsWith(`${tab.to}/`))
  }
  if (path === AI_TAB.to) return route.path === AI_TAB.to
  const tab = getTabByPath(path)
  const current = getTabByPath(route.path)
  return Boolean(tab && current && tab.id === current.id)
}

function iconVariation(filled: boolean) {
  return filled
    ? "'FILL' 1, 'wght' 500, 'GRAD' 0, 'opsz' 24"
    : "'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24"
}

function prefersReducedMotion() {
  return (
    typeof window !== 'undefined' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

function playPillBounce() {
  if (prefersReducedMotion()) return
  const el = pillCore.value
  if (!el) return
  bouncing.value = false
  void el.offsetWidth
  bouncing.value = true
  if (bounceTimer) clearTimeout(bounceTimer)
  bounceTimer = setTimeout(() => {
    bouncing.value = false
  }, 280)
}

function kickIcon(index: number) {
  if (prefersReducedMotion()) return
  iconKick.value = index
  window.setTimeout(() => {
    if (iconKick.value === index) iconKick.value = -1
  }, 180)
}

function pulseCaustic(on: boolean) {
  if (causticTimer) clearTimeout(causticTimer)
  if (!on || prefersReducedMotion()) {
    causticBloom.value = false
    return
  }
  causticBloom.value = true
  causticTimer = setTimeout(() => {
    causticBloom.value = false
  }, 260)
}

watch(activeIndex, async (next, prev) => {
  await nextTick()
  if (next === prev) return
  pulseCaustic(next === aiIndex.value)
  if (prefersReducedMotion()) return

  // 滑行途中微压 0.94，落点再单次回弹 0.92→1.15→1.00
  inFlight.value = true
  if (flightTimer) clearTimeout(flightTimer)
  flightTimer = setTimeout(() => {
    inFlight.value = false
    playPillBounce()
    kickIcon(next)
  }, 80)
})

function onTabClick(index: number) {
  haptic('light')
  if (index === activeIndex.value) {
    playPillBounce()
    kickIcon(index)
  }
}

function onPointerDown(index: number) {
  if (index !== activeIndex.value || prefersReducedMotion()) return
  squishing.value = true
}

function onPointerUp() {
  squishing.value = false
}
</script>

<template>
  <div v-if="items.length" class="tabbar-shell">
    <nav
      class="tabbar-glass"
      aria-label="主导航"
      :style="{ '--tab-count': String(count) }"
    >
      <!-- 顶缘高光 -->
      <div class="tabbar-specular" aria-hidden="true"></div>

      <!-- 助手焦散光晕：仅激活时挂载，避免 filter+backdrop 在 WebKit 留下方形叠层 -->
      <div
        v-if="aiActive"
        class="tabbar-caustic"
        aria-hidden="true"
        :class="{ 'tabbar-caustic--bloom': causticBloom }"
        :style="
          aiIndex >= 0
            ? { left: `calc(${(aiIndex + 0.5) * (100 / count)}%)` }
            : undefined
        "
      />

      <!-- 液态选中滑块：助手位用绿徽章表达选中，不再叠白色滑块避免出现方块感 -->
      <div
        v-if="!aiActive"
        class="liquid-pill-track"
        aria-hidden="true"
        :style="{
          width: `calc((100% - 12px) / ${count})`,
          transform: `translateX(${activeIndex * 100}%)`,
        }"
      >
        <div
          ref="pillCore"
          class="pill-core-body"
          :class="{
            'animate-pill-bounce': bouncing,
            'pill-core-body--squish': squishing && !bouncing && !inFlight,
            'pill-core-body--flight': inFlight && !bouncing,
          }"
        />
      </div>

      <div class="tabbar-grid">
        <RouterLink
          v-for="(tab, index) in items"
          :key="tab.id"
          replace
          :to="tabTo(tab)"
          class="tab"
          :class="{
            on: isActive(tabTo(tab)),
            'tab--ai': tab.id === AI_TAB.id,
          }"
          @click="onTabClick(index)"
          @pointerdown="onPointerDown(index)"
          @pointerup="onPointerUp"
          @pointerleave="onPointerUp"
          @pointercancel="onPointerUp"
        >
          <span
            class="icon-wrap"
            :class="{ 'icon-wrap--kick': iconKick === index }"
          >
            <!-- 助手：始终实心绿晶徽章（对照 Liquid Spec） -->
            <span
              v-if="tab.id === AI_TAB.id"
              class="ai-badge"
              :class="{ 'ai-badge--on': isActive(tabTo(tab)) }"
            >
              <span
                class="material-symbols-outlined tab-icon tab-icon--ai"
                :style="{ fontVariationSettings: iconVariation(true) }"
              >{{ tab.icon }}</span>
            </span>
            <span
              v-else
              class="material-symbols-outlined tab-icon"
              :style="{
                fontVariationSettings: iconVariation(isActive(tabTo(tab))),
              }"
            >{{ tab.icon }}</span>
          </span>
          <span class="tab-label">{{ tab.label }}</span>
        </RouterLink>
      </div>
    </nav>
  </div>
</template>

<style scoped>
.tabbar-shell {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 50;
  display: flex;
  justify-content: center;
  padding: var(--tabbar-gutter) max(12px, var(--safe-left)) max(8px, var(--safe-bottom))
    max(12px, var(--safe-right));
  pointer-events: none;
}

.tabbar-glass {
  position: relative;
  pointer-events: auto;
  isolation: isolate;
  width: 100%;
  max-width: 420px;
  height: 62px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(28px) saturate(190%);
  -webkit-backdrop-filter: blur(28px) saturate(190%);
  border: 1px solid rgba(255, 255, 255, 0.7);
  box-shadow:
    0 16px 36px -6px rgba(0, 0, 0, 0.08),
    0 2px 8px rgba(0, 0, 0, 0.03),
    inset 0 1px 1px rgba(255, 255, 255, 0.95),
    inset 0 -1px 1px rgba(0, 0, 0, 0.03);
  overflow: hidden;
  user-select: none;
}

.tabbar-specular {
  position: absolute;
  inset-inline: 16px;
  top: 0;
  z-index: 20;
  height: 1px;
  pointer-events: none;
  background: linear-gradient(to right, transparent, rgba(255, 255, 255, 0.95), transparent);
}

.tabbar-caustic {
  position: absolute;
  top: 50%;
  z-index: 0;
  width: 64px;
  height: 64px;
  margin-top: -32px;
  margin-left: -32px;
  border-radius: 50%;
  background: color-mix(in srgb, var(--color-primary) 25%, transparent);
  filter: blur(18px);
  pointer-events: none;
  opacity: 1;
  transform: scale(1);
  transition:
    opacity 0.45s cubic-bezier(0.25, 1, 0.35, 1),
    transform 0.45s cubic-bezier(0.25, 1, 0.35, 1);
}

.tabbar-caustic--bloom {
  transform: scale(1.08);
}

.liquid-pill-track {
  position: absolute;
  top: 5px;
  bottom: 5px;
  left: 6px;
  z-index: 10;
  border-radius: 999px;
  pointer-events: none;
  transform-origin: center center;
  transition: transform 0.3s cubic-bezier(0.25, 1, 0.35, 1);
  will-change: transform;
}

.pill-core-body {
  width: 100%;
  height: 100%;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow:
    0 4px 18px -2px rgba(44, 70, 53, 0.16),
    0 1px 3px rgba(0, 0, 0, 0.06),
    inset 0 1px 1.5px rgba(255, 255, 255, 1),
    inset 0 -1px 2px rgba(0, 0, 0, 0.04);
  transform-origin: center center;
  transition: transform 0.18s cubic-bezier(0.2, 0.8, 0.3, 1);
  will-change: transform;
}

.pill-core-body--squish {
  transform: scale(0.92);
}

.pill-core-body--flight {
  transform: scale(0.94);
}

@keyframes pillSingleCrispBounce {
  0% {
    transform: scale(0.92, 0.92);
  }
  42% {
    transform: scale(1.15, 1.15);
  }
  100% {
    transform: scale(1, 1);
  }
}

.animate-pill-bounce {
  animation: pillSingleCrispBounce 0.26s cubic-bezier(0.18, 1.25, 0.4, 1) forwards;
}

.tabbar-grid {
  position: relative;
  z-index: 20;
  display: grid;
  grid-template-columns: repeat(var(--tab-count, 5), minmax(0, 1fr));
  width: 100%;
  height: 100%;
  align-items: center;
}

.tab {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  width: 100%;
  text-decoration: none;
  color: var(--text-muted, #6e716e);
  outline: none;
  background: transparent;
  -webkit-tap-highlight-color: transparent;
  border-radius: 0;
  box-shadow: none;
}

.tab.on {
  color: var(--color-primary);
}

.tab:not(.on) .tab-label {
  color: var(--text-muted, #6e716e);
  opacity: 0.85;
  font-weight: 500;
}

.tab.on .tab-label {
  color: var(--color-primary);
  opacity: 1;
  font-weight: 600;
}

.tab:not(.on):not(.tab--ai) .tab-icon {
  color: var(--text-muted, #6e716e);
  opacity: 0.72;
}

.tab.on:not(.tab--ai) .tab-icon {
  color: var(--color-primary);
  opacity: 1;
}

.icon-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  background: transparent;
  border-radius: 50%;
  transition: transform 0.18s cubic-bezier(0.2, 0.8, 0.3, 1);
}

.icon-wrap--kick {
  transform: scale(1.12);
}

/* 助手徽章：始终实心 primary，激活时加环 */
.ai-badge {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  overflow: hidden;
  background: var(--color-primary);
  box-shadow: 0 2px 8px rgba(44, 70, 53, 0.22);
  transition:
    box-shadow 0.28s ease,
    transform 0.28s ease;
}

.ai-badge--on {
  box-shadow:
    0 2px 8px rgba(44, 70, 53, 0.28),
    0 0 0 2px color-mix(in srgb, var(--color-primary) 40%, transparent),
    0 0 16px color-mix(in srgb, var(--color-primary) 35%, transparent);
}

.tab-icon {
  font-size: 22px;
  line-height: 1;
  display: block;
  transition:
    color 0.2s ease,
    opacity 0.2s ease;
}

.tab-icon--ai {
  font-size: 17px;
  color: var(--color-on-primary, #ffffff);
  opacity: 1;
}

.tab-label {
  margin-top: 2px;
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.02em;
  line-height: 1;
  transition:
    color 0.2s ease,
    opacity 0.2s ease,
    font-weight 0.2s ease;
}

@media (prefers-reduced-transparency: reduce) {
  .tabbar-glass {
    background: #ffffff;
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }

  .tabbar-caustic {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .liquid-pill-track {
    transition: none;
  }

  .animate-pill-bounce,
  .pill-core-body--squish,
  .pill-core-body--flight,
  .icon-wrap--kick {
    animation: none;
    transform: none;
  }
}
</style>
