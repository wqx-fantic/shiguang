<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ImageViewer from '../components/ImageViewer.vue'
import EmptyState from '../components/EmptyState.vue'
import XhsNotePreviewPanel from '../components/XhsNotePreviewPanel.vue'
import { useSearchHistory } from '../composables/useSearchHistory'
import { useSwipeBack } from '../composables/useSwipeBack'
import {
  KIND_LABELS,
  listCollections,
  type ApiCollection,
} from '../api/collections'
import type { CrochetStatus } from '../types'
import {
  favoriteXhs,
  previewXhs,
  searchXhs,
  type FavoriteKind,
  type XhsNotePreview,
  type XhsSearchItem,
} from '../api/xhs'
import { relativeTime } from '../utils/date'
import { stripHashtags } from '../utils/text'

/**
 * 统一搜索页：本地收藏 + 小红书灵感；收藏时写入统一收藏库。
 */

defineOptions({ name: 'ModuleSearchView' })

const route = useRoute()
const router = useRouter()

const favoriteKind = ref<FavoriteKind>(
  route.query.kind === 'recipe' || route.query.kind === 'crochet' || route.query.kind === 'note'
    ? (route.query.kind as FavoriteKind)
    : 'note',
)

const currentMeta = computed(() => ({
  placeholder: '✨',
  hint: '搜索手作图解、私房菜谱、生活笔记...',
}))

const statusLabels: Record<string, string> = {
  draft: '草稿',
  in_progress: '进行中',
  completed: '已完结',
  archived: '归档',
  saved: '已收藏',
}

// ---- 本地收藏 ----
const collections = ref<ApiCollection[]>([])
const localLoading = ref(false)
const localChip = ref<string>('all')

const localItems = computed(() => {
  if (favoriteKind.value === 'note') return collections.value
  return collections.value.filter((c) => c.kind === favoriteKind.value)
})

function localSearchText(item: ApiCollection): string {
  return [item.name, item.description, ...(item.tags ?? []), String(item.payload?.yarn_name || '')]
    .filter(Boolean)
    .join(' ')
}

async function loadLocal() {
  localLoading.value = true
  try {
    const res = await listCollections({ limit: 100 })
    collections.value = res.items
  } catch (error) {
    console.error('[search] load collections failed', error)
  } finally {
    localLoading.value = false
  }
}

function refreshLocal() {
  void loadLocal()
}

function openLocal(item: unknown) {
  const id = (item as { id: string }).id
  router.push(`/collection/${id}`)
}

// ---- 搜索态 ----
const keyword = ref('')
const searchInput = ref<HTMLInputElement | null>(null)
const activeTab = ref<'local' | 'xhs'>('local')
const sortType = ref('general')
const results = ref<XhsSearchItem[]>([])
const loading = ref(false)
const loadingMore = ref(false)
const error = ref('')
const page = ref(1)
const hasMore = ref(false)
const searchId = ref<string | null>(null)
let searchTimer: ReturnType<typeof setTimeout> | null = null

// ---- 预览态 ----
const preview = ref<XhsNotePreview | null>(null)
const previewLoading = ref(false)
const selectedImages = ref<number[]>([])

// ---- 历史搜索词（与列表页玻璃蒙版共享，localStorage 持久化）----
const { history, record: recordHistory, clear: clearHistory } = useSearchHistory()

// ---- 反馈 ----
const toast = ref('')
let toastTimer: ReturnType<typeof setTimeout> | null = null
const busy = ref(false)

function showToast(message: string) {
  toast.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => (toast.value = ''), 2200)
}

/** 收藏 Tab：本地过滤（客户端即时） */
const filteredLocal = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  let items = localItems.value
  if (kw) {
    items = items.filter((item) => localSearchText(item).toLowerCase().includes(kw))
  }
  if (favoriteKind.value === 'crochet' && localChip.value !== 'all') {
    items = items.filter((item) => item.status === localChip.value)
  }
  return items
})

