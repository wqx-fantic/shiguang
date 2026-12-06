<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  KIND_LABELS,
  listCollections,
  type ApiCollection,
  type CollectionKind,
} from '../api/collections'
import { usePageAction } from '../composables/usePageChrome'
import { usePageRefresh } from '../composables/usePageRefresh'
import { relativeTime } from '../utils/date'
import { stripHashtags } from '../utils/text'

defineOptions({ name: 'InspirationView' })

const router = useRouter()

const items = ref<ApiCollection[]>([])
const loading = ref(false)
const searchDraft = ref('')
const kindFilter = ref<'all' | CollectionKind>('all')
const tagFilter = ref('')

const FILTERS: { id: 'all' | CollectionKind; label: string; icon: string }[] = [
  { id: 'all', label: '全部灵感', icon: 'all_inclusive' },
  { id: 'crochet', label: '钩织图解', icon: 'gesture' },
  { id: 'recipe', label: '慢煮菜谱', icon: 'restaurant_menu' },
  { id: 'note', label: '随笔拾遗', icon: 'menu_book' },
]

usePageAction(() => ({
  label: '存灵感',
  icon: 'add',
  onClick: () => router.push('/search'),
}))

async function load() {
  loading.value = true
  try {
    const res = await listCollections({ limit: 100 })
    items.value = res.items
  } catch (error) {
    console.error('[inspiration] load failed', error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})
usePageRefresh(load)

watch(kindFilter, () => {
  tagFilter.value = ''
})

const popularTags = computed(() => {
  const counts = new Map<string, number>()
  for (const item of items.value) {
    if (kindFilter.value !== 'all' && item.kind !== kindFilter.value) continue
    for (const tag of item.tags || []) {
      const t = tag.trim()
      if (!t) continue
      counts.set(t, (counts.get(t) ?? 0) + 1)
    }
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10)
    .map(([tag, count]) => ({ tag, count }))
})

const filtered = computed(() => {
  const q = searchDraft.value.trim().toLowerCase()
  return items.value.filter((item) => {
    if (kindFilter.value !== 'all' && item.kind !== kindFilter.value) return false
    if (tagFilter.value && !(item.tags || []).includes(tagFilter.value)) return false
    if (!q) return true
    const hay = [item.name, item.description, ...(item.tags || [])].join(' ').toLowerCase()
    return hay.includes(q)
  })
})

const spotlight = computed(() => {
  const list = filtered.value
  if (!list.length) return null
  return list.find((i) => i.cover_url) ?? list[0] ?? null
})

const feedItems = computed(() => {
  const spotId = spotlight.value?.id
  return filtered.value.filter((i) => i.id !== spotId)
})

const leftCol = computed(() => feedItems.value.filter((_, i) => i % 2 === 0))
const rightCol = computed(() => feedItems.value.filter((_, i) => i % 2 === 1))

function kindIcon(kind: string) {
  if (kind === 'crochet') return 'gesture'
  if (kind === 'recipe') return 'restaurant_menu'
  return 'menu_book'
}

function kindBadge(item: ApiCollection) {
  return KIND_LABELS[item.kind] || item.kind
}

function metaLine(item: ApiCollection) {
  const parts: string[] = []
  if (item.kind === 'crochet') {
    const yarn = String(item.payload?.yarn_name || '')
    if (yarn) parts.push(yarn)
    if (item.status === 'in_progress') parts.push('进行中')
  }
  if (item.kind === 'recipe') {
    const mins = item.payload?.timeMinutes
    if (typeof mins === 'number') parts.push(`${mins} 分钟`)
    const diff = String(item.payload?.difficulty || '')
    if (diff) parts.push(diff)
  }
  if (item.source?.author) parts.push(`@${item.source.author}`)
  else parts.push(relativeTime(item.updated_at))
  return parts.join(' · ')
}

function goSearch(q?: string) {
  const query: Record<string, string> = {}
  const keyword = (q ?? searchDraft.value).trim()
  if (keyword) query.q = keyword
  if (kindFilter.value !== 'all') query.kind = kindFilter.value
  router.push({ path: '/search', query })
}

function openItem(id: string) {
  router.push(`/collection/${id}`)
}

function onSearchSubmit() {
  goSearch()
}
</script>

<template>
  <div class="insp mx-auto max-w-3xl px-4 pb-28">
    <!-- 标题区 -->
    <section class="mb-4 flex flex-col gap-1.5 pt-1">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-2">
          <span class="h-2 w-2 animate-pulse rounded-full bg-primary"></span>
          <span
            class="text-[10px] font-semibold uppercase tracking-[0.18em] text-secondary"
          >Daily Inspiration</span>
        </div>
        <button
          type="button"
          class="flex items-center gap-1 rounded-full bg-[var(--warm-tint,#F8FAF1)] px-2.5 py-1 text-[10px] font-semibold text-primary shadow-sm"
          @click="router.push('/collection')"
        >
          <span class="material-symbols-outlined text-[14px]">bookmarks</span>
          我的收藏 · {{ items.length }}
        </button>
      </div>
      <h2 class="font-display text-[30px] font-semibold leading-[38px] tracking-tight text-primary">
        灵感流 · 探索与拾遗
      </h2>
      <p class="text-[15px] leading-6 text-[var(--text-muted)]">
        收集生活缝隙里的微光 · 钩织图解 · 减脂私房 · 随笔心绪
      </p>
    </section>

    <!-- 搜索胶囊 -->
    <form class="relative mb-4" @submit.prevent="onSearchSubmit">
      <div
        class="flex h-12 items-center gap-2.5 rounded-full bg-white/80 px-4 shadow-[0_6px_24px_rgba(28,29,27,0.06)] backdrop-blur-xl"
      >
        <span class="material-symbols-outlined text-[20px] text-primary">search</span>
        <input
          v-model="searchDraft"
          type="search"
          class="w-full bg-transparent text-[15px] text-on-surface outline-none placeholder:text-[var(--text-muted)]"
          placeholder="搜索手作图解、健康菜谱、晨光随笔..."
          enterkeyhint="search"
        />
        <button
          type="button"
          class="flex h-7 w-7 items-center justify-center rounded-full text-[var(--text-muted)] active:scale-95"
          aria-label="去发现"
          @click="goSearch()"
        >
          <span class="material-symbols-outlined text-[18px]">travel_explore</span>
        </button>
      </div>
    </form>

    <!-- Kind 筛选 -->
    <div class="no-scrollbar -mx-4 mb-3 flex gap-2 overflow-x-auto px-4 pb-1">
      <button
        v-for="f in FILTERS"
        :key="f.id"
        type="button"
        class="flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[13px] font-semibold transition-transform active:scale-95"
        :class="
          kindFilter === f.id
            ? 'bg-primary text-on-primary shadow-sm'
            : 'bg-white/80 text-on-surface shadow-sm backdrop-blur-xl'
        "
        @click="kindFilter = f.id"
      >
        <span class="material-symbols-outlined text-[15px]">{{ f.icon }}</span>
        <span>{{ f.label }}</span>
      </button>
    </div>

    <!-- 用户标签筛选 -->
    <div
      v-if="popularTags.length"
      class="no-scrollbar -mx-4 mb-5 flex gap-2 overflow-x-auto px-4"
    >
      <button
        type="button"
        class="shrink-0 rounded-full px-3 py-1 text-[12px] font-semibold"
        :class="
          !tagFilter
            ? 'bg-secondary-container text-on-secondary-container'
            : 'bg-surface-container text-on-surface-variant'
        "
        @click="tagFilter = ''"
      >
        全部标签
      </button>
      <button
        v-for="t in popularTags"
        :key="t.tag"
        type="button"
        class="shrink-0 rounded-full px-3 py-1 text-[12px] font-semibold"
        :class="
          tagFilter === t.tag
            ? 'bg-secondary-container text-on-secondary-container'
            : 'bg-surface-container text-on-surface-variant'
        "
        @click="tagFilter = tagFilter === t.tag ? '' : t.tag"
      >
        #{{ t.tag }}
      </button>
    </div>

    <div v-if="loading" class="py-16 text-center text-sm text-[var(--text-muted)]">加载中…</div>

    <template v-else>
      <!-- Spotlight -->
      <section v-if="spotlight" class="mb-6">
        <button
          type="button"
          class="group relative w-full overflow-hidden rounded-3xl bg-surface-card text-left shadow-[0_8px_32px_rgba(28,29,27,0.06)]"
          @click="openItem(spotlight.id)"
        >
          <div class="relative aspect-[4/5] w-full overflow-hidden bg-surface-container">
            <img
              v-if="spotlight.cover_url"
              :src="spotlight.cover_url"
              :alt="spotlight.name"
              class="h-full w-full object-cover transition-transform duration-700 group-hover:scale-[1.02]"
            />
            <div
              v-else
              class="flex h-full w-full items-center justify-center bg-secondary-container/40 text-primary/40"
            >
              <span class="material-symbols-outlined text-[56px]">{{
                kindIcon(spotlight.kind)
              }}</span>
            </div>
            <div
              class="absolute inset-0 bg-gradient-to-t from-black/75 via-black/20 to-transparent"
            ></div>
            <div
              class="absolute left-3.5 top-3.5 flex items-center gap-1.5 rounded-full bg-white/90 px-3 py-1 shadow-sm backdrop-blur-xl"
            >
              <span class="h-1.5 w-1.5 animate-ping rounded-full bg-primary"></span>
              <span class="text-[10px] font-semibold tracking-wider text-primary"
              >今日拾光 · {{ kindBadge(spotlight) }}</span>
            </div>
            <div class="absolute inset-x-0 bottom-0 flex flex-col gap-2 p-4 pt-10">
              <div class="flex flex-wrap items-center gap-2">
                <span
                  class="rounded-full bg-secondary-container px-2 py-0.5 text-[10px] font-semibold text-on-secondary-container"
                >{{ kindBadge(spotlight) }}</span>
                <span
                  v-for="tag in (spotlight.tags || []).slice(0, 2)"
                  :key="tag"
                  class="text-[10px] text-white/85"
                >#{{ tag }}</span>
              </div>
              <h3
                class="font-display text-[22px] font-medium leading-snug tracking-tight text-white drop-shadow-sm"
              >
                {{ spotlight.name }}
              </h3>
              <p class="line-clamp-2 text-[12px] text-white/85">
                {{ stripHashtags(spotlight.description) || metaLine(spotlight) }}
              </p>
              <div
                class="mt-1 flex h-11 items-center justify-center gap-2 rounded-full bg-white/95 text-[13px] font-semibold text-primary shadow-md backdrop-blur-xl"
              >
                <span class="material-symbols-outlined text-[18px]">auto_fix_high</span>
                打开收藏详情
              </div>
            </div>
          </div>
        </button>
      </section>

      <!-- 瀑布流标题 -->
      <div class="mb-3.5 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <span class="font-display text-[20px] font-medium text-primary">灵感微澜</span>
          <span
            class="rounded-full bg-[var(--warm-tint,#F8FAF1)] px-2 py-0.5 text-[10px] font-semibold text-secondary"
          >{{ filtered.length }} 条</span>
        </div>
        <button
          type="button"
          class="flex items-center gap-0.5 text-[10px] text-[var(--text-muted)]"
          @click="goSearch()"
        >
          <span>去发现更多</span>
          <span class="material-symbols-outlined text-[15px]">arrow_forward</span>
        </button>
      </div>

      <!-- 空态 -->
      <div
        v-if="!filtered.length"
        class="rounded-3xl bg-white/80 p-8 text-center shadow-sm backdrop-blur"
      >
        <span class="material-symbols-outlined text-[36px] text-primary/40">lightbulb</span>
        <p class="mt-3 text-[15px] font-medium text-on-surface">还没有可展示的灵感</p>
        <p class="mt-1 text-[13px] text-[var(--text-muted)]">
          去小红书搜一条，收藏时打上你自己的标签。
        </p>
        <button
          type="button"
          class="mt-4 rounded-full bg-primary px-5 py-2.5 text-sm font-semibold text-on-primary"
          @click="goSearch()"
        >
          去发现
        </button>
      </div>

      <!-- 双列瀑布流 -->
      <div v-else class="grid grid-cols-2 items-start gap-3.5">
        <div class="flex flex-col gap-3.5">
          <article
            v-for="item in leftCol"
            :key="item.id"
            class="overflow-hidden rounded-2xl bg-surface-card shadow-[0_4px_20px_rgba(28,29,27,0.04)] transition-transform active:scale-[0.98]"
            role="button"
            tabindex="0"
            @click="openItem(item.id)"
            @keydown.enter="openItem(item.id)"
          >
            <div class="relative aspect-[3/4] overflow-hidden bg-surface-container">
              <img
                v-if="item.cover_url"
                :src="item.cover_url"
                :alt="item.name"
                class="h-full w-full object-cover"
              />
              <div
                v-else
                class="flex h-full w-full items-center justify-center text-primary/35"
              >
                <span class="material-symbols-outlined text-[36px]">{{
                  kindIcon(item.kind)
                }}</span>
              </div>
              <div
                class="absolute left-2 top-2 rounded-full bg-white/90 px-2 py-0.5 text-[10px] font-semibold text-primary backdrop-blur-md"
              >
                {{ kindBadge(item) }}
              </div>
            </div>
            <div class="flex flex-col gap-1.5 p-3">
              <h4 class="line-clamp-2 font-display text-[16px] font-medium leading-snug text-on-surface">
                {{ item.name }}
              </h4>
              <p
                v-if="item.description"
                class="line-clamp-2 text-[12px] text-[var(--text-muted)]"
              >
                {{ stripHashtags(item.description) }}
              </p>
              <div class="mt-0.5 flex flex-wrap gap-1">
                <span
                  v-for="tag in (item.tags || []).slice(0, 2)"
                  :key="tag"
                  class="rounded bg-surface-container px-1.5 py-0.5 text-[10px] text-on-surface-variant"
                >#{{ tag }}</span>
              </div>
              <p class="pt-0.5 text-[10px] text-[var(--text-muted)]">{{ metaLine(item) }}</p>
            </div>
          </article>
        </div>

        <div class="flex flex-col gap-3.5">
          <article
            v-for="item in rightCol"
            :key="item.id"
            class="overflow-hidden rounded-2xl bg-surface-card shadow-[0_4px_20px_rgba(28,29,27,0.04)] transition-transform active:scale-[0.98]"
            role="button"
            tabindex="0"
            @click="openItem(item.id)"
            @keydown.enter="openItem(item.id)"
          >
            <div class="relative aspect-[4/5] overflow-hidden bg-surface-container">
              <img
                v-if="item.cover_url"
                :src="item.cover_url"
                :alt="item.name"
                class="h-full w-full object-cover"
              />
              <div
                v-else
                class="flex h-full w-full items-center justify-center text-primary/35"
              >
                <span class="material-symbols-outlined text-[36px]">{{
                  kindIcon(item.kind)
                }}</span>
              </div>
              <div
                class="absolute left-2 top-2 rounded-full bg-white/90 px-2 py-0.5 text-[10px] font-semibold text-primary backdrop-blur-md"
              >
                {{ kindBadge(item) }}
              </div>
            </div>
            <div class="flex flex-col gap-1.5 p-3">
              <h4 class="line-clamp-2 font-display text-[16px] font-medium leading-snug text-on-surface">
                {{ item.name }}
              </h4>
              <p
                v-if="item.description"
                class="line-clamp-2 text-[12px] text-[var(--text-muted)]"
              >
                {{ stripHashtags(item.description) }}
              </p>
              <div class="mt-0.5 flex flex-wrap gap-1">
                <span
                  v-for="tag in (item.tags || []).slice(0, 2)"
                  :key="tag"
                  class="rounded bg-surface-container px-1.5 py-0.5 text-[10px] text-on-surface-variant"
                >#{{ tag }}</span>
              </div>
              <p class="pt-0.5 text-[10px] text-[var(--text-muted)]">{{ metaLine(item) }}</p>
            </div>
          </article>

          <!-- 心流短句 -->
          <div
            class="rounded-2xl bg-white/70 p-3 shadow-sm backdrop-blur-md"
          >
            <div class="flex items-center gap-1.5 text-secondary">
              <span class="material-symbols-outlined text-[15px]">spa</span>
              <span class="text-[10px] font-semibold uppercase tracking-wider">每日心流</span>
            </div>
            <p class="mt-2 font-display text-[14px] italic leading-snug text-on-surface">
              “手握钩针的每一次回环，都是与急躁世界达成的温和协议。”
            </p>
            <span class="mt-2 block self-end text-right text-[10px] text-[var(--text-muted)]"
            >— 拾光记手札</span>
          </div>
        </div>
      </div>

      <div
        v-if="filtered.length"
        class="flex flex-col items-center justify-center gap-2 py-8 opacity-60"
      >
        <div class="flex items-center gap-2 text-[var(--text-muted)]">
          <span class="h-px w-8 bg-[rgba(232,232,236,0.8)]"></span>
          <span class="material-symbols-outlined text-[16px]">spa</span>
          <span class="h-px w-8 bg-[rgba(232,232,236,0.8)]"></span>
        </div>
        <span class="text-[10px] uppercase tracking-widest text-[var(--text-muted)]"
        >继续向外发现，或整理你的收藏标签</span>
      </div>
    </template>

    <!-- FAB -->
    <div class="pointer-events-none fixed bottom-24 right-4 z-40">
      <button
        type="button"
        class="pointer-events-auto flex h-12 items-center gap-2 rounded-full bg-primary px-4 text-on-primary shadow-[0_8px_24px_rgba(44,70,53,0.35)] active:scale-95"
        @click="goSearch()"
      >
        <span
          class="flex h-6 w-6 items-center justify-center rounded-full bg-white/20"
        >
          <span class="material-symbols-outlined text-[18px]">add</span>
        </span>
        <span class="text-[13px] font-semibold tracking-wide">存灵感</span>
      </button>
    </div>
  </div>
</template>
