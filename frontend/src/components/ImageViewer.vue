<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'

/**
 * 全屏图片查看器（仿微信朋友圈）：
 * - 单击关闭（缩放状态下先双击还原）
 * - 左右滑动切换上一张/下一张（未缩放时）
 * - 双指捏合缩放 / 双击放大还原 / 缩放后可拖拽平移
 * - 长按保存图片（下载到本地，跨域失败时改为新标签页打开原图）
 */

const props = defineProps<{
  open: boolean
  images: string[]
  startIndex?: number
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
}>()

const current = ref(0)
const scale = ref(1)
const panX = ref(0)
const panY = ref(0)

const viewport = ref<HTMLElement | null>(null)

// ---- 滑动切换 ----
const dragging = ref(false)
const dragX = ref(0)
let dragStartX = 0
let dragStartY = 0
let dragPointerId: number | null = null

// ---- 长按保存 ----
let longPressTimer: ReturnType<typeof setTimeout> | null = null
let longPressFired = false

// ---- 捏合缩放 ----
let pinchDist = 0
let pinchScale = 1
let pinchStartPanX = 0
let pinchStartPanY = 0

const total = computed(() => props.images.length)
const imageUrl = computed(() => props.images[current.value] ?? '')

const toast = ref('')
let toastTimer: ReturnType<typeof setTimeout> | null = null

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      current.value = Math.min(
        Math.max(props.startIndex ?? 0, 0),
        Math.max(props.images.length - 1, 0),
      )
      resetTransform()
      document.body.style.overflow = 'hidden'
    } else {
      document.body.style.overflow = ''
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  document.body.style.overflow = ''
  clearLongPress()
})

function resetTransform() {
  scale.value = 1
  panX.value = 0
  panY.value = 0
  dragX.value = 0
}

function showToast(message: string) {
  toast.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => (toast.value = ''), 1800)
}

function close() {
  emit('update:open', false)
}

// ---------- 滑动 / 点击 / 长按（pointer events） ----------

let pendingTapTimer: ReturnType<typeof setTimeout> | null = null
let lastTapTime = 0
let lastTapX = 0
let lastTapY = 0

/** 当前触点数量（touch 事件维护），≥2 时暂停 pointer 手势避免与捏合冲突 */
let activeTouches = 0

function onPointerDown(e: PointerEvent) {
  if (e.pointerType === 'touch' && activeTouches >= 2) return
  dragPointerId = e.pointerId
  dragStartX = e.clientX
  dragStartY = e.clientY
  dragging.value = true
  dragX.value = 0
  longPressFired = false
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  if (longPressTimer) clearTimeout(longPressTimer)
  longPressTimer = setTimeout(() => {
    longPressFired = true
    saveImage()
  }, 500)
}

function onPointerMove(e: PointerEvent) {
  if (dragPointerId !== e.pointerId) return
  if (e.pointerType === 'touch' && activeTouches >= 2) return
  const dx = e.clientX - dragStartX
  const dy = e.clientY - dragStartY
  if (Math.abs(dx) > 8 || Math.abs(dy) > 8) clearLongPress()
  if (scale.value > 1) {
    // 缩放态：平移图片
    panX.value = pinchStartPanX + dx
    panY.value = pinchStartPanY + dy
    return
  }
  dragX.value = dx
}

function onPointerUp(e: PointerEvent) {
  if (dragPointerId !== e.pointerId) return
  dragPointerId = null
  dragging.value = false
  clearLongPress()
  ;(e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId)

  if (longPressFired) {
    longPressFired = false
    return
  }

  const dx = e.clientX - dragStartX
  const dy = e.clientY - dragStartY
  if (scale.value > 1) {
    const vw = viewport.value?.clientWidth ?? window.innerWidth
    const vh = viewport.value?.clientHeight ?? window.innerHeight
    panX.value = clamp(panX.value, -(vw / 2) * (scale.value - 1), (vw / 2) * (scale.value - 1))
    panY.value = clamp(panY.value, -(vh / 2) * (scale.value - 1), (vh / 2) * (scale.value - 1))
    return
  }

  if (Math.abs(dx) > 56 && Math.abs(dx) > Math.abs(dy) * 1.2) {
    if (dx < 0 && current.value < total.value - 1) {
      current.value += 1
      dragX.value = 0
    } else if (dx > 0 && current.value > 0) {
      current.value -= 1
      dragX.value = 0
    } else {
      dragX.value = 0
    }
    return
  }

  // 单击/双击：先等待 260ms 区分双击（缩放）
  if (Math.abs(dx) < 8 && Math.abs(dy) < 8) {
    onTap(e.clientX, e.clientY)
  }
  dragX.value = 0
}

