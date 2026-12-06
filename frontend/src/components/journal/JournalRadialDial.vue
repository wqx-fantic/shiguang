<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { haptic } from '../../utils/haptics'
import type { JournalAddCategory } from '../../types'

export interface RadialDialAction {
  id: JournalAddCategory
  title: string
  icon: string
  accent: string
}

const props = defineProps<{
  actions: RadialDialAction[]
}>()

const emit = defineEmits<{
  (e: 'select', id: JournalAddCategory): void
  /** 按压会话进行中（用于藏起原 FAB） */
  (e: 'session', active: boolean): void
}>()

/** 0→1 跟手按压展开进度 */
const progress = ref(0)
const holding = ref(false)
const committed = ref(false)
const activeId = ref<JournalAddCategory | null>(null)
const visible = computed(() => progress.value > 0.01)

const EXPAND_MS = 340
const COLLAPSE_MS = 220
const COMMIT_AT = 0.92

/** 与 Stitch 稿一致：半径 135，左上象限弧 */
const NODE_LAYOUT = [
  { dx: -135, dy: 0 },
  { dx: -126, dy: -48 },
  { dx: -100, dy: -90 },
  { dx: -61, dy: -120 },
  { dx: -14, dy: -134 },
] as const

const nodes = computed(() =>
  props.actions.slice(0, 5).map((action, index) => {
    const layout = NODE_LAYOUT[index] ?? NODE_LAYOUT[NODE_LAYOUT.length - 1]
    return {
      ...action,
      dx: layout.dx,
      dy: layout.dy,
    }
  }),
)

const activeAction = computed(() => {
  if (!activeId.value) return null
  return nodes.value.find((n) => n.id === activeId.value) ?? null
})

const toastHint = computed(() => {
  if (!committed.value) return '继续按住展开'
  if (activeAction.value) return '松手开启'
  return '滑到类型后松开'
})

let pointerId: number | null = null
let raf = 0
let animToken = 0
const nodeEls = new Map<string, HTMLElement>()

function setNodeEl(id: string, el: unknown) {
  if (el instanceof HTMLElement) nodeEls.set(id, el)
  else nodeEls.delete(id)
}

function labelSide(index: number) {
  return index >= 3 ? 'below' : 'left'
}

function nodeStyle(dx: number, dy: number) {
  const p = progress.value
  // 从中心弹出：位移与缩放跟 progress
  const ease = 1 - Math.pow(1 - p, 2.2)
  return {
    transform: `translate(${dx * ease}px, ${dy * ease}px) scale(${0.35 + 0.65 * ease})`,
    opacity: String(Math.min(1, p * 1.35)),
  }
}

function hitTest(clientX: number, clientY: number): JournalAddCategory | null {
  if (progress.value < 0.55) return null
  let best: JournalAddCategory | null = null
  let bestDist = 48
  for (const node of nodes.value) {
    const el = nodeEls.get(String(node.id))
    if (!el) continue
    const r = el.getBoundingClientRect()
    const cx = r.left + r.width / 2
    const cy = r.top + r.height / 2
    const dist = Math.hypot(clientX - cx, clientY - cy)
    if (dist < bestDist) {
      bestDist = dist
      best = node.id
    }
  }
  return best
}

function activate(id: JournalAddCategory | null) {
  if (activeId.value === id) return
  activeId.value = id
  if (id) haptic('light')
}

function cancelRaf() {
  if (raf) {
    cancelAnimationFrame(raf)
    raf = 0
  }
}

function animateProgress(to: number, duration: number, onDone?: () => void) {
  cancelRaf()
  const token = ++animToken
  const from = progress.value
  const start = performance.now()
  const tick = (now: number) => {
    if (token !== animToken) return
    const t = Math.min(1, (now - start) / Math.max(1, duration))
    const eased = 1 - Math.pow(1 - t, 3)
    progress.value = from + (to - from) * eased
    if (t < 1) {
      raf = requestAnimationFrame(tick)
      return
    }
    progress.value = to
    raf = 0
    onDone?.()
  }
  raf = requestAnimationFrame(tick)
}

function setSession(active: boolean) {
  emit('session', active)
}

function detachWindow() {
  pointerId = null
  window.removeEventListener('pointermove', onMove)
  window.removeEventListener('pointerup', onUp)
  window.removeEventListener('pointercancel', onUp)
}

function collapse() {
  holding.value = false
  committed.value = false
  activeId.value = null
  animateProgress(0, COLLAPSE_MS, () => {
    setSession(false)
  })
}

