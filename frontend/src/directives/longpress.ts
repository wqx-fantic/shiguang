import type { Directive } from 'vue'

/**
 * v-longpress：长按触发。
 * 用法：`v-longpress="{ onLongPress: handler, duration: 500 }"`
 * 触发后会在元素上标记 data-longpressed="1"（约 600ms 后清除），
 * 供 click 处理器判断并抑制长按后触发的点击。
 */
interface LongPressBinding {
  onLongPress: (event: PointerEvent) => void
  duration?: number
}

const SUPPRESS_MS = 600

export const vLongpress: Directive<HTMLElement, LongPressBinding> = {
  mounted(el, binding) {
    let timer: ReturnType<typeof setTimeout> | null = null
    let startX = 0
    let startY = 0

    const clear = () => {
      if (timer) {
        clearTimeout(timer)
        timer = null
      }
    }

    const onPointerDown = (e: PointerEvent) => {
      if (e.button !== 0 && e.pointerType === 'mouse') return
      startX = e.clientX
      startY = e.clientY
      clear()
      const duration = binding.value?.duration ?? 500
      timer = setTimeout(() => {
        timer = null
        el.dataset.longpressed = '1'
        setTimeout(() => delete el.dataset.longpressed, SUPPRESS_MS)
        binding.value?.onLongPress(e)
      }, duration)
    }

    const onPointerMove = (e: PointerEvent) => {
      if (!timer) return
      if (Math.abs(e.clientX - startX) > 10 || Math.abs(e.clientY - startY) > 10) {
        clear()
      }
    }

    const onPointerEnd = () => clear()

    el.addEventListener('pointerdown', onPointerDown)
    el.addEventListener('pointermove', onPointerMove)
    el.addEventListener('pointerup', onPointerEnd)
    el.addEventListener('pointercancel', onPointerEnd)

    ;(el as unknown as { __longpressCleanup?: () => void }).__longpressCleanup = () => {
      clear()
      el.removeEventListener('pointerdown', onPointerDown)
      el.removeEventListener('pointermove', onPointerMove)
      el.removeEventListener('pointerup', onPointerEnd)
      el.removeEventListener('pointercancel', onPointerEnd)
    }
  },
  unmounted(el) {
    ;(el as unknown as { __longpressCleanup?: () => void }).__longpressCleanup?.()
  },
}