const localChips = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  const base = !kw
    ? localItems.value
    : localItems.value.filter((item) => localSearchText(item).toLowerCase().includes(kw))

  if (favoriteKind.value === 'crochet') {
    const statuses: CrochetStatus[] = ['draft', 'in_progress', 'completed', 'archived']
    const counts = new Map<string, number>()
    for (const item of base) {
      const st = item.status || 'saved'
      counts.set(st, (counts.get(st) ?? 0) + 1)
    }
    return [
      { id: 'all', label: '全部', count: base.length, icon: '' },
      ...statuses
        .filter((st) => (counts.get(st) ?? 0) > 0)
        .map((st) => ({
          id: st,
          label: statusLabels[st],
          count: counts.get(st) ?? 0,
          icon: st === 'in_progress' ? 'timelapse' : st === 'completed' ? 'check_circle' : 'draw',
        })),
    ]
  }
  return [
    {
      id: 'all',
      label: '全部',
      count: base.length,
      icon: 'bookmarks',
    },
  ]
})

/** 无圈数模型：用状态映射视觉进度，不伪造圈数 */
function statusProgress(status: string): number {
  switch (status) {
    case 'draft':
      return 15
    case 'in_progress':
      return 55
    case 'completed':
    case 'archived':
      return 100
    default:
      return 30
  }
}

function recipeCategory(item: ApiCollection): string {
  return String(item.payload?.category || '').trim()
}

// ---- 搜索 ----

function onInput() {
  if (activeTab.value === 'local') return
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    page.value = 1
    runSearch()
  }, 400)
}

function switchTab(tab: 'local' | 'xhs') {
  if (activeTab.value === tab) return
  activeTab.value = tab
  if (tab === 'xhs' && keyword.value.trim() && !results.value.length && !loading.value) {
    // 切到小红书 Tab 时才触发搜索（懒加载，节省消耗）
    page.value = 1
    runSearch()
  }
}

function clearKeyword() {
  keyword.value = ''
  activeTab.value = 'local'
  results.value = []
  hasMore.value = false
  searchId.value = null
}

function pickHistory(word: string) {
  keyword.value = word
  activeTab.value = 'xhs'
  page.value = 1
  runSearch()
}

function changeSort(next: string) {
  if (sortType.value === next) return
  sortType.value = next
  page.value = 1
  runSearch()
}

const SORT_OPTIONS: { id: string; label: string }[] = [
  { id: 'general', label: '综合' },
  { id: 'time_descending', label: '最新' },
  { id: 'popularity_descending', label: '最多点赞' },
  { id: 'collect_descending', label: '最多收藏' },
]

