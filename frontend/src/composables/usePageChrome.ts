import {
  onActivated,
  onDeactivated,
  onMounted,
  onUnmounted,
  ref,
  watch,
  type Ref,
} from 'vue'

export interface PageChromeAction {
  label: string
  icon?: string
  ariaLabel?: string
  onClick: () => void
}

const action = ref<PageChromeAction | null>(null)
const overlayScrollTop = ref<number | null>(null)

let actionOwner: symbol | null = null
let scrollOwner: symbol | null = null

export function usePageChrome() {
  return { action, overlayScrollTop }
}

/** 当前页登记唯一主操作；离开或停用时自动摘掉 */
export function usePageAction(source: () => PageChromeAction) {
  const id = Symbol('page-action')

  function bind() {
    actionOwner = id
    action.value = source()
  }

  function unbind() {
    if (actionOwner === id) {
      actionOwner = null
      action.value = null
    }
  }

  onMounted(bind)
  onActivated(bind)
  onDeactivated(unbind)
  onUnmounted(unbind)
}

/** 助手等内部滚动页：用这块区域的 scrollTop 驱动玻璃顶栏 */
export function useOverlayCompactScroll(el: Ref<HTMLElement | null>) {
  const id = Symbol('overlay-scroll')

  function onScroll() {
    if (scrollOwner !== id) return
    overlayScrollTop.value = el.value?.scrollTop ?? 0
  }

  function attach(target: HTMLElement | null) {
    target?.addEventListener('scroll', onScroll, { passive: true })
    onScroll()
  }

  function detach(target: HTMLElement | null) {
    target?.removeEventListener('scroll', onScroll)
  }

  function bind() {
    scrollOwner = id
    attach(el.value)
  }

  function unbind() {
    detach(el.value)
    if (scrollOwner === id) {
      scrollOwner = null
      overlayScrollTop.value = null
    }
  }

  onMounted(bind)
  onActivated(bind)
  onDeactivated(unbind)
  onUnmounted(unbind)
  watch(el, (next, prev) => {
    detach(prev ?? null)
    if (scrollOwner === id) attach(next)
  })
}
