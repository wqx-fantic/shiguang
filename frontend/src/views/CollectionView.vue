<script setup lang="ts">
import { computed, onActivated, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ActionSheet from '../components/ActionSheet.vue'
import EmptyState from '../components/EmptyState.vue'
import PageTitle from '../components/PageTitle.vue'
import SegmentedControl from '../components/SegmentedControl.vue'
import { usePageAction } from '../composables/usePageChrome'
import { usePageRefresh } from '../composables/usePageRefresh'
import {
  KIND_LABELS,
  RECIPE_CATEGORIES,
  createCollection,
  listCollections,
  type ApiCollection,
  type CollectionKind,
} from '../api/collections'
import { relativeTime } from '../utils/date'

defineOptions({ name: 'CollectionView' })

const route = useRoute()
const router = useRouter()

const items = ref<ApiCollection[]>([])
const loading = ref(true)
const query = ref('')
const kindFilter = ref<string>('all')
const statusFilter = ref<string>('all')
const categoryFilter = ref<string>('all')
const tagFilter = ref<string>('')
const createOpen = ref(false)
const createName = ref('')
const createKind = ref<CollectionKind>('note')
const createTags = ref('')
const saving = ref(false)

const kindOptions = [
  { label: '全部', value: 'all' },
  { label: '钩织', value: 'crochet' },
  { label: '菜谱', value: 'recipe' },
  { label: '其它', value: 'note' },
]

usePageAction(() => ({
  label: '新建收藏',
  icon: 'add',
  onClick: () => {
    createOpen.value = true
  },
}))

function syncKindFromRoute() {
  const k = String(route.query.kind || '')
  if (k === 'crochet' || k === 'recipe' || k === 'note') kindFilter.value = k
  else kindFilter.value = 'all'
}

watch(
  () => route.query.kind,
  () => syncKindFromRoute(),
  { immediate: true },
)

watch(kindFilter, (v) => {
  const next = v === 'all' ? undefined : v
  const cur = route.query.kind ? String(route.query.kind) : undefined
  if (next === cur) return
  router.replace({
    path: '/collection',
    query: next ? { kind: next } : {},
  })
  statusFilter.value = 'all'
  categoryFilter.value = 'all'
  tagFilter.value = ''
})

const allTags = computed(() => {
  const counts = new Map<string, number>()
  for (const item of items.value) {
    for (const tag of item.tags || []) {
      const t = tag.trim()
      if (!t) continue
      counts.set(t, (counts.get(t) ?? 0) + 1)
    }
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([tag, count]) => ({ tag, count }))
})

const crochetStatusChips = [
  { id: 'all', label: '全部状态' },
  { id: 'in_progress', label: '进行中' },
  { id: 'completed', label: '已完结' },
  { id: 'draft', label: '草稿' },
  { id: 'archived', label: '归档' },
]

const recipeCategoryChips = computed(() => {
  const counts = new Map<string, number>()
  for (const item of items.value.filter((i) => i.kind === 'recipe')) {
    const cat = String(item.payload?.category || '').trim()
    if (cat) counts.set(cat, (counts.get(cat) ?? 0) + 1)
  }
  const known = RECIPE_CATEGORIES.filter((c) => counts.has(c))
  const extras = [...counts.keys()].filter(
    (c) => !RECIPE_CATEGORIES.includes(c as (typeof RECIPE_CATEGORIES)[number]),
  )
  return [
    { id: 'all', label: `全部分类 · ${items.value.filter((i) => i.kind === 'recipe').length}` },
    ...[...known, ...extras].map((c) => ({ id: c, label: c })),
  ]
})

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase()
  return items.value.filter((item) => {
    if (kindFilter.value !== 'all' && item.kind !== kindFilter.value) return false
    if (kindFilter.value === 'crochet' && statusFilter.value !== 'all') {
      if (item.status !== statusFilter.value) return false
    }
    if (kindFilter.value === 'recipe' && categoryFilter.value !== 'all') {
      if (String(item.payload?.category || '') !== categoryFilter.value) return false
    }
    if (tagFilter.value && !(item.tags || []).includes(tagFilter.value)) return false
    if (!q) return true
    const hay = [item.name, item.description, ...(item.tags || [])].join(' ').toLowerCase()
    return hay.includes(q)
  })
})

function kindBadge(item: ApiCollection) {
  return KIND_LABELS[item.kind] || item.kind
}