function onTap(clientX: number, clientY: number) {
  const now = Date.now()
  const isDouble =
    now - lastTapTime < 300 &&
    Math.abs(clientX - lastTapX) < 44 &&
    Math.abs(clientY - lastTapY) < 44
  if (isDouble) {
    if (pendingTapTimer) {
      clearTimeout(pendingTapTimer)
      pendingTapTimer = null
    }
    lastTapTime = 0
    toggleZoom()
    return
  }
  lastTapTime = now
  lastTapX = clientX
  lastTapY = clientY
  if (pendingTapTimer) clearTimeout(pendingTapTimer)
  pendingTapTimer = setTimeout(() => {
    pendingTapTimer = null
    if (scale.value > 1) {
      // 缩放态单击：还原
      scale.value = 1
      panX.value = 0
      panY.value = 0
    } else {
      close()
    }
  }, 260)
}

function toggleZoom() {
  if (scale.value > 1) {
    scale.value = 1
    panX.value = 0
    panY.value = 0
  } else {
    scale.value = 2.5
  }
}

function onPointerCancel() {
  dragPointerId = null
  dragging.value = false
  dragX.value = 0
  clearLongPress()
}

function clearLongPress() {
  if (longPressTimer) {
    clearTimeout(longPressTimer)
    longPressTimer = null
  }
}

// ---------- 捏合缩放（touch events） ----------

function onTouchStart(e: TouchEvent) {
  activeTouches = e.touches.length
  if (e.touches.length === 2) {
    clearLongPress()
    // 捏合开始：暂停 pointer 手势，避免滑动/点击误触发
    dragPointerId = null
    dragging.value = false
    dragX.value = 0
    if (pendingTapTimer) {
      clearTimeout(pendingTapTimer)
      pendingTapTimer = null
    }
    lastTapTime = 0
    pinchDist = distance(e.touches[0], e.touches[1])
    pinchScale = scale.value
    pinchStartPanX = panX.value
    pinchStartPanY = panY.value
  }
}

function onTouchMove(e: TouchEvent) {
  if (e.touches.length === 2) {
    e.preventDefault()
    const dist = distance(e.touches[0], e.touches[1])
    if (pinchDist > 0) {
      const next = clamp(pinchScale * (dist / pinchDist), 1, 4)
      scale.value = next
      // 围绕捏合中心缩放（近似）
      const midX = (e.touches[0].clientX + e.touches[1].clientX) / 2
      const midY = (e.touches[0].clientY + e.touches[1].clientY) / 2
      const vw = viewport.value?.clientWidth ?? window.innerWidth
      const vh = viewport.value?.clientHeight ?? window.innerHeight
      panX.value = clamp(
        pinchStartPanX + (vw / 2 - midX) * ((next / pinchScale) - 1),
        -(vw / 2) * (next - 1),
        (vw / 2) * (next - 1),
      )
      panY.value = clamp(
        pinchStartPanY + (vh / 2 - midY) * ((next / pinchScale) - 1),
        -(vh / 2) * (next - 1),
        (vh / 2) * (next - 1),
      )
    }
  }
}

function onTouchEnd(e: TouchEvent) {
  activeTouches = e.touches.length
  if (e.touches.length < 2) pinchDist = 0
  if (e.touches.length === 0) {
    pinchDist = 0
    if (scale.value < 1.05) {
      scale.value = 1
      panX.value = 0
      panY.value = 0
    }
  }
}

function distance(a: Touch, b: Touch) {
  return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY)
}

function clamp(v: number, min: number, max: number) {
  return Math.min(Math.max(v, min), max)
}

// ---------- 保存图片 ----------

async function saveImage() {
  const url = imageUrl.value
  if (!url) return
  try {
    const resp = await fetch(url, { mode: 'cors' })
    if (!resp.ok) throw new Error('fetch failed')
    const blob = await resp.blob()
    const objectUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = objectUrl
    const ext = (url.split('.').pop() || 'jpg').split('?')[0].slice(0, 6)
    a.download = `image-${current.value + 1}.${ext === 'jpg' ? 'jpg' : ext}`
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(objectUrl), 4000)
    showToast('已保存到相册')
  } catch {
    // 跨域受限时退化为新标签页打开原图
    window.open(url, '_blank', 'noopener')
    showToast('已打开原图')
  }
}

