<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import JournalAddSheet from '../components/journal/JournalAddSheet.vue'
import JournalCalendarCard from '../components/journal/JournalCalendarCard.vue'
import JournalRadialDial from '../components/journal/JournalRadialDial.vue'
import LedgerSettingsSheet from '../components/journal/LedgerSettingsSheet.vue'
import EmptyState from '../components/EmptyState.vue'
import { useJournal, metaForKind } from '../composables/useJournal'
import { useLedger } from '../composables/useLedger'
import { usePageRefresh } from '../composables/usePageRefresh'
import { useWater } from '../composables/useWater'
import { formatCents } from '../api/ledger'
import { getWaterDay } from '../api/water'
import type { JournalAddCategory, JournalKindId, JournalListItem } from '../types'
import { dateKey } from '../utils/date'

defineOptions({ name: 'JournalView' })

const router = useRouter()
const {
  typeOptions,
  toggleType,
  calendarMarks,
  calendarKindDates,
  dayGroups,
  refreshMonth,
  refreshDay,
  refreshTypes,
  intimacyEnabled,
} = useJournal()
const { goal, refresh: refreshWater, refreshGoal } = useWater()
const { monthSummary, ensureBook, refreshMonth: refreshLedgerMonth } = useLedger()

const today = dateKey()
const selectedDate = ref(today)
const viewDate = ref(new Date())
const addOpen = ref(false)
const addCategory = ref<JournalAddCategory>('diary')
const dialRef = ref<InstanceType<typeof JournalRadialDial> | null>(null)
const dialSession = ref(false)
const ledgerSettingsOpen = ref(false)
const viewFilter = ref<'all' | JournalKindId>('all')
const dayWaterTotal = ref(0)

const radialActions = computed(() => [
  {
    id: 'diary' as const,
    title: '随笔日常',
    icon: 'edit_note',
    accent: '#ea580c',
  },
  {
    id: 'water' as const,
    title: '喝水记录',
    icon: 'water_drop',
    accent: '#0284c7',
  },
  {
    id: 'ledger' as const,
    title: '记账一笔',
    icon: 'payments',
    accent: '#46654f',
  },
  {
    id: 'todo' as const,
    title: '待办事项',
    icon: 'check_circle',
    accent: '#c98a2d',
  },
  {
    id: 'body' as const,
    title: intimacyEnabled.value ? '身体记录' : '经期记录',
    icon: 'female',
    accent: '#d97706',
  },
])

function onFabPointerDown(event: PointerEvent) {
  dialRef.value?.beginPress(event)
}

function onRadialSelect(id: JournalAddCategory) {
  addCategory.value = id
  addOpen.value = true
}

const year = computed(() => viewDate.value.getFullYear())
const month = computed(() => viewDate.value.getMonth())

const isSelectedToday = computed(() => selectedDate.value === today)

const dateTitle = computed(() => {
  const d = new Date(`${selectedDate.value}T12:00:00`)
  const week = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  const base = `${d.getMonth() + 1}月${d.getDate()}日`
  return isSelectedToday.value ? `${base} · 今天` : `${base} · ${week[d.getDay()]}`
})

const flatEntries = computed(() => {
  const items: JournalListItem[] = []
  for (const group of dayGroups.value) {
    for (const item of group.list) {
      if (viewFilter.value === 'all' || item.kind === viewFilter.value) {
        items.push(item)
      }
    }
  }
  return items
})

const entryCount = computed(() => flatEntries.value.length)

const dayTotalCount = computed(() =>
  dayGroups.value.reduce((n, g) => n + g.list.length, 0),
)

const todayCountLabel = computed(() => {
  if (!isSelectedToday.value) return dayTotalCount.value ? `${dayTotalCount.value} 笔印记` : '这一天暂无记录'
  return dayTotalCount.value > 0 ? `今日已记 ${dayTotalCount.value} 笔` : '今日尚未记录'
})

const filterChips = computed(() => {
  const chips: Array<{ id: 'all' | JournalKindId; label: string }> = [
    {
      id: 'all',
      label: dayTotalCount.value ? `全部记录 (${dayTotalCount.value})` : '全部记录',
    },
  ]
  const ledgerCount = dayGroups.value
    .flatMap((g) => g.list)
    .filter((i) => i.kind === 'ledger').length
  chips.push({
    id: 'ledger',
    label: ledgerCount ? `记账 (${ledgerCount})` : '记账',
  })
  for (const opt of typeOptions.value) {
    if (!opt.enabled && opt.id === 'intimacy') continue
    if (opt.id === 'ledger') continue
    const count = dayGroups.value
      .flatMap((g) => g.list)
      .filter((i) => i.kind === opt.id).length
    const base = opt.id === 'period' ? '经期' : opt.id === 'diary' ? '随手记' : opt.label
    chips.push({
      id: opt.id,
      label: count ? `${base} (${count})` : base,
    })
  }
  return chips
})

