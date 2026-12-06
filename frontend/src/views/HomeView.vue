<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getHomeSummary, type ApiHomeSummary } from '../api/home'
import {
  listCollections,
  type ApiCollection,
} from '../api/collections'
import { useTodos } from '../composables/useTodos'
import { usePageRefresh } from '../composables/usePageRefresh'
import { haptic } from '../utils/haptics'

defineOptions({ name: 'HomeView' })

const router = useRouter()
const { toggle: toggleTodo } = useTodos()

const summary = ref<ApiHomeSummary | null>(null)
const loading = ref(false)
const loadError = ref('')
const inspiration = ref<ApiCollection | null>(null)
const inspirationIndex = ref(0)
const recipePool = ref<ApiCollection[]>([])

const statusLabels: Record<string, string> = {
  draft: '草稿',
  in_progress: '进行中',
  completed: '已完成',
  archived: '已归档',
}

const water = computed(() => summary.value?.water)
const waterPercent = computed(() => Math.min(1, water.value?.percent ?? 0))
const waterCirc = 125.6
const waterOffset = computed(() => waterCirc * (1 - waterPercent.value))
const todayTodos = computed(() => summary.value?.todos.today_items ?? [])
const pendingAll = computed(() => summary.value?.todos.pending_count ?? 0)
const activeProject = computed(() => summary.value?.crochet ?? null)

/** 首页摘要无完成数；环进度仅表示「今日项 / 全部待办」占比，不作达成率 */
const todoCirc = 125.6
const todoRingOffset = computed(() => {
  const all = pendingAll.value
  if (!all) return todoCirc
  const ratio = Math.min(1, todayTodos.value.length / all)
  return todoCirc * (1 - ratio)
})

const dateMeta = computed(() => formatDateMeta(summary.value?.date))

const inspirationPayload = computed(() => {
  const raw = inspiration.value?.payload
  if (!raw || typeof raw !== 'object') return {} as Record<string, unknown>
  return raw
})

const inspirationTime = computed(() => {
  const m = inspirationPayload.value.timeMinutes
  return typeof m === 'number' && m > 0 ? `约 ${m} 分钟` : null
})

