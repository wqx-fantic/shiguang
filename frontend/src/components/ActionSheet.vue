<script setup lang="ts">
import { computed, provide, ref, watch } from 'vue'
import {
  pickSheetTarget,
  rubberband,
  setSheetProgress,
  velocityFromSamples,
} from '../utils/sheetPhysics'

const open = defineModel<boolean>('open', { default: false })

const props = defineProps<{
  title?: string
  ariaLabel?: string
  /** 半高固定框；开启后默认可上拉全屏 */
  fixedHeight?: boolean
  /** 显式控制上拉全屏；半高时默认 true */
  expandable?: boolean
  confirmLabel?: string
  confirmDisabled?: boolean
}>()

const emit = defineEmits<{
  (e: 'confirm'): void
}>()

const expanded = ref(false)
const dragging = ref(false)
/** >0 下拉关闭/收起；<0 上拉展开（跟手长高） */
const offsetY = ref(0)

provide('actionSheetExpanded', expanded)

/** 半高 Sheet 默认支持上拉全屏；非半高也可显式打开 */
const canExpand = computed(() =>
  props.expandable !== undefined ? Boolean(props.expandable) : Boolean(props.fixedHeight),
)

const samples: Array<{ t: number; y: number }> = []
let pointerId: number | null = null
let startY = 0
let startOffset = 0
/** body 内滚动链：尚未判定 / 交给内容滚 / 由 Sheet 接管 */
let chainMode: 'pending' | 'scroll' | 'sheet' = 'pending'
let scrollEl: HTMLElement | null = null

watch(open, (isOpen) => {
  if (!isOpen) {
    expanded.value = false
    offsetY.value = 0
    dragging.value = false
    chainMode = 'pending'
    pointerId = null
    scrollEl = null
    detachWindowListeners()
    setSheetProgress(0)
    return
  }
  offsetY.value = 0
  setSheetProgress(1)
})

function viewportH() {
  return typeof window === 'undefined' ? 800 : window.innerHeight
}

function collapsedH() {
  return Math.min(580, viewportH() * 0.86)
}

const sheetStyle = computed(() => {
  const y = Math.max(0, offsetY.value)
  const style: Record<string, string> = {
    transform: `translateX(-50%) translateY(${y}px)`,
    transition: dragging.value
      ? 'none'
      : 'transform 0.42s var(--ease-spring), height 0.42s var(--ease-spring), border-radius 0.42s var(--ease-spring), padding-top 0.42s var(--ease-spring)',
  }

  if (!props.fixedHeight || !canExpand.value) return style

  const full = viewportH()
  const base = collapsedH()
  const range = Math.max(1, full - base)

  if (expanded.value) {
    style.height = `${full}px`
    style.maxHeight = `${full}px`
    style.borderRadius = y > 12 ? '28px 28px 0 0' : '0px'
    style.paddingTop = y > 12 ? '0px' : `max(8px, env(safe-area-inset-top))`
  } else if (offsetY.value < 0) {
    const pulled = Math.min(range, -offsetY.value)
    const h = base + pulled
    const t = pulled / range
    style.height = `${h}px`
    style.maxHeight = `${full}px`
    style.borderRadius = `${28 * (1 - t)}px ${28 * (1 - t)}px 0 0`
    if (t > 0.85) {
      style.paddingTop = `max(8px, env(safe-area-inset-top))`
    }
  } else {
    style.height = `${base}px`
    style.maxHeight = `${base}px`
  }

  return style
})

const scrimStyle = computed(() => {
  const height = viewportH()
  const p = open.value ? Math.min(1, Math.max(0, 1 - Math.max(0, offsetY.value) / height)) : 0
  return { opacity: p }
})

function close() {
  open.value = false
}

function applyProgress() {
  const height = viewportH()
  setSheetProgress(Math.min(1, Math.max(0, 1 - Math.max(0, offsetY.value) / height)))
}

function findScrollParent(start: EventTarget | null, root: HTMLElement | null): HTMLElement | null {
  let node = start instanceof HTMLElement ? start : null
  while (node && node !== root) {
    const style = window.getComputedStyle(node)
    const oy = style.overflowY
    if (
      (oy === 'auto' || oy === 'scroll' || oy === 'overlay') &&
      node.scrollHeight > node.clientHeight + 1
    ) {
      return node
    }
    node = node.parentElement
  }
  if (
    root &&
    root.scrollHeight > root.clientHeight + 1 &&
    (window.getComputedStyle(root).overflowY === 'auto' ||
      window.getComputedStyle(root).overflowY === 'scroll')
  ) {
    return root
  }
  return null
}

function detachWindowListeners() {
  window.removeEventListener('pointermove', onWindowPointerMove)
  window.removeEventListener('pointerup', onWindowPointerUp)
  window.removeEventListener('pointercancel', onWindowPointerUp)
}