const waterGoal = computed(() => goal.value || 2000)
const waterProgressPct = computed(() =>
  Math.min(100, Math.round((dayWaterTotal.value / waterGoal.value) * 100)),
)

const monthExpenseLabel = computed(() =>
  formatCents(monthSummary.value?.expense_cents ?? 0),
)
const monthIncomeLabel = computed(() =>
  formatCents(monthSummary.value?.income_cents ?? 0),
)
const monthBalanceLabel = computed(() => {
  const bal = monthSummary.value?.balance_cents ?? 0
  const sign = bal > 0 ? '+' : bal < 0 ? '-' : ''
  return `${sign}${formatCents(Math.abs(bal))}`
})

const calendarRef = ref<InstanceType<typeof JournalCalendarCard> | null>(null)

function changeMonth(payload: { year: number; month: number }) {
  viewDate.value = new Date(payload.year, payload.month, 1)
}

function toggleCalendarExpand() {
  calendarRef.value?.toggleExpanded()
}

function isDetailKind(kind: JournalKindId) {
  return ['diary', 'period', 'intimacy'].includes(kind) || String(kind).startsWith('ct_')
}

function openItem(route?: string, kind?: JournalKindId, sourceId?: string) {
  if (route) {
    router.push(route)
    return
  }
  if (kind && sourceId && isDetailKind(kind)) {
    router.push(`/journal/entry/${sourceId}`)
  }
}

function kindIcon(kind: JournalKindId) {
  return metaForKind(kind).icon
}

function kindTone(kind: JournalKindId) {
  if (kind === 'water') return 'timeline__icon--water'
  if (kind === 'todo') return 'timeline__icon--todo'
  if (kind === 'period' || kind === 'intimacy') return 'timeline__icon--body'
  if (kind === 'ledger') return 'timeline__icon--ledger'
  if (String(kind).startsWith('ct_')) return 'timeline__icon--custom'
  return 'timeline__icon--diary'
}

function kindChipLabel(kind: JournalKindId) {
  if (kind === 'diary') return '📝 随笔日常'
  if (kind === 'water') return '💧 喝水'
  if (kind === 'todo') return '📌 待办'
  if (kind === 'period') return '经期'
  if (kind === 'intimacy') return '爱爱'
  if (kind === 'ledger') return '💰 记账'
  return metaForKind(kind).label
}

function parseWaterAmount(item: JournalListItem) {
  const m = item.title.match(/(\d+)\s*ml/i)
  return m ? Number(m[1]) : 0
}

function setViewFilter(id: 'all' | JournalKindId) {
  viewFilter.value = id
  if (id !== 'all') {
    const opt = typeOptions.value.find((t) => t.id === id)
    if (opt && !opt.enabled) void toggleType(id)
  }
}

async function loadDayWater(day: string) {
  try {
    await refreshGoal()
    const res = await getWaterDay(day)
    dayWaterTotal.value = res.total_ml
  } catch {
    dayWaterTotal.value = 0
  }
}

watch(
  [year, month],
  () => {
    refreshTypes()
    refreshMonth(year.value, month.value)
    refreshDay(selectedDate.value)
    void loadDayWater(selectedDate.value)
    void ensureBook()
    void refreshLedgerMonth(year.value, month.value + 1)
  },
  { immediate: true },
)

watch(selectedDate, (day) => {
  refreshDay(day)
  void loadDayWater(day)
})

async function onSaved() {
  await Promise.all([
    refreshMonth(year.value, month.value),
    refreshDay(selectedDate.value),
    loadDayWater(selectedDate.value),
    refreshWater(selectedDate.value),
    refreshLedgerMonth(year.value, month.value + 1),
  ])
}

async function reloadJournal() {
  await Promise.all([
    refreshTypes(),
    refreshMonth(year.value, month.value),
    refreshDay(selectedDate.value),
    loadDayWater(selectedDate.value),
    ensureBook(),
    refreshLedgerMonth(year.value, month.value + 1),
  ])
}

usePageRefresh(reloadJournal)
</script>