function finishSelect(id: JournalAddCategory) {
  holding.value = false
  committed.value = false
  haptic('success')
  emit('select', id)
  animateProgress(0, COLLAPSE_MS, () => {
    activeId.value = null
    setSession(false)
  })
}

function onMove(event: PointerEvent) {
  if (pointerId !== event.pointerId) return
  if (!committed.value) return
  const hit = hitTest(event.clientX, event.clientY)
  activate(hit)
}

function onUp(event: PointerEvent) {
  if (pointerId !== null && event.pointerId !== pointerId) return
  detachWindow()
  holding.value = false

  if (!committed.value || progress.value < COMMIT_AT) {
    // 展开过程中松手 → 收回
    collapse()
    return
  }

  const hit = hitTest(event.clientX, event.clientY)
  if (hit) {
    finishSelect(hit)
    return
  }
  // 已展开但未点到节点 → 收回
  collapse()
}

/** FAB pointerdown：按压即开始跟手展开 */
function beginPress(event: PointerEvent) {
  if (event.button !== undefined && event.button !== 0) return
  event.preventDefault()
  event.stopPropagation()

  detachWindow()
  cancelRaf()
  animToken += 1

  pointerId = event.pointerId
  holding.value = true
  committed.value = false
  activeId.value = null
  progress.value = Math.max(progress.value, 0.04)
  setSession(true)
  haptic('light')

  window.addEventListener('pointermove', onMove, { passive: true })
  window.addEventListener('pointerup', onUp)
  window.addEventListener('pointercancel', onUp)

  const token = ++animToken
  const start = performance.now()
  const from = progress.value

  const tick = (now: number) => {
    if (token !== animToken || !holding.value) return
    const t = Math.min(1, (now - start) / EXPAND_MS)
    // 按住期间进度只升不降
    const next = from + (1 - from) * (1 - Math.pow(1 - t, 2.4))
    progress.value = Math.max(progress.value, next)

    if (progress.value >= COMMIT_AT && !committed.value) {
      committed.value = true
      haptic('light')
    }

    if (t < 1) {
      raf = requestAnimationFrame(tick)
      return
    }
    progress.value = 1
    committed.value = true
    raf = 0
  }
  raf = requestAnimationFrame(tick)
}

defineExpose({ beginPress, collapse })

onUnmounted(() => {
  detachWindow()
  cancelRaf()
})
</script>

<template>
  <Teleport to="body">
    <div
      v-show="visible"
      class="radial-layer"
      :class="{ 'radial-layer--holding': holding }"
      :style="{ '--radial-p': String(progress) }"
      role="dialog"
      aria-modal="true"
      aria-label="按住选择记录类型"
    >
      <div
        class="radial-backdrop"
        :style="{ opacity: String(0.28 * progress) }"
        aria-hidden="true"
      />

      <div
        class="radial-toast"
        :style="{ opacity: String(Math.min(1, (progress - 0.2) / 0.5)) }"
        aria-live="polite"
      >
        <span
          class="radial-toast__dot"
          :style="{ backgroundColor: activeAction?.accent || '#46654f' }"
        />
        <span class="radial-toast__title">
          {{ activeAction?.title || (committed ? '选择类型' : '记录') }}
        </span>
        <span class="radial-toast__hint">· {{ toastHint }}</span>
      </div>

      <div class="radial-hub-wrap">
        <div
          class="radial-hub-ring"
          :style="{
            opacity: String(0.35 + 0.65 * progress),
            transform: `scale(${0.7 + 0.3 * progress})`,
          }"
          aria-hidden="true"
        />

        <div
          class="radial-hub"
          :style="{
            transform: `scale(${1 - 0.06 * progress}) rotate(${45 * progress}deg)`,
          }"
          aria-hidden="true"
        >
          <span class="material-symbols-outlined radial-hub__icon">add</span>
        </div>

        <div class="radial-arc" aria-hidden="true" :style="{ opacity: String(0.4 * progress) }">
          <svg class="radial-arc__svg" viewBox="0 0 1 1">
            <path
              d="M -14 -134.27 A 135 135 0 0 0 -135 0"
              fill="none"
              stroke="#46654f"
              stroke-dasharray="4 4"
              stroke-width="1.5"
            />
          </svg>
        </div>

        <div
          v-for="(node, index) in nodes"
          :key="String(node.id)"
          :ref="(el) => setNodeEl(String(node.id), el)"
          class="radial-node"
          :class="{ 'radial-node--on': activeId === node.id && committed }"
          :style="nodeStyle(node.dx, node.dy)"
        >
          <span
            class="radial-node__label"
            :class="[
              `radial-node__label--${labelSide(index)}`,
              { 'radial-node__label--show': activeId === node.id && committed },
            ]"
          >
            <span
              class="radial-node__label-dot"
              :style="{ backgroundColor: node.accent }"
            />
            {{ node.title }}
          </span>
          <span
            class="radial-node__disc"
            :style="activeId === node.id && committed ? { color: node.accent } : undefined"
          >
            <span class="material-symbols-outlined">{{ node.icon }}</span>
          </span>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.radial-layer {
  position: fixed;
  inset: 0;
  z-index: 90;
  pointer-events: none;
  touch-action: none;
}