function attachWindowListeners() {
  detachWindowListeners()
  window.addEventListener('pointermove', onWindowPointerMove, { passive: false })
  window.addEventListener('pointerup', onWindowPointerUp)
  window.addEventListener('pointercancel', onWindowPointerUp)
}

function beginDrag(event: PointerEvent, fromContent: boolean) {
  pointerId = event.pointerId
  startY = event.clientY
  startOffset = offsetY.value
  samples.length = 0
  samples.push({ t: performance.now(), y: event.clientY })
  chainMode = fromContent ? 'pending' : 'sheet'
  scrollEl = fromContent
    ? findScrollParent(event.target, event.currentTarget as HTMLElement)
    : null
  if (chainMode === 'sheet') {
    dragging.value = true
    ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
  } else {
    attachWindowListeners()
  }
}

function claimSheet(event: PointerEvent) {
  chainMode = 'sheet'
  dragging.value = true
  startY = event.clientY
  startOffset = offsetY.value
}

function applyDragY(clientY: number) {
  const raw = startOffset + (clientY - startY)
  const dim = viewportH()
  if (raw < 0) {
    if (!canExpand.value || expanded.value) {
      offsetY.value = 0
    } else {
      const range = Math.max(1, dim - collapsedH())
      if (-raw <= range) offsetY.value = raw
      else offsetY.value = -range + rubberband(raw + range, dim)
    }
  } else {
    offsetY.value = raw
  }
  applyProgress()
}

function onGrabPointerDown(event: PointerEvent) {
  if (event.button !== undefined && event.button !== 0) return
  beginDrag(event, false)
}

function onBodyPointerDown(event: PointerEvent) {
  if (!props.fixedHeight || !canExpand.value) return
  if (event.button !== undefined && event.button !== 0) return
  const t = event.target as HTMLElement | null
  if (t?.closest('input, textarea, select, [contenteditable="true"], button, a')) return
  beginDrag(event, true)
}

function onWindowPointerMove(event: PointerEvent) {
  onPointerMove(event)
}

function onWindowPointerUp(event: PointerEvent) {
  finishDrag(event)
}

function onPointerMove(event: PointerEvent) {
  if (pointerId !== event.pointerId) return

  samples.push({ t: performance.now(), y: event.clientY })
  if (samples.length > 6) samples.shift()

  if (chainMode === 'pending') {
    const dy = event.clientY - startY
    if (Math.abs(dy) < 8) return

    const atTop = !scrollEl || scrollEl.scrollTop <= 0
    const pullingUp = dy < 0
    const pullingDown = dy > 0

    if (!expanded.value && pullingUp) {
      claimSheet(event)
    } else if (atTop && pullingDown) {
      claimSheet(event)
    } else {
      chainMode = 'scroll'
      pointerId = null
      detachWindowListeners()
      return
    }
  }

  if (chainMode !== 'sheet') return

  event.preventDefault()
  applyDragY(event.clientY)
}

function finishDrag(event: PointerEvent) {
  if (pointerId !== null && event.pointerId !== pointerId) return
  const mode = chainMode
  const velocityY = velocityFromSamples(samples)
  const id = pointerId
  pointerId = null
  dragging.value = false
  chainMode = 'pending'
  scrollEl = null
  detachWindowListeners()
  if (id !== null) {
    try {
      ;(event.currentTarget as HTMLElement | null)?.releasePointerCapture?.(id)
    } catch {
      /* ignore */
    }
  }

  if (mode !== 'sheet') {
    offsetY.value = 0
    return
  }

  const target = pickSheetTarget({
    offsetY: offsetY.value,
    velocityY,
    expanded: expanded.value,
    expandable: canExpand.value,
  })

  if (target === 'close') {
    offsetY.value = viewportH()
    window.setTimeout(() => {
      close()
    }, 280)
    return
  }
  if (target === 'expand') expanded.value = true
  if (target === 'collapse') expanded.value = false
  offsetY.value = 0
  setSheetProgress(1)
}

function onPointerCancel(event: PointerEvent) {
  if (pointerId !== null && event.pointerId !== pointerId) return
  pointerId = null
  dragging.value = false
  chainMode = 'pending'
  scrollEl = null
  detachWindowListeners()
  offsetY.value = 0
  setSheetProgress(open.value ? 1 : 0)
}