async function runSearch() {
  const kw = keyword.value.trim()
  if (!kw) {
    results.value = []
    hasMore.value = false
    return
  }
  loading.value = true
  error.value = ''
  try {
    const data = await searchXhs({
      keyword: kw,
      page: page.value,
      sort_type: sortType.value,
      search_id: searchId.value,
    })
    results.value = page.value === 1 ? data.items : [...results.value, ...data.items]
    hasMore.value = data.has_more
    searchId.value = data.search_id
    if (page.value === 1) recordHistory(kw)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '搜索失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (!hasMore.value || loadingMore.value) return
  loadingMore.value = true
  page.value += 1
  try {
    const data = await searchXhs({
      keyword: keyword.value.trim(),
      page: page.value,
      sort_type: sortType.value,
      search_id: searchId.value,
    })
    results.value = [...results.value, ...data.items]
    hasMore.value = data.has_more
    searchId.value = data.search_id
  } catch {
    page.value -= 1
  } finally {
    loadingMore.value = false
  }
}

// ---- 预览 ----

async function openPreview(noteId: string) {
  previewLoading.value = true
  preview.value = null
  selectedImages.value = []
  try {
    const note = await previewXhs(noteId)
    preview.value = note
    selectedImages.value = note.images.map((_, i) => i)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '预览失败，请稍后重试'
  } finally {
    previewLoading.value = false
  }
}

function backToList() {
  preview.value = null
  error.value = ''
}

function toggleImage(index: number) {
  const idx = selectedImages.value.indexOf(index)
  if (idx >= 0) selectedImages.value.splice(idx, 1)
  else selectedImages.value.push(index)
}

function selectAllImages() {
  if (!preview.value) return
  selectedImages.value = preview.value.images.map((_, i) => i)
}

// ---- 图片放大 ----
const viewerOpen = ref(false)
const viewerIndex = ref(0)

function openViewer(index: number) {
  viewerIndex.value = index
  viewerOpen.value = true
}

const existingUserTags = computed(() => {
  const seen = new Set<string>()
  const out: string[] = []
  for (const item of collections.value) {
    for (const tag of item.tags || []) {
      const t = tag.trim()
      if (!t || seen.has(t)) continue
      seen.add(t)
      out.push(t)
    }
  }
  return out.slice(0, 24)
})

async function favoriteCurrent(tags: string[] = []) {
  if (!preview.value || busy.value) return
  busy.value = true
  try {
    const res = await favoriteXhs(
      favoriteKind.value,
      [
        {
          note_id: preview.value.note_id,
          image_indices: selectedImages.value.length
            ? [...selectedImages.value].sort((a, b) => a - b)
            : undefined,
        },
      ],
      tags,
    )
    const r = res.results[0]
    const tagHint = tags.length ? ` · ${tags.length} 个标签` : ''
    showToast(r.created ? `已收藏 ✓${tagHint}` : '已在收藏中')
    // 刷新本地收藏并切回「收藏」Tab，让用户立刻看到结果
    refreshLocal()
    preview.value = null
    selectedImages.value = []
    activeTab.value = 'local'
  } catch (e) {
    showToast(e instanceof Error ? e.message : '收藏失败，请稍后重试')
  } finally {
    busy.value = false
  }
}

function formatCount(value: number | null): string {
  if (value == null) return ''
  if (value >= 10000) return `${(value / 10000).toFixed(1)}w`
  if (value >= 1000) return `${(value / 1000).toFixed(1)}k`
  return String(value)
}

function goBack() {
  if (window.history.length > 1) router.back()
  else router.replace('/collection')
}

/** iOS 式左缘右滑返回 */
const { style: swipeStyle, handlers: swipeHandlers } = useSwipeBack(goBack)

onMounted(() => {
  const q = typeof route.query.q === 'string' ? route.query.q.trim() : ''
  if (q) {
    keyword.value = q
    activeTab.value = 'xhs'
    page.value = 1
    void runSearch()
  }
  void loadLocal()
  void nextTick(() => searchInput.value?.focus())
})
</script>

<template>
  <div class="search-page bg-surface" :style="swipeStyle" v-on="swipeHandlers">
    <!-- 顶部：返回 + Deep Search 标题（Liquid Glass） -->
    <header
      class="sticky top-0 z-30 border-b border-[rgba(232,232,236,0.5)] bg-[rgba(255,255,255,0.78)] pt-[max(8px,var(--safe-top))] backdrop-blur-[28px] backdrop-saturate-[190%]"
    >
      <div class="flex h-14 items-center justify-between px-4">
        <button
          type="button"
          aria-label="返回"
          class="flex min-h-[44px] min-w-[44px] items-center justify-start text-on-surface transition-transform active:scale-[0.97]"
          @click="goBack"
        >
          <span class="material-symbols-outlined text-[24px]">arrow_back_ios_new</span>
        </button>
        <h1 class="truncate text-center text-[17px] font-semibold tracking-[-0.4px] text-on-surface">
          Deep Search
        </h1>
        <button
          type="button"
          class="flex min-h-[44px] min-w-[44px] items-center justify-end text-[15px] font-medium text-primary"
          @click="goBack"
        >
          取消
        </button>
      </div>
    </header>

    <div class="flex flex-col gap-3 px-4 pb-12 pt-2">
      <!-- 液态玻璃搜索条 -->
      <div
        class="flex w-full items-center gap-2 rounded-[22px] bg-white p-1 shadow-sm transition-shadow duration-300 focus-within:shadow-md"
      >
        <div
          class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[var(--warm-tint,#F8FAF1)] text-primary"
        >
          <span class="material-symbols-outlined text-[20px]">search</span>
        </div>
        <input
          ref="searchInput"
          v-model="keyword"
          class="min-w-0 flex-1 bg-transparent text-[15px] leading-[22px] tracking-[-0.1px] text-on-surface outline-none placeholder:text-[var(--text-muted,#6E716E)]"
          :placeholder="currentMeta.hint"
          @input="onInput"
        />
        <span
          v-if="loading && activeTab === 'xhs'"
          class="search-spinner h-4 w-4 shrink-0 rounded-full border-2 border-primary border-t-transparent"
          aria-label="搜索中"
        ></span>
        <button
          v-else-if="keyword"
          type="button"
          aria-label="清空输入"
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-[var(--text-muted,#6E716E)] transition-transform hover:text-on-surface active:scale-90"
          @click="clearKeyword"
        >
          <span class="material-symbols-outlined text-[18px]">cancel</span>
        </button>
        <div class="h-4 w-px shrink-0 bg-surface-container-high"></div>
        <button
          type="button"
          aria-label="语音搜索（暂未开通）"
          disabled
          class="flex h-9 w-9 shrink-0 cursor-not-allowed items-center justify-center rounded-full bg-secondary-fixed/40 text-primary opacity-45"
        >
          <span class="material-symbols-outlined text-[19px]">mic</span>
        </button>
      </div>

      <!-- 双模 Segment：本地拾光 | 小红书灵感 -->
      <div class="relative flex w-full select-none items-center rounded-full bg-surface-container p-1">
        <div
          class="pointer-events-none absolute bottom-1 top-1 w-[calc(50%-4px)] rounded-full bg-white shadow-sm transition-transform duration-300 ease-out"
          :class="activeTab === 'local' ? 'left-1 translate-x-0' : 'left-1 translate-x-full'"
        ></div>
        <button
          type="button"
          class="relative z-10 flex flex-1 items-center justify-center gap-1.5 py-1.5 text-center text-[13px] font-semibold transition-colors duration-200"
          :class="activeTab === 'local' ? 'text-on-surface' : 'text-[var(--text-muted,#6E716E)]'"
          @click="switchTab('local')"
        >
          <span
            class="material-symbols-outlined text-[16px]"
            :class="activeTab === 'local' ? 'text-primary' : ''"
            >shelves</span
          >
          <span>本地拾光</span>
          <span
            v-if="filteredLocal.length"
            class="rounded-full px-1.5 py-px text-[10px] font-semibold"
            :class="
              activeTab === 'local'
                ? 'bg-secondary-container text-on-secondary-container'
                : 'bg-surface-variant text-[var(--text-muted,#6E716E)]'
            "
            >{{ filteredLocal.length }}</span
          >
        </button>
        <button
          type="button"
          class="relative z-10 flex flex-1 items-center justify-center gap-1.5 py-1.5 text-center text-[13px] font-semibold transition-colors duration-200"
          :class="activeTab === 'xhs' ? 'text-on-surface' : 'text-[var(--text-muted,#6E716E)]'"
          @click="switchTab('xhs')"
        >
          <span class="material-symbols-outlined text-[16px]">explore</span>
          <span>小红书灵感</span>
          <span
            v-if="results.length"
            class="rounded-full bg-surface-variant px-1.5 py-px text-[10px] font-semibold text-[var(--text-muted,#6E716E)]"
            >{{ results.length > 99 ? '99+' : results.length }}</span
          >
        </button>
      </div>

      <!-- 模块二级筛选胶囊（本页仅 crochet|recipe，无记万物） -->
      <div
        v-if="activeTab === 'local' && localItems.length"
        class="scrollbar-none -mx-4 flex items-center gap-2 overflow-x-auto px-4 py-1"
      >
        <button
          v-for="chip in localChips"
          :key="chip.id"
          type="button"
          class="flex shrink-0 items-center gap-1 rounded-full px-3.5 py-1.5 text-[13px] font-semibold transition-transform active:scale-95"
          :class="
            localChip === chip.id
              ? 'bg-primary text-on-primary shadow-sm'
              : 'bg-white text-on-surface-variant'
          "
          @click="localChip = chip.id"
        >
          <span
            v-if="chip.icon && localChip !== chip.id"
            class="material-symbols-outlined text-[15px] text-primary"
            >{{ chip.icon }}</span
          >
          <span>{{ chip.label }}</span>
          <span
            class="text-[11px]"
            :class="localChip === chip.id ? 'opacity-80' : 'text-[var(--text-muted,#6E716E)]'"
            >{{ chip.count }}</span
          >
        </button>
      </div>

      <!-- 排序筛选（小红书 Tab） -->
      <div
        v-if="activeTab === 'xhs' && !preview"
        class="scrollbar-none -mx-1 flex gap-2 overflow-x-auto px-1"
      >
        <button
          v-for="opt in SORT_OPTIONS"
          :key="opt.id"
          type="button"
          class="shrink-0 rounded-full px-3.5 py-1.5 text-[13px] font-semibold transition-colors"
          :class="
            sortType === opt.id
              ? 'bg-primary text-on-primary shadow-sm'
              : 'bg-white text-on-surface-variant'
          "
          @click="changeSort(opt.id)"
        >
          {{ opt.label }}
        </button>
      </div>

      <!-- 最近检索足迹 -->
      <section v-if="!keyword && history.length" class="flex flex-col gap-1.5">
        <div class="flex items-center justify-between">
          <span
            class="text-[12px] font-medium uppercase tracking-wider text-[var(--text-muted,#6E716E)]"
            >最近检索足迹</span
          >
          <button
            type="button"
            class="flex items-center gap-0.5 text-[10px] font-semibold text-[var(--text-muted,#6E716E)] transition-opacity hover:text-error active:opacity-70"
            @click="clearHistory"
          >
            <span class="material-symbols-outlined text-[14px]">delete_sweep</span>
            <span>清空</span>
          </button>
        </div>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="(word, hi) in history"
            :key="word"
            type="button"
            class="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[12px] font-medium transition-transform active:scale-95"
            :class="
              hi === 0
                ? 'bg-[var(--warm-tint,#F8FAF1)] text-primary'
                : 'bg-surface-container-low text-on-surface-variant'
            "
            @click="pickHistory(word)"
          >
            <span class="material-symbols-outlined text-[13px]">history</span>
            <span>{{ word }}</span>
          </button>
        </div>
      </section>

      <!-- 本地拾光：stitch-cards -->
      <div v-if="activeTab === 'local'" class="flex flex-col gap-4">
        <div v-if="filteredLocal.length" class="flex items-center justify-between">
          <div class="flex items-center gap-2">
            <span class="h-3.5 w-1.5 rounded-full bg-primary"></span>
            <h2 class="font-display text-[20px] font-medium leading-7 text-on-surface">
              本地知识库检索匹配
            </h2>
          </div>
          <span class="text-[10px] font-semibold text-[var(--text-muted,#6E716E)]"
            >已索引 {{ filteredLocal.length }} 条记录</span
          >
        </div>

        <div v-if="filteredLocal.length" class="flex flex-col gap-3">
          <article
            v-for="item in filteredLocal"
            :key="item.id"
            class="stitch-card flex cursor-pointer flex-col gap-2 rounded-[22px] p-4 transition-transform active:scale-[0.99]"
            @click="openLocal(item)"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="flex min-w-0 items-center gap-2">
                <span
                  class="rounded-full bg-secondary-fixed px-2 py-0.5 text-[10px] font-semibold text-on-secondary-fixed"
                >{{ KIND_LABELS[item.kind] }}</span>
                <span class="text-[12px] font-medium text-[var(--text-muted,#6E716E)]">{{
                  relativeTime(item.updated_at) || '刚刚'
                }}</span>
              </div>
              <div v-if="item.kind === 'crochet'" class="flex items-center gap-1 text-primary">
                <span class="material-symbols-outlined text-[16px]">timelapse</span>
                <span class="text-[13px] font-semibold">{{
                  statusLabels[item.status || 'saved']
                }}</span>
              </div>
            </div>
            <div class="flex gap-4">
              <div
                class="h-24 w-24 shrink-0 overflow-hidden rounded-[14px] bg-surface-container-low shadow-sm"
              >
                <img
                  v-if="item.cover_url"
                  :src="item.cover_url"
                  :alt="item.name"
                  class="h-full w-full object-cover"
                />
                <span
                  v-else
                  class="flex h-full w-full items-center justify-center font-display text-2xl font-semibold text-on-surface"
                  >{{ item.name.slice(0, 1) }}</span
                >
              </div>
              <div class="flex min-w-0 flex-1 flex-col justify-between py-0.5">
                <div>
                  <h3 class="truncate font-display text-[20px] font-medium text-on-surface">
                    {{ item.name }}
                  </h3>
                  <p
                    v-if="item.description"
                    class="mt-1 line-clamp-2 text-[12px] font-medium text-on-surface-variant"
                  >
                    {{ stripHashtags(item.description) }}
                  </p>
                </div>
                <div class="mt-2 flex flex-wrap items-center gap-1.5">
                  <span
                    v-for="tag in (item.tags ?? []).slice(0, 3)"
                    :key="tag"
                    class="rounded-[6px] bg-surface-container px-2 py-0.5 text-[10px] font-semibold text-[var(--text-muted,#6E716E)]"
                    >{{ tag }}</span
                  >
                  <span
                    v-if="recipeCategory(item)"
                    class="rounded-[6px] bg-[var(--warm-tint,#F8FAF1)] px-2 py-0.5 text-[10px] font-semibold text-primary"
                    >{{ recipeCategory(item) }}</span
                  >
                </div>
              </div>
            </div>
            <div
              v-if="item.kind === 'crochet' && item.status"
              class="h-1.5 w-full overflow-hidden rounded-full bg-surface-container-low"
            >
              <div
                class="h-full rounded-full bg-primary transition-all duration-500"
                :style="{ width: `${statusProgress(item.status)}%` }"
              ></div>
            </div>
          </article>
        </div>

        <EmptyState
          v-else-if="!localItems.length && !localLoading"
          title="还没有收藏"
          message="切到「小红书灵感」搜一搜，收藏时可选分类与标签。"
        >
          <template #icon>
            <span class="material-symbols-outlined text-[26px]">bookmarks</span>
          </template>
        </EmptyState>
        <p
          v-else-if="!filteredLocal.length"
          class="pt-6 text-center text-sm text-on-surface-variant"
        >
          没有匹配「{{ keyword || localChip }}」的收藏，换个关键词试试
        </p>
      </div>

      <!-- 小红书灵感：搜索结果 / 预览 -->
      <div v-else class="flex flex-col gap-3">
        <!-- 预览态 -->
        <XhsNotePreviewPanel
          v-if="preview"
          :preview="preview"
          :module="favoriteKind"
          :selected-images="selectedImages"
          :busy="busy"
          :existing-tags="existingUserTags"
          @back="backToList"
          @favorite="favoriteCurrent"
          @update:module="(k) => (favoriteKind = k)"
          @toggle-image="toggleImage"
          @select-all="selectAllImages"
          @open-viewer="openViewer"
        />

        <!-- 列表态：灵感瀑布流 -->
        <div v-else>
          <div
            v-if="results.length || loading"
            class="mb-2 flex items-center justify-between"
          >
            <div class="flex items-center gap-2">
              <div
                class="flex h-6 w-6 items-center justify-center rounded-full bg-error-container text-on-error-container"
              >
                <span class="material-symbols-outlined text-[15px]">favorite</span>
              </div>
              <h2 class="font-display text-[20px] font-medium leading-7 text-on-surface">
                小红书灵感社区发现
              </h2>
            </div>
          </div>

          <div v-if="loading && !results.length" class="space-y-3">
            <div
              v-for="i in 4"
              :key="i"
              class="h-40 animate-pulse rounded-[20px] bg-surface-container-high"
            ></div>
          </div>

          <p
            v-else-if="error && !results.length"
            class="pt-6 text-center text-sm text-on-surface-variant"
          >
            {{ error }}
          </p>

          <p
            v-else-if="!keyword && !results.length"
            class="flex flex-col items-center gap-2 pt-10 text-on-surface-variant"
          >
            <span class="text-4xl">{{ currentMeta.placeholder }}</span>
            <span class="text-sm"
              >输入关键字，搜索小红书灵感</span
            >
          </p>

          <p
            v-else-if="keyword && !loading && !results.length && !error"
            class="pt-6 text-center text-sm text-on-surface-variant"
          >
            没有找到「{{ keyword }}」相关内容
          </p>

          <ul v-else class="grid grid-cols-2 gap-3">
            <li v-for="item in results" :key="item.note_id" class="list-none">
              <button
                type="button"
                class="stitch-card flex w-full flex-col overflow-hidden rounded-[20px] text-left shadow-sm transition-transform active:scale-[0.99]"
                @click="openPreview(item.note_id)"
              >
                <div class="relative aspect-[4/5] w-full bg-surface-container-low">
                  <img
                    v-if="item.cover_url"
                    :src="item.cover_url"
                    :alt="item.title"
                    loading="lazy"
                    class="h-full w-full object-cover"
                  />
                  <span
                    v-else
                    class="flex h-full w-full items-center justify-center text-4xl"
                    >{{ currentMeta.placeholder }}</span
                  >
                  <div
                    class="absolute left-2 top-2 flex items-center gap-1 rounded-full bg-[rgba(255,255,255,0.78)] px-2 py-0.5 text-[10px] font-semibold text-on-surface shadow-sm backdrop-blur-md"
                  >
                    <span class="h-1.5 w-1.5 rounded-full bg-primary"></span>
                    <span>热门灵感</span>
                  </div>
                  <span
                    class="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full bg-[rgba(255,255,255,0.78)] text-on-surface shadow-sm backdrop-blur-md"
                    aria-hidden="true"
                  >
                    <span class="material-symbols-outlined text-[16px]">bookmark_border</span>
                  </span>
                </div>
                <div class="flex flex-1 flex-col justify-between gap-2 p-2.5">
                  <h4
                    class="line-clamp-2 text-[13px] font-semibold leading-snug text-on-surface"
                  >
                    {{ stripHashtags(item.title) }}
                  </h4>
                  <div class="flex items-center justify-between pt-1">
                    <div class="flex min-w-0 items-center gap-1">
                      <div
                        class="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-secondary-fixed text-[9px] font-bold text-primary"
                      >
                        {{ (item.author_nickname || '?')[0] }}
                      </div>
                      <span
                        class="truncate text-[10px] font-semibold text-[var(--text-muted,#6E716E)]"
                        >{{ item.author_nickname || '小红书' }}</span
                      >
                    </div>
                    <span
                      v-if="item.like_count != null"
                      class="flex items-center gap-0.5 text-[10px] font-semibold text-[var(--text-muted,#6E716E)]"
                    >
                      <span class="material-symbols-outlined text-[12px] text-error">favorite</span>
                      {{ formatCount(item.like_count) }}
                    </span>
                  </div>
                </div>
              </button>
            </li>
          </ul>

          <button
            v-if="hasMore"
            class="mt-4 w-full rounded-full bg-surface-container py-2.5 text-sm text-on-surface-variant"
            :disabled="loadingMore"
            @click="loadMore"
          >
            {{ loadingMore ? '加载中…' : '加载更多' }}
          </button>
        </div>
      </div>
    </div>

    <!-- toast -->
    <Transition name="ms-toast">
      <div
        v-if="toast"
        class="fixed left-1/2 top-[12%] z-[130] -translate-x-1/2 rounded-full bg-inverse-surface px-4 py-2 text-sm text-on-inverse-surface shadow-lift"
      >
        {{ toast }}
      </div>
    </Transition>

    <ImageViewer
      :open="viewerOpen"
      :images="preview?.images ?? []"
      :start-index="viewerIndex"
      @update:open="viewerOpen = $event"
    />
  </div>
</template>

<style scoped>
.search-page {
  min-height: 100dvh;
}

.image-check {
  position: absolute;
  top: 8px;
  right: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 999px;
  border: 2px solid rgba(255, 255, 255, 0.9);
  background: rgba(0, 0, 0, 0.35);
  color: transparent;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.3);
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.image-check--on {
  background: var(--color-primary);
  color: #fff;
}

.search-spinner {
  animation: ms-spin 0.7s linear infinite;
}

@keyframes ms-spin {
  to {
    transform: rotate(360deg);
  }
}

.scrollbar-none {
  scrollbar-width: none;
}

.scrollbar-none::-webkit-scrollbar {
  display: none;
}

.ms-toast-enter-active,
.ms-toast-leave-active {
  transition:
    opacity 0.25s ease,
    transform 0.25s cubic-bezier(0.32, 0.72, 0, 1);
}

.ms-toast-enter-from,
.ms-toast-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(-8px);
}

@media (prefers-reduced-motion: reduce) {
  .search-spinner {
    animation-duration: 1.4s;
  }

  .ms-toast-enter-active,
  .ms-toast-leave-active {
    transition: none;
  }
}
</style>