.radial-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(27, 28, 26, 0.55);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  transition: none;
}

.radial-toast {
  position: absolute;
  top: calc(16px + var(--safe-top, 0px));
  left: 50%;
  transform: translateX(-50%);
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 8px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 16px 36px rgba(44, 70, 53, 0.14);
  padding: 8px 14px;
  white-space: nowrap;
}

.radial-toast__dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
}

.radial-toast__title {
  font-size: 13px;
  font-weight: 700;
  color: var(--color-primary);
}

.radial-toast__hint {
  font-size: 11px;
  font-weight: 500;
  color: var(--text-muted, #6e716e);
}

/* 与 JournalView FAB 同位：bottom-24(96px) + 略上移对齐胶囊中心 */
.radial-hub-wrap {
  position: absolute;
  right: 16px;
  bottom: calc(96px + var(--safe-bottom, 0px));
  width: 56px;
  height: 56px;
  z-index: 2;
}

.radial-hub-ring {
  position: absolute;
  inset: -12px;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--color-primary) 20%, transparent);
}

.radial-hub {
  position: relative;
  z-index: 3;
  display: flex;
  width: 56px;
  height: 56px;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: var(--color-primary);
  color: var(--color-on-primary, #fff);
  box-shadow: 0 12px 28px rgba(44, 70, 53, 0.3);
  transform-origin: center;
  will-change: transform;
}

.radial-hub__icon {
  font-size: 26px;
}

.radial-arc {
  position: absolute;
  left: 28px;
  top: 28px;
  width: 1px;
  height: 1px;
  pointer-events: none;
}

.radial-arc__svg {
  overflow: visible;
  width: 1px;
  height: 1px;
}

.radial-node {
  position: absolute;
  left: 6px;
  top: 6px;
  z-index: 4;
  display: flex;
  width: 44px;
  height: 44px;
  align-items: center;
  justify-content: center;
  transform-origin: center center;
  will-change: transform, opacity;
  pointer-events: none;
}

.radial-node--on {
  /* scale 已在 inline transform 里，这里加一层视觉强调用 filter */
  filter: drop-shadow(0 4px 10px rgba(44, 70, 53, 0.2));
}

.radial-node__disc {
  display: flex;
  width: 44px;
  height: 44px;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 4px 14px rgba(28, 29, 27, 0.1);
  color: var(--color-secondary, #46654f);
}

.radial-node--on .radial-node__disc {
  border: 2px solid var(--color-primary);
  box-shadow:
    0 6px 18px rgba(44, 70, 53, 0.16),
    0 0 0 3px color-mix(in srgb, var(--color-primary) 22%, transparent);
  transform: scale(1.08);
}

.radial-node__disc .material-symbols-outlined {
  font-size: 20px;
}

.radial-node__label {
  position: absolute;
  z-index: 1;
  display: none;
  align-items: center;
  gap: 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 4px 12px rgba(28, 29, 27, 0.1);
  padding: 4px 10px;
  font-size: 11px;
  font-weight: 700;
  color: var(--color-primary);
  white-space: nowrap;
}

.radial-node__label--show {
  display: inline-flex;
}

.radial-node__label--left {
  right: 54px;
}

.radial-node__label--below {
  top: -36px;
  left: 50%;
  transform: translateX(-50%);
}

.radial-node__label-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
}

@media (prefers-reduced-transparency: reduce) {
  .radial-backdrop {
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }

  .radial-toast,
  .radial-node__disc,
  .radial-node__label {
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
    background: #fff;
  }
}

@media (prefers-reduced-motion: reduce) {
  .radial-hub,
  .radial-node {
    transition: none;
  }
}
</style>