function metaLine(item: ApiCollection) {
  const parts: string[] = []
  if (item.kind === 'crochet') {
    if (item.status === 'in_progress') parts.push('进行中')
    else if (item.status === 'completed') parts.push('已完结')
    else if (item.status === 'draft') parts.push('草稿')
    const yarn = String(item.payload?.yarn_name || '')
    if (yarn) parts.push(yarn)
  } else if (item.kind === 'recipe') {
    const mins = item.payload?.timeMinutes
    if (mins) parts.push(`${mins} 分钟`)
    const diff = String(item.payload?.difficulty || '')
    if (diff) parts.push(diff)
    const cat = String(item.payload?.category || '')
    if (cat) parts.push(cat)
  }
  if (item.source?.author) parts.push(String(item.source.author))
  else parts.push(relativeTime(item.updated_at))
  return parts.join(' · ')
}

function openDetail(id: string) {
  router.push(`/collection/${id}`)
}

function goSearch() {
  router.push({
    path: '/search',
    query: kindFilter.value !== 'all' ? { kind: kindFilter.value } : {},
  })
}

async function refresh() {
  loading.value = true
  try {
    const res = await listCollections({ limit: 100 })
    items.value = res.items
  } catch (error) {
    console.error('[collection] refresh failed', error)
  } finally {
    loading.value = false
  }
}

async function onCreate() {
  const name = createName.value.trim()
  if (!name || saving.value) return
  saving.value = true
  try {
    const tags = createTags.value
      .split(/[,，\s]+/)
      .map((t) => t.trim())
      .filter(Boolean)
      .slice(0, 20)
    const created = await createCollection({
      name,
      kind: createKind.value,
      tags,
    })
    createOpen.value = false
    createName.value = ''
    createTags.value = ''
    createKind.value = 'note'
    await refresh()
    router.push(`/collection/${created.id}`)
  } catch (error) {
    console.error('[collection] create failed', error)
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  void refresh()
})
onActivated(() => {
  void refresh()
})
usePageRefresh(refresh)
</script>