async function loadSummary() {
  loading.value = true
  loadError.value = ''
  try {
    summary.value = await getHomeSummary()
  } catch (error) {
    console.error('[home] summary failed', error)
    loadError.value = '加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function loadInspiration() {
  try {
    const res = await listCollections({ kind: 'recipe', limit: 50 })
    const list = res.items
    recipePool.value = list
    if (!list.length) {
      inspiration.value = null
      return
    }
    inspirationIndex.value = inspirationIndex.value % list.length
    inspiration.value = list[inspirationIndex.value] ?? list[0] ?? null
  } catch (error) {
    console.error('[home] recipes failed', error)
  }
}

function shuffleInspiration() {
  if (!recipePool.value.length) {
    void loadInspiration()
    return
  }
  inspirationIndex.value = (inspirationIndex.value + 1) % recipePool.value.length
  inspiration.value = recipePool.value[inspirationIndex.value] ?? null
  haptic('light')
}

async function onToggleTodo(id: string) {
  await toggleTodo(id)
  haptic('success')
  await loadSummary()
}

function formatDateMeta(iso?: string) {
  const d = iso ? new Date(`${iso}T12:00:00`) : new Date()
  if (Number.isNaN(d.getTime())) return ''
  const weekdays = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
  return `${d.getMonth() + 1}月${d.getDate()}日 · ${weekdays[d.getDay()]}`
}

function formatDue(due?: string) {
  if (!due) return ''
  // due 可能是日期或带时间；只展示可读片段
  if (due.includes('T')) {
    const t = new Date(due)
    if (!Number.isNaN(t.getTime())) {
      return `${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}`
    }
  }
  return due.length > 10 ? due.slice(0, 10) : due
}

async function refreshAll() {
  await Promise.all([loadSummary(), loadInspiration()])
}

onMounted(refreshAll)
onActivated(refreshAll)
usePageRefresh(refreshAll)
</script>

<template>
  <div class="home relative mx-auto max-w-[640px] px-4 pb-[88px]">
    <!-- Ambient glow -->
    <div class="pointer-events-none absolute inset-x-0 top-0 -z-10 h-72 overflow-hidden">
      <div
        class="absolute -top-16 left-1/2 h-[240px] w-[340px] -translate-x-1/2 rounded-full bg-primary-fixed/30 blur-[80px]"
      ></div>
    </div>

    <header class="flex items-end justify-between px-1 pb-4 pt-3">
      <div class="flex flex-col">
        <div class="mb-1 flex items-center gap-2 text-[var(--text-muted)]">
          <span class="material-symbols-outlined text-[15px] text-primary">filter_drama</span>
          <span class="text-[12px] font-medium tracking-tight text-[var(--text-muted)]">
            {{ dateMeta || '今日' }}
          </span>
        </div>
        <h1 class="font-display text-[30px] font-semibold leading-[38px] tracking-[-0.3px] text-on-surface">
          今日
        </h1>
      </div>
      <button
        type="button"
        class="press-spring flex h-9 items-center gap-1.5 rounded-full bg-white px-3.5 shadow-sm"
        aria-label="历览"
        @click="router.push('/journal')"
      >
        <span class="material-symbols-outlined text-[17px] text-primary">calendar_today</span>
        <span class="text-[13px] font-semibold tracking-[0.1px] text-on-surface">历览</span>
        <span class="material-symbols-outlined text-[16px] text-[var(--text-muted)]">expand_more</span>
      </button>
    </header>

    <p
      v-if="loadError"
      class="mb-3 rounded-xl bg-[color-mix(in_srgb,var(--color-error-container)_24%,white)] px-4 py-3 text-sm text-error"
    >
      {{ loadError }}
      <button type="button" class="ml-2 font-semibold underline" @click="loadSummary">重试</button>
    </p>

    <div class="flex flex-col gap-4">
      <!-- 时光速览 -->
      <section class="relative overflow-hidden rounded-[22px] bg-white p-5 shadow-sm">
        <div
          class="pointer-events-none absolute -right-12 -top-12 h-44 w-44 rounded-full bg-gradient-to-bl from-primary-fixed/25 via-[var(--warm-tint)] to-transparent"
        ></div>
        <div class="relative mb-4 flex items-center justify-between">
          <div class="flex items-center gap-2">
            <span class="h-2 w-2 animate-pulse rounded-full bg-primary"></span>
            <span class="text-[13px] font-semibold tracking-tight text-on-surface">时光速览</span>
          </div>
          <span class="text-[12px] font-medium text-[var(--text-muted)]">
            {{ loading && !summary ? '加载中…' : '今日点滴' }}
          </span>
        </div>

        <div class="relative grid grid-cols-3 gap-2.5">
          <!-- 饮水 -->
          <button
            type="button"
            class="press-spring flex flex-col items-center justify-between rounded-[16px] bg-surface-container-low p-3 text-center"
            @click="router.push('/water')"
          >
            <div class="relative my-1 flex h-14 w-14 items-center justify-center">
              <svg
                class="pointer-events-none absolute inset-0 h-14 w-14 -rotate-90"
                viewBox="0 0 48 48"
                aria-hidden="true"
              >
                <circle
                  class="text-outline-variant/30"
                  cx="24"
                  cy="24"
                  r="20"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="4"
                />
                <circle
                  class="text-primary transition-all duration-700"
                  cx="24"
                  cy="24"
                  r="20"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="4"
                  stroke-linecap="round"
                  :stroke-dasharray="waterCirc"
                  :stroke-dashoffset="waterOffset"
                />
              </svg>
              <span
                class="material-symbols-outlined filled-icon relative z-[1] text-[18px] leading-none text-primary"
              >water_drop</span>
            </div>
            <div class="mt-1 flex flex-col items-center">
              <span class="text-[17px] font-semibold tabular-nums text-on-surface">
                {{ (water?.total_ml ?? 0).toLocaleString()
                }}<span class="ml-0.5 text-[11px] font-normal text-[var(--text-muted)]">ml</span>
              </span>
              <span class="mt-0.5 text-[10px] font-semibold tracking-[0.3px] text-[var(--text-muted)]">
                饮水 · {{ Math.round(waterPercent * 100) }}%
              </span>
            </div>
          </button>

          <!-- 钩织 -->
          <button
            type="button"
            class="press-spring flex flex-col items-center justify-between rounded-[16px] bg-surface-container-low p-3 text-center"
            @click="router.push(activeProject ? `/collection/${activeProject.id}` : '/collection?kind=crochet')"
          >
            <div
              class="relative my-1 flex h-14 w-14 flex-col items-center justify-center rounded-full bg-secondary-container/60 text-primary"
            >
              <span class="material-symbols-outlined text-[20px]">gesture</span>
            </div>
            <div class="mt-1 flex flex-col items-center">
              <span class="line-clamp-1 text-[17px] font-semibold text-on-surface">
                {{ activeProject ? statusLabels[activeProject.status] || '进行中' : '暂无' }}
              </span>
              <span class="mt-0.5 text-[10px] font-semibold tracking-[0.3px] text-[var(--text-muted)]">
                钩织沉浸
              </span>
            </div>
          </button>

          <!-- 待办 -->
          <button
            type="button"
            class="press-spring flex flex-col items-center justify-between rounded-[16px] bg-surface-container-low p-3 text-center"
            @click="router.push('/todo')"
          >
            <div class="relative my-1 flex h-14 w-14 items-center justify-center">
              <svg class="h-14 w-14 -rotate-90" viewBox="0 0 48 48" aria-hidden="true">
                <circle
                  class="text-outline-variant/30"
                  cx="24"
                  cy="24"
                  r="20"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="4"
                />
                <circle
                  class="text-primary transition-all duration-700"
                  cx="24"
                  cy="24"
                  r="20"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="4"
                  stroke-linecap="round"
                  :stroke-dasharray="todoCirc"
                  :stroke-dashoffset="todoRingOffset"
                />
              </svg>
              <span
                class="absolute inset-0 flex items-center justify-center text-[15px] font-semibold tabular-nums text-primary"
              >
                {{ todayTodos.length }}
              </span>
            </div>
            <div class="mt-1 flex flex-col items-center">
              <span class="text-[17px] font-semibold tabular-nums text-on-surface">
                {{ pendingAll
                }}<span class="ml-0.5 text-[11px] font-normal text-[var(--text-muted)]">项</span>
              </span>
              <span class="mt-0.5 text-[10px] font-semibold tracking-[0.3px] text-[var(--text-muted)]">
                待办便签
              </span>
            </div>
          </button>
        </div>
      </section>

      <!-- 进行中钩织（无 rounds 字段，不渲染 +1 圈） -->
      <section
        v-if="activeProject"
        class="relative rounded-[22px] bg-white p-5 shadow-sm"
      >
        <div class="mb-3.5 flex items-center justify-between">
          <div class="flex min-w-0 items-center gap-2">
            <span
              class="shrink-0 rounded-full bg-secondary-container px-2 py-0.5 text-[10px] font-semibold tracking-wide text-on-secondary-container"
            >
              {{ statusLabels[activeProject.status] ?? '进行中' }}
            </span>
            <h3 class="truncate text-[17px] font-semibold tracking-[-0.4px] text-on-surface">
              {{ activeProject.name }}
            </h3>
          </div>
          <button
            type="button"
            class="p-1 text-[var(--text-muted)] transition-colors hover:text-primary"
            aria-label="作品详情"
            @click="router.push(`/collection/${activeProject.id}`)"
          >
            <span class="material-symbols-outlined text-[20px]">menu_book</span>
          </button>
        </div>

        <button
          type="button"
          class="press-spring flex w-full items-center gap-3.5 text-left"
          @click="router.push(`/collection/${activeProject.id}`)"
        >
          <div
            class="relative h-20 w-20 shrink-0 overflow-hidden rounded-[14px] bg-surface-container"
          >
            <img
              v-if="activeProject.cover_url"
              :src="activeProject.cover_url"
              :alt="activeProject.name"
              class="h-full w-full object-cover"
            />
            <span
              v-else
              class="material-symbols-outlined flex h-full w-full items-center justify-center text-[28px] text-primary/40"
            >gesture</span>
          </div>
          <div class="flex min-w-0 flex-1 flex-col justify-center gap-1.5">
            <div class="flex items-baseline gap-1.5">
              <span class="text-[12px] font-medium text-[var(--text-muted)]">当前作品</span>
              <span class="font-display text-[20px] font-semibold tracking-tight text-primary">
                继续编织
              </span>
            </div>
            <div class="flex items-center gap-1.5 text-[var(--text-muted)]">
              <span class="material-symbols-outlined text-[14px] text-tertiary">info</span>
              <span class="truncate text-[12px] font-medium">点按打开作品详情与进度</span>
            </div>
          </div>
          <span class="material-symbols-outlined shrink-0 text-[22px] text-outline-variant"
            >chevron_right</span
          >
        </button>
      </section>

      <section
        v-else-if="!loading"
        class="rounded-[22px] bg-white p-5 shadow-sm"
      >
        <button
          type="button"
          class="press-spring flex w-full items-center justify-between text-left"
          @click="router.push('/collection?kind=crochet')"
        >
          <div>
            <h3 class="text-[17px] font-semibold tracking-[-0.4px] text-on-surface">进行中</h3>
            <p class="mt-1 text-[13px] text-[var(--text-muted)]">还没有进行中的钩织作品</p>
          </div>
          <span class="material-symbols-outlined text-outline-variant">chevron_right</span>
        </button>
      </section>

      <!-- 待办便签 -->
      <section class="rounded-[22px] bg-white p-5 shadow-sm">
        <div class="mb-3.5 flex items-center justify-between">
          <div class="flex items-center gap-2">
            <h3 class="text-[17px] font-semibold tracking-[-0.4px] text-on-surface">待办便签</h3>
            <span
              v-if="pendingAll"
              class="flex h-5 min-w-5 items-center justify-center rounded-full bg-surface-container-high px-1 text-[11px] font-semibold text-on-surface-variant"
            >
              {{ pendingAll }}
            </span>
          </div>
          <button
            type="button"
            class="flex items-center gap-0.5 text-[12px] font-medium text-[var(--text-muted)] transition-colors hover:text-primary"
            @click="router.push('/todo')"
          >
            <span>全部 {{ pendingAll }} 项</span>
            <span class="material-symbols-outlined text-[15px]">chevron_right</span>
          </button>
        </div>

        <div v-if="todayTodos.length" class="space-y-2.5">
          <button
            v-for="todo in todayTodos"
            :key="todo.id"
            type="button"
            class="press-spring flex w-full items-center justify-between rounded-[14px] bg-surface-container-low p-3 text-left transition-all"
            @click="onToggleTodo(todo.id)"
          >
            <div class="flex min-w-0 items-center gap-3">
              <span
                class="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-white text-transparent shadow-sm"
                aria-hidden="true"
              >
                <span class="material-symbols-outlined text-[16px]">check</span>
              </span>
              <div class="flex min-w-0 flex-col">
                <span class="truncate text-[15px] font-medium tracking-[-0.1px] text-on-surface">
                  {{ todo.title }}
                </span>
                <span
                  v-if="todo.due"
                  class="mt-0.5 text-[10px] font-semibold tracking-[0.3px] text-[var(--text-muted)]"
                >
                  {{ formatDue(todo.due) }}
                  <template v-if="todo.priority === 'high'"> · 优先</template>
                </span>
              </div>
            </div>
            <span class="material-symbols-outlined text-[18px] text-[var(--text-muted)]">
              {{ todo.priority === 'high' ? 'priority_high' : 'schedule' }}
            </span>
          </button>
        </div>
        <p v-else class="py-2 text-center text-[13px] text-[var(--text-muted)]">
          {{ loading ? '加载中…' : '今天没有待办' }}
        </p>
      </section>

      <!-- 轻食灵感 -->
      <section class="rounded-[22px] bg-white p-5 shadow-sm">
        <div class="mb-3.5 flex items-center justify-between">
          <div class="flex items-center gap-2">
            <h3 class="text-[17px] font-semibold tracking-[-0.4px] text-on-surface">轻食灵感</h3>
            <span
              class="rounded-full bg-[var(--warm-tint)] px-2 py-0.5 text-[11px] font-semibold text-primary"
            >今日推荐</span>
          </div>
          <button
            type="button"
            class="p-1 text-[var(--text-muted)] transition-colors hover:text-primary"
            aria-label="换一换"
            @click="shuffleInspiration"
          >
            <span class="material-symbols-outlined text-[18px]">sync</span>
          </button>
        </div>

        <div v-if="inspiration" class="flex flex-col gap-3">
          <button
            type="button"
            class="press-spring relative h-36 w-full overflow-hidden rounded-[16px] bg-surface-container"
            @click="router.push(`/collection/${inspiration.id}`)"
          >
            <img
              v-if="inspiration.cover_url"
              :src="inspiration.cover_url"
              :alt="inspiration.name"
              class="h-full w-full object-cover"
            />
            <div
              v-else
              class="flex h-full w-full items-center justify-center text-primary/30"
            >
              <span class="material-symbols-outlined text-[40px]">restaurant_menu</span>
            </div>
            <div
              v-if="inspirationTime"
              class="absolute left-2.5 top-2.5 flex items-center gap-1 rounded-full bg-white/78 px-2.5 py-1 shadow-sm backdrop-blur-md"
            >
              <span class="material-symbols-outlined text-[14px] text-primary">timer</span>
              <span class="text-[10px] font-medium text-on-surface">{{ inspirationTime }}</span>
            </div>
            <div
              v-if="inspirationPayload.category"
              class="absolute bottom-2.5 right-2.5 rounded-full bg-inverse-surface/80 px-2.5 py-1 text-[11px] text-inverse-on-surface backdrop-blur-md"
            >
              {{ inspirationPayload.category }}
            </div>
          </button>
          <div class="flex items-start justify-between pt-1">
            <button
              type="button"
              class="min-w-0 flex-1 text-left"
              @click="router.push(`/collection/${inspiration.id}`)"
            >
              <h4 class="font-display text-[20px] font-medium leading-7 text-on-surface">
                {{ inspiration.name }}
              </h4>
              <p
                v-if="inspiration.description"
                class="mt-1 line-clamp-2 text-[12px] font-medium text-[var(--text-muted)]"
              >
                {{ inspiration.description }}
              </p>
            </button>
            <button
              type="button"
              class="press-spring ml-2 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-surface-container-low text-primary"
              aria-label="查看菜谱"
              @click="router.push(`/collection/${inspiration.id}`)"
            >
              <span class="material-symbols-outlined text-[18px]">bookmark_border</span>
            </button>
          </div>
        </div>
        <button
          v-else
          type="button"
          class="press-spring flex w-full flex-col items-center gap-2 rounded-[16px] bg-surface-container-low py-8 text-[var(--text-muted)]"
          @click="router.push('/collection?kind=recipe')"
        >
          <span class="material-symbols-outlined text-[28px] text-primary/50">restaurant_menu</span>
          <span class="text-[13px]">去菜谱找点灵感</span>
        </button>
      </section>

      <!-- Quote footer -->
      <div
        class="flex items-center gap-3 rounded-[18px] bg-[color-mix(in_srgb,var(--warm-tint)_80%,transparent)] p-4 shadow-sm"
      >
        <div
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-secondary-container text-primary"
        >
          <span class="material-symbols-outlined text-[17px]">spa</span>
        </div>
        <p class="font-display text-[14px] italic leading-relaxed text-on-surface-variant">
          “把时光慢慢编织进日子里，针线起落处，心便有了安歇的地方。”
        </p>
      </div>
    </div>
  </div>
</template>
