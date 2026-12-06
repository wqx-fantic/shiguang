import { onBeforeUnmount, ref, watch, type Ref } from 'vue'

const THRESHOLD = 64

export function usePullToRefresh(
  el: Ref<HTMLElement | null>,
  refresh: () => Promise<void>,
) {
  const pulling = ref(0)
  const refreshing = ref(false)

  let pointerId: number | null = null
  let startY = 0
  let startX = 0
  let active = false
  let node: HTMLElement | null = null

  function onDown(e: PointerEvent) {
    if (!node || refreshing.value || node.scrollTop > 0) return
    if (e.pointerType === 'mouse' && e.button !== 0) return
    startY = e.clientY
    startX = e.clientX
    pointerId = e.pointerId
    active = false
  }

  function onMove(e: PointerEvent) {
    if (e.pointerId !== pointerId || refreshing.value || !node) return
    const dy = e.clientY - startY
    const dx = e.clientX - startX
    if (!active) {
      if (dy > 10 && Math.abs(dy) > Math.abs(dx) * 1.2 && node.scrollTop <= 0) {
        active = true
      } else if (Math.abs(dx) > 10 || dy < -6) {
        pointerId = null
        return
      }
    }
    if (active) {
      e.preventDefault()
      pulling.value = Math.min(96, dy * 0.46)
    }
  }

  async function onUp(e: PointerEvent) {
    if (e.pointerId !== pointerId) return
    const shouldRefresh = active && pulling.value >= THRESHOLD
    pointerId = null
    active = false
    if (!shouldRefresh) {
      pulling.value = 0
      return
    }
    refreshing.value = true
    pulling.value = 48
    try {
      await refresh()
    } finally {
      refreshing.value = false
      pulling.value = 0
    }
  }

  function onCancel() {
    pointerId = null
    active = false
    if (!refreshing.value) pulling.value = 0
  }

  function bind(next: HTMLElement | null) {
    if (node) {
      node.removeEventListener('pointerdown', onDown)
      node.removeEventListener('pointermove', onMove)
      node.removeEventListener('pointerup', onUp)
      node.removeEventListener('pointercancel', onCancel)
    }
    node = next
    if (node) {
      node.addEventListener('pointerdown', onDown)
      node.addEventListener('pointermove', onMove, { passive: false })
      node.addEventListener('pointerup', onUp)
      node.addEventListener('pointercancel', onCancel)
    }
  }

  const stop = watch(el, (next) => bind(next), { immediate: true })

  onBeforeUnmount(() => {
    stop()
    bind(null)
  })

  return { pulling, refreshing }
}