<template>
  <div class="mx-auto max-w-3xl space-y-4 px-4 pb-12">
    <PageTitle title="收藏" eyebrow="Library" subtitle="钩织、菜谱与灵感收藏，都在这里。" />

    <button
      type="button"
      class="flex w-full items-center gap-2 rounded-2xl bg-surface-container-low px-3.5 py-3 text-left"
      @click="goSearch"
    >
      <span class="material-symbols-outlined text-[20px] text-outline">search</span>
      <span class="flex-1 truncate text-sm text-outline">搜索小红书或本地收藏…</span>
    </button>

    <SegmentedControl v-model="kindFilter" :options="kindOptions" block />

    <div class="relative">
      <span
        class="material-symbols-outlined pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[18px] text-outline"
      >filter_list</span>
      <input
        v-model="query"
        type="search"
        placeholder="筛选名称、描述或标签"
        class="w-full rounded-xl border-0 bg-surface-container-low py-2.5 pl-10 pr-3 text-sm text-on-surface outline-none ring-1 ring-black/5 focus:ring-primary/30"
      />
    </div>

    <!-- 钩织状态 -->
    <div
      v-if="kindFilter === 'crochet'"
      class="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1"
    >
      <button
        v-for="chip in crochetStatusChips"
        :key="chip.id"
        type="button"
        class="shrink-0 rounded-full px-3 py-1 text-[12px] font-semibold transition-colors"
        :class="
          statusFilter === chip.id
            ? 'bg-primary text-on-primary'
            : 'bg-surface-container text-on-surface-variant'
        "
        @click="statusFilter = chip.id"
      >
        {{ chip.label }}
      </button>
    </div>

    <!-- 菜谱分类 -->
    <div
      v-if="kindFilter === 'recipe'"
      class="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1"
    >
      <button
        v-for="chip in recipeCategoryChips"
        :key="chip.id"
        type="button"
        class="shrink-0 rounded-full px-3 py-1 text-[12px] font-semibold transition-colors"
        :class="
          categoryFilter === chip.id
            ? 'bg-primary text-on-primary'
            : 'bg-surface-container text-on-surface-variant'
        "
        @click="categoryFilter = chip.id"
      >
        {{ chip.label }}
      </button>
    </div>

    <!-- 全部时：热门标签 -->
    <div
      v-if="kindFilter === 'all' && allTags.length"
      class="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1"
    >
      <button
        type="button"
        class="shrink-0 rounded-full px-3 py-1 text-[12px] font-semibold transition-colors"
        :class="
          !tagFilter
            ? 'bg-primary text-on-primary'
            : 'bg-surface-container text-on-surface-variant'
        "
        @click="tagFilter = ''"
      >
        全部标签
      </button>
      <button
        v-for="t in allTags.slice(0, 12)"
        :key="t.tag"
        type="button"
        class="shrink-0 rounded-full px-3 py-1 text-[12px] font-semibold transition-colors"
        :class="
          tagFilter === t.tag
            ? 'bg-primary text-on-primary'
            : 'bg-surface-container text-on-surface-variant'
        "
        @click="tagFilter = tagFilter === t.tag ? '' : t.tag"
      >
        #{{ t.tag }}
      </button>
    </div>

    <p class="px-1 text-[12px] font-medium text-[var(--text-muted)]">
      {{ filtered.length }} 条
      <span v-if="kindFilter !== 'all'"> · {{ kindOptions.find((o) => o.value === kindFilter)?.label }}</span>
    </p>

    <div v-if="loading" class="py-10 text-center text-sm text-[var(--text-muted)]">加载中…</div>

    <EmptyState
      v-else-if="!filtered.length"
      title="还没有收藏"
      message="去灵感里搜索小红书，或手动新建一条。"
    >
      <template #icon>
        <span class="material-symbols-outlined text-[26px]">bookmarks</span>
      </template>
      <div class="mt-3 flex gap-2">
        <button
          type="button"
          class="rounded-full bg-primary px-4 py-2 text-sm font-medium text-on-primary"
          @click="goSearch"
        >
          去发现
        </button>
        <button
          type="button"
          class="rounded-full bg-secondary-container px-4 py-2 text-sm font-medium text-on-secondary-container"
          @click="createOpen = true"
        >
          手动新建
        </button>
      </div>
    </EmptyState>

    <div v-else class="grid gap-3">
      <button
        v-for="item in filtered"
        :key="item.id"
        type="button"
        class="stitch-card press-spring flex gap-3 overflow-hidden rounded-2xl p-3 text-left shadow-sm"
        @click="openDetail(item.id)"
      >
        <div
          class="h-20 w-20 shrink-0 overflow-hidden rounded-xl bg-surface-container"
        >
          <img
            v-if="item.cover_url"
            :src="item.cover_url"
            :alt="item.name"
            class="h-full w-full object-cover"
          />
          <div
            v-else
            class="flex h-full w-full items-center justify-center text-primary/40"
          >
            <span class="material-symbols-outlined text-[28px]">
              {{
                item.kind === 'crochet'
                  ? 'gesture'
                  : item.kind === 'recipe'
                    ? 'restaurant_menu'
                    : 'bookmark'
              }}
            </span>
          </div>
        </div>
        <div class="min-w-0 flex-1">
          <div class="flex items-start justify-between gap-2">
            <h3 class="truncate text-[15px] font-semibold text-on-surface">{{ item.name }}</h3>
            <span
              class="shrink-0 rounded-full bg-warm-tint px-2 py-0.5 text-[10px] font-semibold text-primary"
            >{{ kindBadge(item) }}</span>
          </div>
          <p class="mt-1 line-clamp-2 text-[12px] leading-relaxed text-[var(--text-muted)]">
            {{ item.description || '暂无描述' }}
          </p>
          <p class="mt-1.5 text-[11px] font-medium text-on-surface-variant">{{ metaLine(item) }}</p>
          <div v-if="item.tags?.length" class="mt-1.5 flex flex-wrap gap-1">
            <span
              v-for="tag in item.tags.slice(0, 3)"
              :key="tag"
              class="rounded bg-surface-container px-1.5 py-0.5 text-[10px] text-on-surface-variant"
            >#{{ tag }}</span>
          </div>
        </div>
      </button>
    </div>

    <ActionSheet v-model:open="createOpen" title="新建收藏" :confirm-disabled="!createName.trim() || saving" confirm-label="创建" @confirm="onCreate">
      <div class="space-y-3 px-1 pb-2">
        <label class="block text-sm font-semibold text-on-surface-variant" for="c-name">名称</label>
        <input
          id="c-name"
          v-model="createName"
          class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm outline-none ring-1 ring-black/5 focus:ring-primary/30"
          placeholder="例如：森林绿马海毛毯"
        />
        <p class="text-sm font-semibold text-on-surface-variant">类型</p>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="(label, kind) in KIND_LABELS"
            :key="kind"
            type="button"
            class="rounded-full px-3 py-1.5 text-[12px] font-semibold"
            :class="
              createKind === kind
                ? 'bg-primary text-on-primary'
                : 'bg-surface-container text-on-surface-variant'
            "
            @click="createKind = kind as CollectionKind"
          >
            {{ label }}
          </button>
        </div>
        <label class="block text-sm font-semibold text-on-surface-variant" for="c-tags">标签（可选）</label>
        <input
          id="c-tags"
          v-model="createTags"
          class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm outline-none ring-1 ring-black/5 focus:ring-primary/30"
          placeholder="用逗号或空格分隔"
        />
      </div>
    </ActionSheet>
  </div>
</template>
