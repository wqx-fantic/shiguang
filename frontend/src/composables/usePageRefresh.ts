import { inject, onActivated, onDeactivated, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'

export type RegisterPageRefresh = (path: string, fn: (() => Promise<void>) | null) => void

export function usePageRefresh(fn: () => Promise<void>) {
  const register = inject<RegisterPageRefresh | null>('registerPageRefresh', null)
  const route = useRoute()

  function bind() {
    register?.(route.path, fn)
  }

  function unbind() {
    register?.(route.path, null)
  }

  onMounted(bind)
  onActivated(bind)
  onDeactivated(unbind)
  onUnmounted(unbind)
}
