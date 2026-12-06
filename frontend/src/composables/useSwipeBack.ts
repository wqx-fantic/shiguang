import { computed, onBeforeUnmount, ref } from 'vue'
import { project, velocityFromSamples } from '../utils/sheetPhysics'

/**
 * iOS 式「屏幕左侧向右滑动返回上一页」手势。
 *
 * - 仅在屏幕左边缘（默认 28px）开始的、明显水平向右的拖动才激活；
 * - 拖动时页面跟随手指平移，超过阈值松手即返回，否则回弹；
 * - 垂直滚动/向左拖动不会干扰（页面正常滚动）；
 * - iOS Safari 普通标签页自带系统边缘返回手势，为避免冲突自动跳过
 *   （独立 PWA / Android / 桌面仍使用本手势）。
 *
 * 用法：
 *   const back = useSwipeBack(() => router.back())
 *   <div :style="back.style" v-on="back.handlers">…</div>
 */

const EDGE_WIDTH = 28
const ACTIVATE_DX = 12
const THRESHOLD = 96
const ANIM_MS = 240

export function useSwipeBack(onBack: () => void) {
  const dragX = ref(0)
  const dragging = ref(false)
  const transitioning = ref(false)

  let startX = 0
  let startY = 0
  let pointerId: number | null = null
  let active = false
  let restoreTimer: ReturnType<typeof setTimeout> | null = null
  const samples: Array<{ t: number; y: number }> = []

  const enabled = !(
    typeof navigator !== 'undefined' &&
    /iP(hone|ad|od)/.test(navigator.userAgent) &&
    !(navigator as unknown as { standalone?: boolean }).standalone
  )

  function finish(back: boolean) {
    active = false
    pointerId = null
    dragging.value = false
    transitioning.value = true
    dragX.value = back ? window.innerWidth : 0
    if (restoreTimer) clearTimeout(restoreTimer)
    restoreTimer = setTimeout(() => {
      transitioning.value = false
      dragX.value = 0
      restoreTimer = null
      if (back) onBack()
    }, ANIM_MS)
  }

  function onPointerDown(e: PointerEvent) {
    if (!enabled || transitioning.value || pointerId !== null) return
    if (e.clientX > EDGE_WIDTH) return
    if (e.pointerType === 'mouse' && e.button !== 0) return
    startX = e.clientX
    startY = e.clientY
    pointerId = e.pointerId
    active = false
    dragging.value = false
    samples.length = 0
    samples.push({ t: performance.now(), y: e.clientX })
  }

  function onPointerMove(e: PointerEvent) {
    if (e.pointerId !== pointerId) return
    const dx = e.clientX - startX
    const dy = e.clientY - startY
    if (!active) {
      if (dx > ACTIVATE_DX && Math.abs(dx) > Math.abs(dy) * 1.5) {
        active = true
        dragging.value = true
      } else if (dx < -ACTIVATE_DX || Math.abs(dy) > ACTIVATE_DX) {
        // 向左拖动或明显纵向滚动：放弃本次手势
        pointerId = null
        return
      }
    }
    if (active) {
      dragX.value = Math.max(0, dx)
      samples.push({ t: performance.now(), y: e.clientX })
      if (samples.length > 6) samples.shift()
    }
  }

  function onPointerUp() {
    if (pointerId === null) return
    if (active) {
      const velocityX = velocityFromSamples(samples)
      const projected = dragX.value + project(velocityX)
      finish(dragX.value > THRESHOLD || velocityX > 800 || projected > THRESHOLD)
    } else {
      pointerId = null
    }
  }

  function onPointerCancel() {
    if (pointerId === null) return
    if (active) finish(false)
    else pointerId = null
  }

  onBeforeUnmount(() => {
    if (restoreTimer) clearTimeout(restoreTimer)
  })

  const style = computed(() => {
    if (!dragging.value && !transitioning.value && dragX.value === 0) return {}
    return {
      transform: `translateX(${dragX.value}px)`,
      transition: dragging.value ? 'none' : `transform ${ANIM_MS}ms cubic-bezier(0.32, 0.72, 0, 1)`,
      boxShadow: dragging.value || dragX.value > 0 ? '-14px 0 32px rgba(0, 0, 0, 0.16)' : undefined,
      willChange: 'transform',
    }
  })

  const handlers = { pointerdown: onPointerDown, pointermove: onPointerMove, pointerup: onPointerUp, pointercancel: onPointerCancel }

  return { style, handlers, dragging }
}
