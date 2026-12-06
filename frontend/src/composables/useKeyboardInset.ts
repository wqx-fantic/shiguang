import { onMounted, onUnmounted, ref } from 'vue'

/**
 * 软键盘只缩小 visual viewport，布局高度往往不变，Safari 还会把页面往上推。
 * 这里同时给出可见区域的高度和偏移，让壳层跟着可见区域走，而不是再垫一层键盘高度。
 */
export function useKeyboardInset(threshold = 80) {
  const inset = ref(0)
  const isOpen = ref(false)
  const offsetTop = ref(0)
  const visualHeight = ref(0)
  let baseline = 0
  let frame = 0

  function measure() {
    const vv = window.visualViewport
    if (!vv || vv.scale > 1.05) {
      inset.value = 0
      isOpen.value = false
      offsetTop.value = 0
      visualHeight.value = window.innerHeight
      return
    }
    const layoutH = document.documentElement.clientHeight
    const obscured = Math.max(0, layoutH - vv.height - vv.offsetTop)
    const nextInset = Math.round(obscured)
    const shrunk = baseline > 0 && baseline - vv.height > threshold
    inset.value = nextInset
    offsetTop.value = Math.round(vv.offsetTop)
    visualHeight.value = Math.round(vv.height)
    isOpen.value = nextInset > threshold || shrunk || vv.offsetTop > threshold
    if (!isOpen.value) baseline = window.innerHeight
  }

  function schedule() {
    cancelAnimationFrame(frame)
    frame = requestAnimationFrame(measure)
  }

  function resetBaseline() {
    baseline = window.innerHeight
    schedule()
  }

  onMounted(() => {
    baseline = window.innerHeight
    visualHeight.value = window.innerHeight
    measure()
    const vv = window.visualViewport
    vv?.addEventListener('resize', schedule)
    vv?.addEventListener('scroll', schedule)
    window.addEventListener('resize', schedule)
    window.addEventListener('orientationchange', resetBaseline)
  })

  onUnmounted(() => {
    cancelAnimationFrame(frame)
    const vv = window.visualViewport
    vv?.removeEventListener('resize', schedule)
    vv?.removeEventListener('scroll', schedule)
    window.removeEventListener('resize', schedule)
    window.removeEventListener('orientationchange', resetBaseline)
  })

  return { inset, isOpen, offsetTop, visualHeight }
}