// ---------- 预览布局 ----------

const trackStyle = computed(() => {
  const base = -current.value * 100
  const offset = scale.value > 1 ? 0 : dragX.value
  return {
    transform: `translateX(calc(${base}% + ${offset}px))`,
    transition: dragging.value ? 'none' : 'transform 0.3s cubic-bezier(0.25, 0.8, 0.25, 1)',
  }
})

const imageStyle = computed(() => {
  if (scale.value <= 1 && panX.value === 0 && panY.value === 0) return {}
  return {
    transform: `translate(${panX.value}px, ${panY.value}px) scale(${scale.value})`,
  }
})
</script>

<template>
  <Teleport to="body">
    <Transition name="viewer-fade">
      <div
        v-if="open"
        class="image-viewer"
        role="dialog"
        aria-modal="true"
        aria-label="图片查看"
        @touchstart.passive="onTouchStart"
        @touchmove.passive="onTouchMove"
        @touchend="onTouchEnd"
      >
        <!-- 顶部信息 -->
        <header class="image-viewer__top">
          <button class="image-viewer__btn" aria-label="关闭" @click="close">
            <span class="material-symbols-outlined">close</span>
          </button>
          <span v-if="total > 1" class="image-viewer__counter">{{ current + 1 }} / {{ total }}</span>
          <span class="image-viewer__hint">长按保存 · 双击缩放</span>
        </header>

        <div
          ref="viewport"
          class="image-viewer__viewport"
          @pointerdown="onPointerDown"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
          @pointercancel="onPointerCancel"
        >
          <div class="image-viewer__track" :style="trackStyle">
            <div
              v-for="(url, i) in images"
              :key="i"
              class="image-viewer__slide"
              :class="{ 'image-viewer__slide--active': i === current }"
            >
              <img
                v-if="url"
                :src="url"
                :alt="`图片 ${i + 1}`"
                class="image-viewer__img"
                draggable="false"
                :style="i === current ? imageStyle : {}"
                @dragstart.prevent
              />
            </div>
          </div>
        </div>

        <!-- 保存提示 -->
        <Transition name="viewer-toast">
          <div v-if="toast" class="image-viewer__toast">{{ toast }}</div>
        </Transition>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.image-viewer {
  position: fixed;
  inset: 0;
  z-index: 200;
  background: rgba(5, 6, 4, 0.96);
  display: flex;
  flex-direction: column;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
}

.image-viewer__top {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  z-index: 3;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: max(12px, env(safe-area-inset-top)) 16px 8px;
  pointer-events: none;
}

.image-viewer__btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
  pointer-events: auto;
  backdrop-filter: blur(8px);
}

.image-viewer__counter {
  font-size: 14px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
}

.image-viewer__hint {
  margin-left: auto;
  font-size: 11px;
  color: rgba(255, 255, 255, 0.55);
}

.image-viewer__viewport {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  cursor: grab;
  touch-action: none;
}

.image-viewer__viewport:active {
  cursor: grabbing;
}

.image-viewer__track {
  display: flex;
  height: 100%;
  will-change: transform;
}

.image-viewer__slide {
  flex: 0 0 100%;
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 8px;
}

.image-viewer__img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  border-radius: 4px;
  box-shadow: 0 8px 40px rgba(0, 0, 0, 0.5);
  transition: transform 0.25s cubic-bezier(0.25, 0.8, 0.25, 1);
  will-change: transform;
}

.image-viewer__toast {
  position: absolute;
  bottom: max(24px, env(safe-area-inset-bottom));
  left: 50%;
  transform: translateX(-50%);
  padding: 8px 18px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: #1d1d1f;
  font-size: 13px;
  font-weight: 600;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
  white-space: nowrap;
}

.viewer-fade-enter-active,
.viewer-fade-leave-active {
  transition: opacity 0.25s ease;
}

.viewer-fade-enter-from,
.viewer-fade-leave-to {
  opacity: 0;
}

.viewer-toast-enter-active,
.viewer-toast-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}

.viewer-toast-enter-from,
.viewer-toast-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(8px);
}

@media (prefers-reduced-motion: reduce) {
  .viewer-fade-enter-active,
  .viewer-fade-leave-active,
  .viewer-toast-enter-active,
  .viewer-toast-leave-active {
    transition: none;
  }
}
</style>
