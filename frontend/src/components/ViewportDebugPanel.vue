<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { collectViewportMetrics, type ViewportMetrics } from '../utils/pwaViewport'

/**
 * 视口自检面板。真机 PWA 里没有 DevTools，底栏贴不贴底只能靠现场数值判断。
 * 在底栏左下角连点 3 下（1.2 秒内）打开，避开右上角 AI 按钮。
 */
const TAP_COUNT = 3
const TAP_WINDOW_MS = 1200
const HOTSPOT_SIZE = 72

const open = ref(false)
const metrics = ref<ViewportMetrics | null>(null)

let taps: number[] = []

function refresh() {
  metrics.value = collectViewportMetrics()
}

function onPointerDown(e: PointerEvent) {
  const inHotspot = e.clientX < HOTSPOT_SIZE && e.clientY > window.innerHeight - HOTSPOT_SIZE * 1.4
  if (!inHotspot) return

  const now = Date.now()
  taps = taps.filter((t) => now - t < TAP_WINDOW_MS)
  taps.push(now)
  if (taps.length < TAP_COUNT) return

  taps = []
  open.value = !open.value
  if (open.value) refresh()
}

onMounted(() => window.addEventListener('pointerdown', onPointerDown, true))
onBeforeUnmount(() => window.removeEventListener('pointerdown', onPointerDown, true))

/** 底栏底边到布局视口底边的距离，正常应为 0 */
function tabGap(m: ViewportMetrics) {
  return m.tabBarBottom === null ? '—' : `${m.innerHeight - m.tabBarBottom}px`
}

/** 布局视口比物理屏幕矮多少，正常应为 0 */
function screenGap(m: ViewportMetrics) {
  return `${m.screenHeight - m.innerHeight}px`
}

async function copyReport() {
  if (!metrics.value) return
  try {
    await navigator.clipboard.writeText(JSON.stringify(metrics.value, null, 2))
  } catch {
    /* 剪贴板不可用时忽略，用户可以直接截图 */
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="vp-debug" role="dialog" aria-label="视口自检">
      <div v-if="metrics" class="vp-debug__body">
        <h2 class="vp-debug__title">视口自检</h2>

        <p class="vp-debug__verdict" :class="metrics.bottomGap === 0 ? 'is-ok' : 'is-bad'">
          {{
            metrics.bottomGap === 0
              ? '底栏已贴住物理屏幕底'
              : `底栏离屏幕底还差 ${metrics.bottomGap}px（视口未覆盖屏幕底部）`
          }}
        </p>

        <dl class="vp-debug__grid">
          <dt>构建</dt>
          <dd>{{ metrics.buildId }}</dd>
          <dt>standalone</dt>
          <dd>
            {{ metrics.standalone }} / media {{ metrics.displayModeMatches }} / nav
            {{ metrics.navigatorStandalone }}
          </dd>
          <dt>safe-area</dt>
          <dd>
            上 {{ metrics.insets.top }} · 下 {{ metrics.insets.bottom }} · 左
            {{ metrics.insets.left }} · 右 {{ metrics.insets.right }}
          </dd>
          <dt>innerHeight</dt>
          <dd>{{ metrics.innerHeight }}</dd>
          <dt>screen.height</dt>
          <dd>{{ metrics.screenHeight }}</dd>
          <dt>视口比屏幕矮</dt>
          <dd>{{ screenGap(metrics) }}</dd>
          <dt>底栏离屏幕底</dt>
          <dd :class="metrics.bottomGap === 0 ? 'is-ok' : 'is-bad'">{{ metrics.bottomGap }}px</dd>
          <dt>visualViewport</dt>
          <dd>{{ metrics.visualViewportHeight }}</dd>
          <dt>app-host 底边</dt>
          <dd>{{ metrics.appHostBottom }}</dd>
          <dt>底栏底边</dt>
          <dd>{{ metrics.tabBarBottom }}</dd>
          <dt>底栏离视口底</dt>
          <dd>{{ tabGap(metrics) }}</dd>
          <dt>状态栏样式</dt>
          <dd>{{ metrics.statusBarStyle }}</dd>
          <dt>viewport meta</dt>
          <dd class="vp-debug__meta">{{ metrics.viewportMeta }}</dd>
        </dl>

        <div class="vp-debug__actions">
          <button type="button" @click="refresh">重新测量</button>
          <button type="button" @click="copyReport">复制</button>
          <button type="button" @click="open = false">关闭</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.vp-debug {
  position: fixed;
  inset: 0;
  z-index: 2147483000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(0, 0, 0, 0.55);
}

.vp-debug__body {
  max-height: 100%;
  overflow-y: auto;
  width: 100%;
  max-width: 420px;
  padding: 16px;
  border-radius: 14px;
  background: #fff;
  color: #111;
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.5;
}

.vp-debug__title {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 700;
}

.vp-debug__verdict {
  margin: 0 0 12px;
  padding: 8px 10px;
  border-radius: 8px;
  font-weight: 700;
}

.vp-debug__grid {
  display: grid;
  grid-template-columns: 104px 1fr;
  gap: 4px 10px;
  margin: 0;
}

.vp-debug__grid dt {
  color: #6e6e73;
}

.vp-debug__grid dd {
  margin: 0;
  word-break: break-all;
}

.vp-debug__meta {
  font-size: 11px;
}

.is-ok {
  background: #e6f6e6;
  color: #1c6b2b;
}

.is-bad {
  background: #fde8e4;
  color: #a73b21;
}

.vp-debug__actions {
  display: flex;
  gap: 8px;
  margin-top: 14px;
}

.vp-debug__actions button {
  flex: 1;
  padding: 9px 0;
  border: 1px solid #d2d2d7;
  border-radius: 8px;
  background: #f5f5f7;
  font-size: 12px;
  font-weight: 600;
}
</style>
