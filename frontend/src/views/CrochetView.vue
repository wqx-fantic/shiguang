<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ActionSheet from '../components/ActionSheet.vue'
import EmptyState from '../components/EmptyState.vue'
import { useCrochet } from '../composables/useCrochet'
import { usePageAction } from '../composables/usePageChrome'
import { usePageRefresh } from '../composables/usePageRefresh'
import { relativeTime } from '../utils/date'
import type { CrochetProject, CrochetStatus } from '../types'

defineOptions({ name: 'CrochetView' })

const router = useRouter()
const { projects, addProject, refresh, statusLabels, activeProject } = useCrochet()
const open = ref(false)
const name = ref('')
const segment = ref<'active' | 'done'>('active')
const saving = ref(false)

usePageAction(() => ({
  label: '新建',
  onClick: () => {
    open.value = true
  },
}))

/** 无圈数模型：用状态映射视觉进度，不伪造圈数计数器 */
function statusProgress(status: CrochetStatus): number {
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

const inProgressList = computed(() =>
  projects.value.filter((p) => p.status === 'in_progress' || p.status === 'draft'),
)
const completedList = computed(() =>
  projects.value.filter((p) => p.status === 'completed' || p.status === 'archived'),
)
const inProgressCount = computed(() => inProgressList.value.length)
const completedCount = computed(() => completedList.value.length)

const featured = computed<CrochetProject | null>(() => {
  if (segment.value === 'done') return completedList.value[0] ?? null
  return activeProject.value ?? inProgressList.value[0] ?? null
})

const listProjects = computed(() => {
  const base = segment.value === 'done' ? completedList.value : inProgressList.value
  const heroId = featured.value?.id
  return heroId ? base.filter((p) => p.id !== heroId) : base
})

function yarnLabel(project: CrochetProject) {
  return project.yarnName?.trim() || '未填写'
}

function colorLabel(project: CrochetProject) {
  return project.color?.trim() || project.tags?.[0] || '—'
}

function openCreate() {
  open.value = true
}

async function submit() {
  const trimmed = name.value.trim()
  if (!trimmed || saving.value) return
  saving.value = true
  try {
    await addProject({
      name: trimmed,
      description: '',
      tags: [],
      status: 'in_progress',
      images: [],
    })
    name.value = ''
    open.value = false
  } finally {
    saving.value = false
  }
}

function openDetail(id: string) {
  router.push(`/crochet/${id}`)
}

function goSearch() {
  router.push({ path: '/search/crochet' })
}

let firstActivationDone = false

onMounted(() => {
  refresh()
})

onActivated(() => {
  if (firstActivationDone) refresh()
  else firstActivationDone = true
})
usePageRefresh(refresh)
</script>

<template>
  <div class="mx-auto flex w-full max-w-5xl flex-col space-y-4 px-4 pb-12">
    <!-- Editorial title -->
    <div class="flex items-end justify-between pt-2">
      <div>
        <span class="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#6E716E]">
          Archive &amp; Counter
        </span>
        <h2 class="font-display text-[30px] font-semibold leading-[38px] text-on-surface">钩织</h2>
      </div>
      <button
        type="button"
        class="flex items-center space-x-1 rounded-full bg-primary px-3 py-1.5 text-on-primary shadow-sm active:scale-95"
        @click="openCreate"
      >
        <span class="material-symbols-outlined text-[16px]">add</span>
        <span class="text-[13px] font-semibold">新建作品</span>
      </button>
    </div>

    <!-- Segmented control -->
    <div class="relative flex w-full items-center rounded-full bg-surface-container p-1">
      <div
        class="absolute bottom-1 top-1 w-[calc(50%-4px)] rounded-full bg-white shadow-sm transition-transform duration-300 ease-out"
        :class="segment === 'active' ? 'left-1 translate-x-0' : 'left-1 translate-x-full'"
      ></div>
      <button
        type="button"
        class="relative z-10 flex-1 py-1.5 text-center text-[13px] font-semibold transition-colors"
        :class="segment === 'active' ? 'text-primary' : 'text-[#6E716E]'"
        @click="segment = 'active'"
      >
        进行中
        <span class="ml-0.5 text-[10px] font-semibold text-[#6E716E]">({{ inProgressCount }})</span>
      </button>
      <button
        type="button"
        class="relative z-10 flex-1 py-1.5 text-center text-[13px] font-semibold transition-colors"
        :class="segment === 'done' ? 'text-primary' : 'text-[#6E716E]'"
        @click="segment = 'done'"
      >
        已完结
        <span class="ml-0.5 text-[10px] font-semibold text-[#6E716E]">({{ completedCount }})</span>
      </button>
    </div>

    <!-- Search -->
    <button
      type="button"
      class="flex min-h-11 w-full items-center gap-2 rounded-full border border-surface-container-highest bg-white px-4 py-3 text-left shadow-sm active:scale-[0.99]"
      @click="goSearch"
    >
      <span class="material-symbols-outlined text-[20px] text-outline">search</span>
      <span class="flex-1 truncate text-sm text-outline">搜索钩织作品或小红书灵感</span>
      <span class="material-symbols-outlined text-[18px] text-outline-variant">arrow_forward_ios</span>
    </button>

    <!-- Hero featured project -->
    <section
      v-if="featured"
      class="relative flex w-full flex-col space-y-4 overflow-hidden rounded-3xl bg-white p-5 shadow-sm"
    >
      <div class="flex items-start justify-between">
        <div class="flex min-w-0 items-center space-x-3">
          <div
            class="relative h-12 w-12 shrink-0 overflow-hidden rounded-2xl bg-secondary-container shadow-sm"
          >
            <img
              v-if="featured.images[0]"
              :src="featured.images[0]"
              :alt="featured.name"
              class="h-full w-full object-cover"
            />
            <div
              v-else
              class="flex h-full w-full items-center justify-center font-display text-lg font-semibold text-on-secondary-container"
              :style="{ background: featured.color || undefined }"
            >
              {{ featured.name.slice(0, 1) }}
            </div>
          </div>
          <div class="min-w-0">
            <div class="flex items-center space-x-1.5">
              <span
                class="inline-block h-2 w-2 animate-pulse rounded-full"
                :class="segment === 'done' ? 'bg-outline-variant' : 'bg-secondary-fixed-dim'"
              ></span>
              <span
                class="text-[10px] font-semibold uppercase tracking-tight"
                :class="segment === 'done' ? 'text-[#6E716E]' : 'text-secondary'"
              >
                {{ segment === 'done' ? '已完结' : '当前进行' }}
              </span>
            </div>
            <h3 class="truncate font-display text-xl font-medium text-on-surface">{{ featured.name }}</h3>
          </div>
        </div>
        <button
          type="button"
          aria-label="项目详情"
          class="flex h-8 w-8 items-center justify-center rounded-full bg-surface-container text-[#6E716E] active:scale-95"
          @click="openDetail(featured.id)"
        >
          <span class="material-symbols-outlined text-[18px]">more_horiz</span>
        </button>
      </div>

      <!-- Specs: yarn / color / updated — no hook or elapsed-time fields in model -->
      <div class="grid grid-cols-3 gap-2 rounded-2xl bg-surface-container-low p-2.5">
        <div class="flex flex-col items-center justify-center text-center">
          <span class="text-[10px] font-semibold text-[#6E716E]">线材</span>
          <span class="max-w-[84px] truncate text-[13px] font-semibold text-on-surface">{{
            yarnLabel(featured)
          }}</span>
        </div>
        <div class="flex flex-col items-center justify-center text-center">
          <span class="text-[10px] font-semibold text-[#6E716E]">配色</span>
          <span class="max-w-[84px] truncate text-[13px] font-semibold text-on-surface">{{
            colorLabel(featured)
          }}</span>
        </div>
        <div class="flex flex-col items-center justify-center text-center">
          <span class="text-[10px] font-semibold text-[#6E716E]">最近更新</span>
          <span class="max-w-[84px] truncate text-[13px] font-semibold text-on-surface">{{
            relativeTime(featured.updatedAt) || '—'
          }}</span>
        </div>
      </div>

      <!-- Progress adapted from status (no rounds counter) -->
      <div
        class="relative flex flex-col items-center space-y-3 overflow-hidden rounded-2xl p-4"
        style="background: #f8faf1"
      >
        <div class="flex w-full items-center justify-between">
          <span class="text-[10px] font-semibold text-[#6E716E]">状态进度</span>
          <span class="text-[10px] font-semibold text-primary">{{ statusProgress(featured.status) }}%</span>
        </div>
        <div class="h-1.5 w-full overflow-hidden rounded-full bg-surface-container">
          <div
            class="h-full rounded-full bg-primary transition-all duration-300 ease-out"
            :style="{ width: `${statusProgress(featured.status)}%` }"
          ></div>
        </div>
        <div class="flex w-full items-center justify-between pt-1">
          <div class="flex flex-col items-start select-none pl-1">
            <span class="font-display text-[40px] font-semibold leading-[48px] tracking-tight text-primary tabular-nums">
              {{ statusProgress(featured.status) }}
            </span>
            <span class="-mt-1 text-[10px] font-semibold uppercase tracking-widest text-[#6E716E]">
              {{ statusLabels[featured.status] }}
            </span>
          </div>
          <button
            type="button"
            class="flex h-14 items-center space-x-1.5 rounded-2xl bg-primary px-4 text-on-primary shadow-sm active:scale-95"
            @click="openDetail(featured.id)"
          >
            <span class="material-symbols-outlined text-[20px]">arrow_forward</span>
            <span class="text-[13px] font-semibold">打开详情</span>
          </button>
        </div>
      </div>

      <div v-if="featured.note" class="flex items-center justify-between px-1">
        <div class="flex min-w-0 items-center space-x-1.5 text-[#6E716E]">
          <span class="material-symbols-outlined shrink-0 text-[15px]">tips_and_updates</span>
          <span class="truncate text-xs font-medium">{{ featured.note }}</span>
        </div>
        <button
          type="button"
          class="flex h-6 w-6 items-center justify-center rounded-full text-[#6E716E] hover:text-primary"
          aria-label="编辑备注"
          @click="openDetail(featured.id)"
        >
          <span class="material-symbols-outlined text-[16px]">edit</span>
        </button>
      </div>
    </section>

    <!-- Other projects -->
    <template v-if="listProjects.length || featured">
      <div class="flex items-center justify-between pt-1">
        <h4 class="font-display text-xl font-medium text-on-surface">
          {{ featured ? '其他作品箱' : '作品箱' }}
        </h4>
        <span class="text-[10px] font-semibold text-[#6E716E]">按最后编织排序</span>
      </div>

      <div v-if="listProjects.length" class="space-y-3">
        <button
          v-for="project in listProjects"
          :key="project.id"
          type="button"
          class="flex w-full items-center space-x-3 rounded-2xl bg-white p-3.5 text-left shadow-sm active:scale-[0.99]"
          @click="openDetail(project.id)"
        >
          <div class="relative h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-surface-container">
            <img
              v-if="project.images[0]"
              :src="project.images[0]"
              :alt="project.name"
              class="h-full w-full object-cover"
            />
            <div
              v-else
              class="flex h-full w-full items-center justify-center font-display text-lg font-semibold text-on-surface-variant"
              :style="{ background: project.color || '#c5e8cc' }"
            >
              {{ project.name.slice(0, 1) }}
            </div>
            <div
              class="absolute bottom-1 right-1 rounded-full bg-white/90 px-1 py-0.5 backdrop-blur-sm"
            >
              <span class="block text-[10px] font-semibold leading-none text-on-surface">
                {{ statusProgress(project.status) }}%
              </span>
            </div>
          </div>
          <div class="flex min-w-0 flex-1 flex-col space-y-1">
            <div class="flex items-center justify-between gap-2">
              <h5 class="truncate font-display text-xl font-medium text-on-surface">{{ project.name }}</h5>
              <span class="shrink-0 text-[10px] font-semibold text-[#6E716E]">{{
                relativeTime(project.updatedAt)
              }}</span>
            </div>
            <div class="flex items-center space-x-2">
              <span
                class="rounded-full px-2 py-0.5 text-[10px] font-semibold"
                :class="
                  project.status === 'in_progress'
                    ? 'bg-secondary-container text-on-secondary-container'
                    : 'bg-[#f8faf1] text-primary'
                "
              >{{ statusLabels[project.status] }}</span>
              <span class="truncate text-[10px] font-semibold text-[#6E716E]">
                {{ yarnLabel(project) }}
                <template v-if="colorLabel(project) !== '—'"> · {{ colorLabel(project) }}</template>
              </span>
            </div>
            <div class="mt-0.5 h-1 w-full overflow-hidden rounded-full bg-surface-container">
              <div
                class="h-full rounded-full"
                :class="project.status === 'in_progress' ? 'bg-secondary' : 'bg-primary'"
                :style="{ width: `${statusProgress(project.status)}%` }"
              ></div>
            </div>
          </div>
        </button>
      </div>
    </template>

    <EmptyState
      v-if="!projects.length"
      title="还没有钩织作品"
      message="先起个名字建一个，或搜索小红书灵感收藏进来。"
    />
    <EmptyState
      v-else-if="segment === 'active' && !inProgressCount"
      title="暂无进行中的作品"
      message="新建一件，或把灵感从搜索里收藏进来。"
    />
    <EmptyState
      v-else-if="segment === 'done' && !completedCount"
      title="还没有完结作品"
      message="完成一件后，会出现在这里。"
    />
  </div>

  <ActionSheet
    v-model:open="open"
    title="新建钩织作品"
    confirm-label="创建"
    :confirm-disabled="saving || !name.trim()"
    @confirm="submit"
  >
    <form class="flex flex-col gap-3" @submit.prevent="submit">
      <label class="text-sm font-semibold text-on-surface-variant" for="crochet-name">作品名称</label>
      <input
        id="crochet-name"
        v-model="name"
        class="w-full rounded-lg border border-surface-container-highest bg-surface-container-low px-4 py-3 outline-none transition-colors focus:border-primary"
        placeholder="例如：奶油云朵围巾"
        required
      />
      <p class="text-xs text-on-surface-variant">先记下名字即可，线材、封面和描述可以以后再补。</p>
    </form>
  </ActionSheet>
</template>