function onConfirm() {
  if (props.confirmDisabled) return
  emit('confirm')
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="open"
        class="scrim"
        :style="scrimStyle"
        aria-hidden="true"
        @click="close"
      ></div>
    </Transition>
    <Transition name="rise">
      <section
        v-if="open"
        class="sheet"
        :class="{
          'sheet--fixed': fixedHeight,
          'sheet--expanded': canExpand && expanded,
          'sheet--dragging': dragging,
        }"
        :style="sheetStyle"
        role="dialog"
        aria-modal="true"
        :aria-label="ariaLabel || title || '操作面板'"
      >
        <div
          class="grab-area"
          aria-hidden="true"
          @pointerdown="onGrabPointerDown"
          @pointermove="onPointerMove"
          @pointerup="finishDrag"
          @pointercancel="onPointerCancel"
        >
          <span class="grab"></span>
        </div>

        <header
          v-if="title || confirmLabel"
          class="head"
          @pointerdown="onGrabPointerDown"
          @pointermove="onPointerMove"
          @pointerup="finishDrag"
          @pointercancel="onPointerCancel"
        >
          <button type="button" class="nav-text" @click.stop="close">取消</button>
          <h2>{{ title }}</h2>
          <button
            v-if="confirmLabel"
            type="button"
            class="nav-text nav-text--confirm"
            :disabled="confirmDisabled"
            @click.stop="onConfirm"
          >
            {{ confirmLabel }}
          </button>
          <span v-else class="nav-text nav-text--spacer" aria-hidden="true"></span>
        </header>
        <div
          class="body"
          :class="{ 'body--chain': fixedHeight && canExpand }"
          @pointerdown="onBodyPointerDown"
          @pointermove="onPointerMove"
          @pointerup="finishDrag"
          @pointercancel="onPointerCancel"
        >
          <slot />
        </div>
        <footer v-if="$slots.footer" class="foot">
          <slot name="footer" />
        </footer>
      </section>
    </Transition>
  </Teleport>
</template>

<style scoped>
.scrim {
  position: fixed;
  inset: 0;
  z-index: 100;
  background: var(--scrim);
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.25s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.sheet {
  position: fixed;
  left: 50%;
  bottom: 0;
  width: 100%;
  max-width: 640px;
  z-index: 101;
  border-radius: 28px 28px 0 0;
  background: var(--glass-sheet-bg);
  backdrop-filter: saturate(180%) blur(40px);
  -webkit-backdrop-filter: saturate(180%) blur(40px);
  border: 1px solid var(--glass-edge);
  border-bottom: none;
  box-shadow:
    0 1px 0 var(--glass-specular) inset,
    0 -8px 40px rgba(0, 0, 0, 0.16);
  padding: 0 20px max(24px, env(safe-area-inset-bottom));
}

.sheet--fixed {
  /* height 由 inline style 跟手；这里给非 expandable 兜底 */
  height: min(580px, 86dvh);
  display: flex;
  flex-direction: column;
  padding-bottom: max(12px, env(safe-area-inset-bottom));
}

.sheet--fixed.sheet--expanded {
  max-height: 100dvh;
}

.rise-enter-active,
.rise-leave-active {
  transition: transform 0.4s var(--ease-spring);
}

.rise-enter-from,
.rise-leave-to {
  transform: translateX(-50%) translateY(100%) !important;
}

.grab-area {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
  margin: 0;
  padding: 10px 0 8px;
  touch-action: none;
  flex-shrink: 0;
  -webkit-tap-highlight-color: transparent;
}

.grab {
  width: 36px;
  height: 5px;
  border-radius: 999px;
  background: var(--color-outline-variant);
}

.head {
  display: grid;
  grid-template-columns: 64px 1fr 64px;
  align-items: center;
  gap: 8px;
  padding-bottom: 6px;
  flex-shrink: 0;
  touch-action: none;
  -webkit-tap-highlight-color: transparent;
}

.head h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.01em;
  text-align: center;
  pointer-events: none;
}

.nav-text {
  min-height: 44px;
  padding: 0;
  font-size: 17px;
  color: var(--color-primary);
  text-align: left;
  touch-action: manipulation;
}

.nav-text--confirm {
  text-align: right;
  font-weight: 600;
}

.nav-text--confirm:disabled {
  opacity: 0.35;
}

.nav-text--spacer {
  visibility: hidden;
}

.body {
  padding-top: 10px;
}

.body--chain {
  touch-action: pan-y;
}

.sheet--fixed .body {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  padding-top: 4px;
}

.foot {
  flex-shrink: 0;
  padding-top: 12px;
  border-top: 1px solid var(--hairline);
}

@media (prefers-reduced-transparency: reduce) {
  .sheet {
    background: #ffffff;
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .rise-enter-active,
  .rise-leave-active {
    transition: opacity 0.2s ease;
    transform: translateX(-50%);
  }

  .rise-enter-from,
  .rise-leave-to {
    opacity: 0;
    transform: translateX(-50%);
  }

  .sheet {
    transition: none;
  }
}
</style>
