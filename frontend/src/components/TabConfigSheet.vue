<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { TabId } from '../types'
import {
  AI_TAB,
  DEFAULT_BOTTOM_TAB_IDS,
  MORE_TAB,
  TAB_REGISTRY,
  buildTabBarItems,
  type TabRegistryItem,
} from '../config/tabs'
import { useTabConfig } from '../composables/useTabConfig'
import { haptic } from '../utils/haptics'

const open = defineModel<boolean>('open', { default: false })

const {
  activeBottomIds,
  toggleBottomTab,
  moveBottomTab,
  setBottomTabs,
  minTabs,
  maxTabs,
  bottomTabs,
  ensureLoaded,
} = useTabConfig()

const HAPTIC_KEY = 'shiguang.pref.haptic'
const SPRING_KEY = 'shiguang.pref.dockSpring'

const hint = ref('')
const hapticOn = ref(true)
const springOn = ref(true)
const savedFlash = ref(false)

const BLURBS: Partial<Record<TabId, string>> = {
  home: '全天日程、心情天气与生活轨迹仪表盘',
  journal: '日记、身体与日常总账本',
  water: '每日饮水节律提醒',
  todo: '桌面清单轻点即勾，支持随手速记',
  collection: '钩织、菜谱与灵感收藏统一库',
  inspiration: '每日拾光画片与灵感瀑布流',
}

const GROUPS: { title: string; ids: TabId[]; tone: 'primary' | 'secondary' }[] = [
  {
    title: '日常记录与生活',
    tone: 'primary',
    ids: ['home', 'journal', 'water', 'todo', 'collection'],
  },
  {
    title: '灵感与发现',
    tone: 'secondary',
    ids: ['inspiration'],
  },
]

onMounted(() => {
  hapticOn.value = localStorage.getItem(HAPTIC_KEY) !== '0'
  springOn.value = localStorage.getItem(SPRING_KEY) !== '0'
})

watch(
  () => open.value,
  (isOpen) => {
    if (isOpen) {
      ensureLoaded()
      hint.value = ''
      savedFlash.value = false
      hapticOn.value = localStorage.getItem(HAPTIC_KEY) !== '0'
      springOn.value = localStorage.getItem(SPRING_KEY) !== '0'
    }
  },
)

watch(hapticOn, (v) => localStorage.setItem(HAPTIC_KEY, v ? '1' : '0'))
watch(springOn, (v) => localStorage.setItem(SPRING_KEY, v ? '1' : '0'))

const previewItems = computed(() => buildTabBarItems(bottomTabs.value))

const slotCountLabel = computed(
  () => `${previewItems.value.length}/${previewItems.value.length}`,
)

function close() {
  open.value = false
  hint.value = ''
  savedFlash.value = false
}

function onDone() {
  savedFlash.value = true
  if (hapticOn.value) haptic('success')
  window.setTimeout(() => close(), 480)
}

function isChecked(id: TabId) {
  return activeBottomIds.value.includes(id)
}

function canRemove(id: TabId) {
  return isChecked(id) && activeBottomIds.value.length > minTabs
}

function onRemove(id: TabId) {
  if (!canRemove(id)) {
    hint.value = `至少保留 ${minTabs} 个内容位`
    return
  }
  const result = toggleBottomTab(id)
  hint.value = result.ok ? '' : (result.reason ?? '无法移除')
  if (result.ok && hapticOn.value) haptic('light')
}

function onReplace(id: TabId) {
  if (isChecked(id)) return
  const current = [...activeBottomIds.value]
  if (current.length < maxTabs) {
    const result = toggleBottomTab(id)
    hint.value = result.ok ? '' : (result.reason ?? '无法添加')
    if (result.ok && hapticOn.value) haptic('light')
    return
  }
  // 已满：替换最后一个内容位
  const next = [...current]
  next[next.length - 1] = id
  setBottomTabs(next)
  hint.value = ''
  if (hapticOn.value) haptic('light')
}