<template>
  <div class="mx-auto max-w-4xl pb-28">
    <!-- Header -->
    <section class="flex flex-col gap-3 px-4 pb-2 pt-3">
      <div class="flex items-end justify-between gap-3">
        <div class="min-w-0 flex flex-col">
          <div class="mb-0.5 flex flex-wrap items-center gap-2">
            <span
              class="text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--text-muted,#6E716E)]"
            >Chronicle &amp; Reflections</span>
            <span
              class="inline-flex items-center gap-1 rounded-full bg-secondary-container/60 px-2 py-0.5 text-[10px] font-semibold text-on-secondary-container"
            >
              <span class="h-1.5 w-1.5 animate-pulse rounded-full bg-secondary"></span>
              {{ todayCountLabel }}
            </span>
          </div>
          <h2 class="flex items-baseline gap-2 font-display text-[30px] font-semibold leading-[38px] tracking-[-0.3px] text-on-surface">
            记万物
            <span class="font-display text-xl font-medium italic text-primary/70">Flow</span>
          </h2>
        </div>

        <div class="flex shrink-0 items-center gap-2 pb-1">
          <button
            type="button"
            class="press-spring flex h-9 w-9 items-center justify-center rounded-full bg-surface-container-low text-on-surface shadow-sm"
            aria-label="账本设置"
            @click="ledgerSettingsOpen = true"
          >
            <span class="material-symbols-outlined text-[19px]">tune</span>
          </button>
          <button
            type="button"
            class="flex h-9 w-9 items-center justify-center rounded-full bg-surface-container-low text-on-surface opacity-40 shadow-sm"
            disabled
            title="搜索即将上线"
            aria-label="搜索记录（暂未开放）"
          >
            <span class="material-symbols-outlined text-[19px]">search</span>
          </button>
          <button
            type="button"
            class="press-spring flex h-9 w-9 items-center justify-center rounded-full bg-surface-container-low text-on-surface shadow-sm"
            aria-label="切换周/月视图"
            @click="toggleCalendarExpand"
          >
            <span class="material-symbols-outlined text-[19px]">calendar_month</span>
          </button>
        </div>
      </div>

      <!-- 本月记账概览 -->
      <div
        class="grid grid-cols-3 gap-2 rounded-2xl bg-white/85 p-3 shadow-[0_4px_16px_rgba(44,70,53,0.05)] backdrop-blur-xl"
      >
        <div class="text-center">
          <p class="text-[10px] font-semibold text-[var(--text-muted)]">本月支出</p>
          <p class="mt-0.5 font-display text-[16px] font-semibold tabular-nums text-error">
            {{ monthExpenseLabel }}
          </p>
        </div>
        <div class="text-center">
          <p class="text-[10px] font-semibold text-[var(--text-muted)]">本月收入</p>
          <p class="mt-0.5 font-display text-[16px] font-semibold tabular-nums text-primary">
            {{ monthIncomeLabel }}
          </p>
        </div>
        <div class="text-center">
          <p class="text-[10px] font-semibold text-[var(--text-muted)]">结余</p>
          <p class="mt-0.5 font-display text-[16px] font-semibold tabular-nums text-on-surface">
            {{ monthBalanceLabel }}
          </p>
        </div>
      </div>

      <JournalCalendarCard
        ref="calendarRef"
        :year="year"
        :month="month"
        :selected="selectedDate"
        :marked-dates="calendarMarks"
        :date-kinds="calendarKindDates"
        :filter-chips="filterChips"
        :view-filter="viewFilter"
        @select="selectedDate = $event"
        @change-month="changeMonth"
        @update:view-filter="setViewFilter"
      />
    </section>

    <!-- Timeline -->
    <section class="relative flex flex-col px-4 pt-3">
      <div class="mb-3 flex items-baseline justify-between gap-2 px-1">
        <h3 class="font-display text-xl font-medium text-on-surface">{{ dateTitle }}</h3>
        <span
          v-if="entryCount"
          class="text-[10px] font-semibold tracking-wide text-[var(--text-muted,#6E716E)]"
        >共 {{ entryCount }} 笔</span>
      </div>

      <div
        v-if="flatEntries.length"
        class="relative"
      >
        <div
          class="pointer-events-none absolute bottom-4 left-4 top-2 w-px bg-gradient-to-b from-secondary/40 via-outline-variant/60 to-transparent"
        ></div>

        <article
          v-for="item in flatEntries"
          :key="item.id"
          class="group relative mb-5 flex items-start gap-3.5 last:mb-2"
        >
          <div class="relative z-10 flex w-8 shrink-0 flex-col items-center">
            <div
              class="timeline__icon flex h-8 w-8 items-center justify-center rounded-full shadow-sm"
              :class="kindTone(item.kind)"
            >
              <span class="material-symbols-outlined text-[17px]">{{ kindIcon(item.kind) }}</span>
            </div>
            <span
              v-if="item.timeLabel"
              class="mt-1 text-center text-[10px] font-medium tabular-nums text-[var(--text-muted,#6E716E)]"
            >{{ item.timeLabel }}</span>
          </div>

          <button
            type="button"
            class="min-w-0 flex-1 rounded-2xl bg-white p-3.5 text-left shadow-sm transition-shadow hover:shadow-md active:opacity-90"
            @click="openItem(item.route, item.kind, item.sourceId)"
          >
            <div class="mb-1.5 flex items-center justify-between gap-2">
              <span
                class="rounded-md bg-surface-container-low px-2 py-0.5 text-[10px] font-semibold text-on-surface-variant"
              >{{ kindChipLabel(item.kind) }}</span>
              <span
                v-if="item.kind === 'water' && parseWaterAmount(item)"
                class="text-[10px] font-medium text-[var(--text-muted,#6E716E)]"
              >本杯 {{ parseWaterAmount(item) }} ml</span>
            </div>

            <h4
              class="mb-1 font-display text-xl font-medium leading-snug tracking-tight text-on-surface"
            >{{ item.title }}</h4>

            <p
              v-if="item.summary"
              class="mb-2 line-clamp-3 text-[15px] leading-relaxed text-on-surface-variant"
            >{{ item.summary }}</p>

            <!-- Water progress (day total) -->
            <div
              v-if="item.kind === 'water'"
              class="mt-1 flex flex-col gap-1.5 rounded-xl bg-surface-container-low p-2.5"
            >
              <div class="flex justify-between text-[10px] text-on-surface-variant">
                <span>今日累计</span>
                <span class="font-semibold text-primary">
                  {{ dayWaterTotal }} / {{ waterGoal }} ml ({{ waterProgressPct }}%)
                </span>
              </div>
              <div class="h-1.5 w-full overflow-hidden rounded-full bg-surface-container-highest">
                <div
                  class="h-full rounded-full bg-secondary transition-all duration-500"
                  :style="{ width: `${waterProgressPct}%` }"
                ></div>
              </div>
            </div>

            <div
              v-else-if="isDetailKind(item.kind)"
              class="mt-2 flex items-center justify-end border-t border-[rgba(232,232,236,0.8)] pt-2 text-[var(--text-muted,#6E716E)]"
            >
              <span class="material-symbols-outlined text-[18px]">chevron_right</span>
            </div>
          </button>
        </article>
      </div>

      <EmptyState
        v-else
        title="这一天还没有记录"
        message="按住右下角「记录」展开类型，滑到想写的再松手。"
      >
        <template #icon>
          <span class="material-symbols-outlined text-[26px]">event_note</span>
        </template>
      </EmptyState>
    </section>

    <footer class="mt-4 flex flex-col items-center px-6 text-center">
      <div class="mb-3 h-px w-8 bg-outline-variant/50"></div>
      <p class="font-display text-xl italic tracking-tight text-[var(--text-muted,#6E716E)]">
        “时光无声流淌，记录下的是生命的温润刻度。”
      </p>
      <span
        class="mt-1 text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--text-muted,#6E716E)]/70"
      >Keeptime · 拾光日常</span>
    </footer>

    <!-- FAB：按住跟手展开；中途松手收回；展开后滑到类型松手打开 -->
    <div
      class="pointer-events-none fixed bottom-24 right-4 z-40"
      :class="{ 'opacity-0': dialSession }"
    >
      <button
        type="button"
        class="pointer-events-auto flex h-12 touch-none items-center gap-2 rounded-full bg-primary px-4 text-on-primary shadow-[0_8px_24px_rgba(44,70,53,0.35)]"
        aria-label="按住记录"
        @pointerdown="onFabPointerDown"
      >
        <span class="flex h-6 w-6 items-center justify-center rounded-full bg-white/20">
          <span class="material-symbols-outlined text-[18px]">add</span>
        </span>
        <span class="text-[13px] font-semibold tracking-wide">记录</span>
      </button>
    </div>
  </div>

  <JournalRadialDial
    ref="dialRef"
    :actions="radialActions"
    @select="onRadialSelect"
    @session="dialSession = $event"
  />
  <JournalAddSheet
    v-model:open="addOpen"
    :date="selectedDate"
    :initial-category="addCategory"
    @saved="onSaved"
  />
  <LedgerSettingsSheet v-model:open="ledgerSettingsOpen" />
</template>

<style scoped>
.timeline__icon--water {
  background: var(--color-secondary-container);
  color: var(--color-on-secondary-container);
}

.timeline__icon--todo {
  background: var(--color-tertiary-container);
  color: var(--color-on-tertiary-container);
}

.timeline__icon--body {
  background: var(--color-error-container);
  color: var(--color-on-error-container);
}

.timeline__icon--diary {
  background: var(--warm-tint, #f8faf1);
  color: var(--color-primary);
}

.timeline__icon--ledger {
  background: color-mix(in srgb, #c98a2d 22%, white);
  color: #c98a2d;
}

.timeline__icon--custom {
  background: color-mix(in srgb, var(--color-primary-container) 70%, transparent);
  color: var(--color-primary);
}
</style>
