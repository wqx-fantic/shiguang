<script setup lang="ts">
import { computed, nextTick, provide, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AppTabBar from './components/AppTabBar.vue'
import ViewportDebugPanel from './components/ViewportDebugPanel.vue'
import { AI_TAB } from './config/tabs'
import { useKeyboardInset } from './composables/useKeyboardInset'
import { usePullToRefresh } from './composables/usePullToRefresh'
import type { RegisterPageRefresh } from './composables/usePageRefresh'

const route = useRoute()

const isLoginRoute = computed(() => route.path === '/login')
const isAiRoute = computed(() => route.path === AI_TAB.to)
const { isOpen: keyboardOpen, offsetTop, visualHeight } = useKeyboardInset()
const aiKeyboard = computed(() => keyboardOpen.value && isAiRoute.value)

/**
 * 主底栏只在一级 Tab 页常驻（meta.tab）。
 * 二级页（详情 / 搜索等）隐藏，避免与页内操作栏叠在一起。
 * 助手页键盘弹起时也暂时隐藏。
 */
const showTabBar = computed(() => Boolean(route.meta.tab) && !aiKeyboard.value)
const hideTabBar = computed(() => !showTabBar.value)

const scrollEl = ref<HTMLElement | null>(null)
const scrollPositions = new Map<string, number>()

const tabViews = [
  'AiChatView',
  'HomeView',
  'InspirationView',
  'CollectionView',
  'WaterView',
  'TodoView',
  'JournalView',
  'MoreView',
]

const refreshers = new Map<string, () => Promise<void>>()

const registerPageRefresh: RegisterPageRefresh = (path, fn) => {
  if (fn) refreshers.set(path, fn)
  else refreshers.delete(path)
}

provide('registerPageRefresh', registerPageRefresh)

const { pulling, refreshing } = usePullToRefresh(scrollEl, async () => {
  await refreshers.get(route.path)?.()
})

watch(aiKeyboard, (open) => {
  document.documentElement.classList.toggle('ai-keyboard-open', open)
})

watch(
  () => route.path,
  async (_newPath, oldPath) => {
    if (oldPath && scrollEl.value) {
      scrollPositions.set(oldPath, scrollEl.value.scrollTop)
    }
    await nextTick()
    if (scrollEl.value) {
      scrollEl.value.scrollTop = scrollPositions.get(route.path) ?? 0
    }
  },
)
</script>

<template>
  <RouterView v-if="isLoginRoute" />
  <div
    v-else
    class="app-host"
    :class="{
      'app-host--no-tabbar': hideTabBar,
      'app-host--keyboard': aiKeyboard,
    }"
    :style="aiKeyboard ? {
      '--vv-offset': `${offsetTop}px`,
      '--vv-height': `${visualHeight}px`,
    } : undefined"
  >
    <main class="app-main">
      <div
        v-if="pulling > 0 || refreshing"
        class="ptr"
        :style="{ height: `${Math.max(pulling, refreshing ? 48 : 0)}px` }"
      >
        {{ refreshing ? '正在刷新' : pulling >= 64 ? '松开刷新' : '下拉刷新' }}
      </div>
      <div
        ref="scrollEl"
        class="app-scroll"
        :class="{ 'app-scroll--fill': isAiRoute }"
      >
        <RouterView v-slot="{ Component }">
          <KeepAlive :include="tabViews">
            <component :is="Component" />
          </KeepAlive>
        </RouterView>
      </div>
    </main>

    <AppTabBar v-if="!hideTabBar" />
    <ViewportDebugPanel />
  </div>
</template>

<style scoped>
.app-host {
  position: relative;
  isolation: isolate;
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 640px;
  margin: 0 auto;
  height: 100vh;
  height: 100svh;
  height: 100dvh;
  overflow: hidden;
  background: var(--color-background);
  transform: scale(calc(1 - 0.045 * var(--sheet-progress, 0)));
  transform-origin: center top;
  border-radius: calc(12px * var(--sheet-progress, 0));
}

.app-main {
  position: relative;
  flex: 1 1 auto;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.app-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
  touch-action: pan-y;
  padding-bottom: calc(var(--tabbar-shell-h) - 20px);
}

.app-scroll--fill {
  overflow: hidden;
  display: flex;
  flex-direction: column;
  padding-bottom: var(--tabbar-shell-h);
}

.app-scroll--fill > :deep(*) {
  flex: 1 1 auto;
  min-height: 0;
}

.app-host--no-tabbar .app-scroll {
  padding-bottom: max(16px, var(--safe-bottom));
}

/* 助手 + 键盘：壳层贴住可见区域，不再用整页高度加底边距把内容顶上去 */
.app-host--keyboard {
  position: fixed;
  top: var(--vv-offset, 0px);
  left: 50%;
  width: 100%;
  max-width: 640px;
  height: var(--vv-height, 100dvh);
  max-height: var(--vv-height, 100dvh);
  margin: 0;
  transform: translateX(-50%) scale(calc(1 - 0.045 * var(--sheet-progress, 0)));
}

.app-host--keyboard .app-scroll--fill {
  padding-bottom: 0;
}

.ptr {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding-bottom: 8px;
  font-size: 13px;
  color: var(--color-on-surface-variant);
  overflow: hidden;
}

html.is-standalone .app-host {
  position: fixed;
  inset: 0;
  height: auto;
  min-height: 0;
  margin: 0 auto;
  max-width: 640px;
}

html.is-standalone .app-host.app-host--keyboard {
  inset: auto;
  top: var(--vv-offset, 0px);
  left: 50%;
  height: var(--vv-height, 100dvh);
  max-height: var(--vv-height, 100dvh);
  transform: translateX(-50%);
}
</style>