function onMove(id: TabId, direction: -1 | 1) {
  moveBottomTab(id, direction)
  if (hapticOn.value) haptic('light')
}

function onReset() {
  setBottomTabs([...DEFAULT_BOTTOM_TAB_IDS])
  hint.value = ''
  if (hapticOn.value) haptic('light')
}

function candidateGroups() {
  return GROUPS.map((g) => ({
    ...g,
    tabs: g.ids
      .map((id) => TAB_REGISTRY.find((t) => t.id === id))
      .filter((t): t is TabRegistryItem => t != null && !isChecked(t.id)),
  })).filter((g) => g.tabs.length > 0)
}

const poolGroups = computed(() => candidateGroups())

function iconTone(id: string) {
  if (id === 'water') return 'bg-secondary-fixed/50 text-secondary'
  if (id === 'todo') return 'bg-secondary-fixed/40 text-primary'
  if (id === 'home') return 'bg-tertiary-fixed/40 text-tertiary'
  if (id === 'collection') return 'bg-[var(--warm-tint)] text-primary-container'
  return 'bg-[var(--warm-tint)] text-primary'
}

function actionLabel(id: TabId) {
  if (isChecked(id)) return '已常驻'
  if (activeBottomIds.value.length >= maxTabs) return '替换'
  return '加入'
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="open"
        class="fixed inset-0 z-[100] bg-inverse-surface/30 backdrop-blur-[6px]"
        @click="close"
      ></div>
    </Transition>

    <Transition name="rise">
      <section
        v-if="open"
        class="tab-config-sheet fixed bottom-0 left-1/2 z-[101] flex max-h-[92dvh] w-full max-w-[640px] flex-col overflow-hidden rounded-t-[28px] bg-white/95 shadow-[0_-12px_44px_rgba(44,70,53,0.12)] backdrop-blur-2xl"
        role="dialog"
        aria-label="底栏常驻排布"
        @click.stop
      >
        <div
          class="h-1 w-full bg-gradient-to-r from-transparent via-white/80 to-transparent"
        ></div>

        <header class="flex shrink-0 flex-col px-4 pb-2 pt-1">
          <div class="flex w-full justify-center py-1.5">
            <div class="h-1 w-9 rounded-full bg-on-surface/20"></div>
          </div>
          <div class="mt-1 flex items-center justify-between">
            <button
              type="button"
              class="rounded-lg px-2 py-1.5 text-[13px] font-semibold text-[var(--text-muted)] active:bg-surface-container"
              @click="close"
            >
              取消
            </button>
            <h2 class="font-display text-[20px] font-medium tracking-tight text-on-surface">
              底栏常驻排布
            </h2>
            <button
              type="button"
              class="flex items-center gap-1 rounded-full px-3.5 py-1.5 text-[13px] font-semibold text-on-primary shadow-[0_2px_8px_rgba(67,94,75,0.25)] active:scale-95"
              :class="savedFlash ? 'bg-secondary' : 'bg-primary-container'"
              @click="onDone"
            >
              <span class="material-symbols-outlined text-[16px]">{{
                savedFlash ? 'done_all' : 'check'
              }}</span>
              <span>{{ savedFlash ? '已保存' : '完成' }}</span>
            </button>
          </div>
          <p class="mt-1 px-4 text-center text-[12px] text-[var(--text-muted)]">
            编排底部内容位（{{ minTabs }}–{{ maxTabs }} 个），助手与「更多」为系统常驻
          </p>
        </header>

        <div
          class="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto px-4 pb-[max(24px,env(safe-area-inset-bottom))] pt-1"
        >
          <!-- 当前槽位预览 -->
          <div class="flex flex-col gap-1.5">
            <div class="flex items-center justify-between px-1">
              <span
                class="flex items-center gap-1 text-[13px] font-semibold text-on-surface-variant"
              >
                <span class="material-symbols-outlined text-[17px] text-primary"
                >view_carousel</span>
                当前底栏槽位 ({{ slotCountLabel }})
              </span>
              <span
                class="rounded-full bg-surface-container px-2 py-0.5 text-[10px] font-semibold text-[var(--text-muted)]"
              >
                点箭头调整次序
              </span>
            </div>

            <div
              class="flex flex-col gap-2.5 rounded-2xl bg-surface-container-low p-3 shadow-[inset_0_1px_3px_rgba(0,0,0,0.03)]"
            >
              <div
                class="grid items-center justify-items-center gap-1.5"
                :style="{ gridTemplateColumns: `repeat(${previewItems.length}, minmax(0, 1fr))` }"
              >
                <template v-for="tab in previewItems" :key="tab.id">
                  <!-- AI 锁定 -->
                  <div
                    v-if="tab.id === AI_TAB.id"
                    class="relative flex aspect-square w-full max-w-[58px] flex-col items-center justify-center rounded-xl bg-primary-container text-on-primary shadow-[0_6px_16px_rgba(67,94,75,0.32)]"
                  >
                    <div
                      class="absolute -top-1 rounded-full bg-tertiary-fixed px-1.5 text-[9px] font-semibold tracking-wider text-on-tertiary-fixed shadow-sm"
                    >
                      锁定
                    </div>
                    <div
                      class="mb-0.5 mt-1 flex h-7 w-7 items-center justify-center rounded-full bg-white/80 text-primary-container"
                    >
                      <span class="material-symbols-outlined filled-icon text-[19px]"
                      >auto_awesome</span>
                    </div>
                    <span class="truncate text-[10px] font-semibold text-primary-fixed"
                    >拾光AI</span>
                  </div>

                  <!-- 更多 固定 -->
                  <div
                    v-else-if="tab.id === MORE_TAB.id"
                    class="relative flex aspect-square w-full max-w-[58px] flex-col items-center justify-center rounded-xl bg-surface-container-lowest opacity-90 shadow-sm"
                  >
                    <div
                      class="absolute -top-1 rounded-full bg-surface-container px-1 text-[9px] font-semibold tracking-wider text-[var(--text-muted)]"
                    >
                      固定
                    </div>
                    <div
                      class="mb-1 mt-1 flex h-7 w-7 items-center justify-center rounded-lg bg-surface-container text-on-surface-variant"
                    >
                      <span class="material-symbols-outlined text-[20px]">grid_view</span>
                    </div>
                    <span class="truncate text-[10px] text-[var(--text-muted)]">更多</span>
                  </div>

                  <!-- 可编辑内容位 -->
                  <div
                    v-else
                    class="group relative flex aspect-square w-full max-w-[58px] flex-col items-center justify-center rounded-xl bg-surface-container-lowest shadow-sm transition-transform active:scale-95"
                  >
                    <button
                      type="button"
                      class="absolute -right-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-error text-on-error shadow-sm active:scale-90"
                      :aria-label="`移除${tab.label}`"
                      :disabled="!canRemove(tab.id as TabId)"
                      :class="!canRemove(tab.id as TabId) ? 'opacity-30' : ''"
                      @click="onRemove(tab.id as TabId)"
                    >
                      <span class="material-symbols-outlined text-[13px]">remove</span>
                    </button>
                    <div
                      class="mb-1 flex h-7 w-7 items-center justify-center rounded-lg"
                      :class="iconTone(tab.id)"
                    >
                      <span
                        class="material-symbols-outlined text-[20px]"
                        :class="tab.id === 'water' ? 'filled-icon' : ''"
                      >{{ tab.icon }}</span>
                    </div>
                    <span class="truncate text-[10px] text-on-surface">{{ tab.label }}</span>
                    <div class="mt-0.5 flex gap-0.5">
                      <button
                        type="button"
                        class="flex h-4 w-4 items-center justify-center rounded text-on-surface-variant/70 active:bg-surface-container"
                        aria-label="左移"
                        @click="onMove(tab.id as TabId, -1)"
                      >
                        <span class="material-symbols-outlined text-[12px]">chevron_left</span>
                      </button>
                      <button
                        type="button"
                        class="flex h-4 w-4 items-center justify-center rounded text-on-surface-variant/70 active:bg-surface-container"
                        aria-label="右移"
                        @click="onMove(tab.id as TabId, 1)"
                      >
                        <span class="material-symbols-outlined text-[12px]">chevron_right</span>
                      </button>
                    </div>
                  </div>
                </template>
              </div>

              <div
                class="flex items-center justify-center gap-1.5 rounded-lg bg-white/80 px-2 py-1"
              >
                <span class="material-symbols-outlined text-[15px] text-primary">info</span>
                <span class="text-[10px] font-semibold text-[var(--text-muted)]">
                  「拾光AI」与「更多」为系统常驻枢纽，不可移出
                </span>
              </div>
            </div>
          </div>

          <p
            v-if="hint"
            class="rounded-lg bg-tertiary-container/40 px-3 py-2 text-center text-[12px] text-on-tertiary-container"
          >
            {{ hint }}
          </p>

          <!-- 备选模块池 -->
          <div class="flex flex-col gap-4">
            <div class="flex items-center justify-between px-1">
              <span class="text-[13px] font-semibold text-on-surface-variant"
              >备选功能模块与生活场景</span>
              <span class="text-[10px] font-semibold text-[var(--text-muted)]">
                {{
                  activeBottomIds.length >= maxTabs
                    ? '点击替换末位内容位'
                    : '点击加入底栏'
                }}
              </span>
            </div>

            <div
              v-if="!poolGroups.length"
              class="rounded-xl bg-surface-container-low px-4 py-5 text-center text-[13px] text-[var(--text-muted)]"
            >
              可配置模块均已常驻底栏
            </div>

            <div
              v-for="group in poolGroups"
              :key="group.title"
              class="flex flex-col gap-1.5"
            >
              <div class="flex items-center gap-1.5 px-1">
                <span
                  class="h-1.5 w-1.5 rounded-full"
                  :class="group.tone === 'primary' ? 'bg-primary' : 'bg-secondary'"
                ></span>
                <span class="text-[13px] font-semibold text-[var(--text-muted)]">{{
                  group.title
                }}</span>
              </div>

              <div
                v-for="tab in group.tabs"
                :key="tab.id"
                class="flex items-center justify-between rounded-xl bg-surface-container-low p-3 shadow-sm"
              >
                <div class="flex min-w-0 items-center gap-3">
                  <div
                    class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl"
                    :class="iconTone(tab.id)"
                  >
                    <span class="material-symbols-outlined text-[22px]">{{ tab.icon }}</span>
                  </div>
                  <div class="flex min-w-0 flex-col">
                    <span class="truncate text-[17px] font-semibold tracking-tight text-on-surface">{{
                      tab.label
                    }}</span>
                    <span class="truncate text-[12px] text-[var(--text-muted)]">{{
                      BLURBS[tab.id] || '可钉入底栏常驻'
                    }}</span>
                  </div>
                </div>
                <button
                  type="button"
                  class="flex shrink-0 items-center gap-0.5 rounded-lg bg-white px-2.5 py-1 text-[13px] font-semibold text-primary shadow-sm active:scale-95"
                  @click="onReplace(tab.id)"
                >
                  <span class="material-symbols-outlined text-[16px]">{{
                    activeBottomIds.length >= maxTabs ? 'swap_horiz' : 'add'
                  }}</span>
                  <span>{{ actionLabel(tab.id) }}</span>
                </button>
              </div>
            </div>

            <!-- 搜索入口：未做成底栏 Tab，置灰示意 -->
            <div
              class="flex items-center justify-between rounded-xl bg-surface-container-low/70 p-3 opacity-45"
              aria-disabled="true"
            >
              <div class="flex min-w-0 items-center gap-3">
                <div
                  class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-surface-container text-outline"
                >
                  <span class="material-symbols-outlined text-[22px]">manage_search</span>
                </div>
                <div class="flex min-w-0 flex-col">
                  <span class="truncate text-[17px] font-semibold text-on-surface"
                  >搜索与拾遗</span>
                  <span class="truncate text-[12px] text-[var(--text-muted)]"
                  >全文深搜 · 筹备中，暂不可钉入底栏</span>
                </div>
              </div>
              <span
                class="rounded-lg bg-surface-container px-2.5 py-1 text-[12px] font-semibold text-outline"
              >筹备中</span>
            </div>
          </div>

          <!-- 交互偏好 -->
          <div class="flex flex-col gap-1.5">
            <span class="px-1 text-[13px] font-semibold text-on-surface-variant"
            >交互反馈偏好</span>
            <div class="flex flex-col gap-3 rounded-2xl bg-surface-container-low p-3">
              <div class="flex items-center justify-between">
                <div class="flex flex-col">
                  <span class="text-[15px] text-on-surface">Dock 弹性吸附动效</span>
                  <span class="text-[10px] font-semibold text-[var(--text-muted)]"
                  >本地偏好标记（动效逐步接入）</span>
                </div>
                <button
                  type="button"
                  class="relative h-6 w-11 shrink-0 rounded-full transition-colors"
                  :class="springOn ? 'bg-primary-container' : 'bg-surface-container-highest'"
                  role="switch"
                  :aria-checked="springOn"
                  @click="springOn = !springOn"
                >
                  <span
                    class="absolute top-0.5 left-0.5 h-5 w-5 rounded-full bg-white shadow-sm transition-transform"
                    :class="springOn ? 'translate-x-5' : 'translate-x-0'"
                  />
                </button>
              </div>
              <div class="h-px w-full bg-outline-variant/30"></div>
              <div class="flex items-center justify-between">
                <div class="flex flex-col">
                  <span class="text-[15px] text-on-surface">触觉震动微反馈</span>
                  <span class="text-[10px] font-semibold text-[var(--text-muted)]"
                  >切换标签与调整槽位时细致点按</span>
                </div>
                <button
                  type="button"
                  class="relative h-6 w-11 shrink-0 rounded-full transition-colors"
                  :class="hapticOn ? 'bg-primary-container' : 'bg-surface-container-highest'"
                  role="switch"
                  :aria-checked="hapticOn"
                  @click="hapticOn = !hapticOn"
                >
                  <span
                    class="absolute top-0.5 left-0.5 h-5 w-5 rounded-full bg-white shadow-sm transition-transform"
                    :class="hapticOn ? 'translate-x-5' : 'translate-x-0'"
                  />
                </button>
              </div>
            </div>
          </div>

          <!-- 重置 -->
          <div class="flex flex-col items-center pb-2 pt-1">
            <button
              type="button"
              class="flex items-center gap-1.5 rounded-full px-4 py-2 text-[12px] text-[var(--text-muted)] active:bg-surface-container"
              @click="onReset"
            >
              <span class="material-symbols-outlined text-[16px]">restart_alt</span>
              <span>恢复默认排布设置</span>
            </button>
            <span class="mt-1 text-[10px] font-semibold text-outline-variant"
            >拾光 Keeptime · 流光常驻架构</span>
          </div>
        </div>
      </section>
    </Transition>
  </Teleport>
</template>

<style scoped>
.tab-config-sheet {
  transform: translateX(-50%);
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.25s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.rise-enter-active {
  transition: transform 0.42s cubic-bezier(0.32, 0.72, 0, 1);
}

.rise-leave-active {
  transition: transform 0.28s ease;
}

.rise-enter-from,
.rise-leave-to {
  transform: translateX(-50%) translateY(100%);
}

.rise-enter-to,
.rise-leave-from {
  transform: translateX(-50%) translateY(0);
}

@media (prefers-reduced-motion: reduce) {
  .rise-enter-active,
  .rise-leave-active {
    transition: opacity 0.2s ease;
  }

  .rise-enter-from,
  .rise-leave-to {
    transform: translateX(-50%);
    opacity: 0;
  }
}
</style>
