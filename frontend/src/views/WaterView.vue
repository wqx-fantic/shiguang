<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import ActionSheet from '../components/ActionSheet.vue'
import EmptyState from '../components/EmptyState.vue'
import { useWater } from '../composables/useWater'
import { usePageRefresh } from '../composables/usePageRefresh'
import { haptic } from '../utils/haptics'
import { timeLabel } from '../utils/date'
import type { WaterEntry } from '../types'

defineOptions({ name: 'WaterView' })

const { todayEntries, todayTotal, goal, todayKey, add, remove, setGoal, weekly, refresh } = useWater()
const open = ref(false)
const goalOpen = ref(false)
const amount = ref(250)
const goalDraft = ref(2000)
const savingGoal = ref(false)
const toast = ref('')
const undoEntry = ref<WaterEntry | null>(null)
const weekSectionEl = ref<HTMLElement | null>(null)
let toastTimer: ReturnType<typeof setTimeout> | null = null

const RING_PERIMETER = 615.75

const goalPresets = [1500, 2000, 2500, 3000]
const quick = [
  { label: '一口温水', value: 150, icon: 'local_cafe', note: '温水' },
  { label: '标准玻璃杯', value: 250, icon: 'local_drink', note: '纯净水' },
  { label: '办公室马克杯', value: 350, icon: 'emoji_food_beverage', note: '柠檬水' },
  { label: '便携保温杯', value: 500, icon: 'sports_bar', note: '矿泉水' },
]

const percent = computed(() => Math.min(1, todayTotal.value / Math.max(1, goal.value)))
const percentLabel = computed(() => Math.round(percent.value * 100))
const ringOffset = computed(() => Math.max(0, RING_PERIMETER * (1 - percent.value)))
const remaining = computed(() => Math.max(0, goal.value - todayTotal.value))
const week = computed(() => weekly())
const maxWeek = computed(() => Math.max(goal.value, ...week.value.map((d) => d.total), 1))
const weekPeak = computed(() => Math.max(0, ...week.value.map((d) => d.total)))
const peakDayKey = computed(() => {
  let peak = -1
  let key = ''
  for (const day of week.value) {
    if (day.total > peak) {
      peak = day.total
      key = day.key
    }
  }
  return key
})

const sortedToday = computed(() =>
  [...todayEntries.value].sort((a, b) => new Date(b.time).getTime() - new Date(a.time).getTime()),
)

function formatMl(value: number) {
  return value.toLocaleString('en-US')
}

function formatShortMl(value: number) {
  if (value >= 1000) return `${(value / 1000).toFixed(1).replace(/\.0$/, '')}k`
  return String(value)
}

function barHeight(total: number) {
  return `${Math.max(8, Math.round((total / maxWeek.value) * 100))}%`
}

function barTone(day: { key: string; total: number }) {
  if (day.key === todayKey) return 'today'
  if (day.key === peakDayKey.value && day.total > 0) return 'peak'
  if (day.total >= goal.value) return 'hit'
  return 'plain'
}

function entryIcon(note: string) {
  const text = note || ''
  if (/茶|绿/.test(text)) return 'eco'
  if (/运动|电解|跑/.test(text)) return 'water_bottle'
  if (/晨|早/.test(text)) return 'wb_sunny'
  return 'water_drop'
}

function showToast(message: string) {
  toast.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toast.value = ''
    undoEntry.value = null
  }, 4000)
}

async function addQuick(value: number, note = '') {
  await add(value, note)
  haptic('success')
}

async function addCustom() {
  await add(amount.value)
  open.value = false
}

function openGoal() {
  goalDraft.value = goal.value
  goalOpen.value = true
}

function scrollToWeek() {
  weekSectionEl.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
}

async function saveGoal() {
  if (savingGoal.value) return
  savingGoal.value = true
  try {
    await setGoal(goalDraft.value)
    goalOpen.value = false
    showToast(`每日目标已改为 ${goal.value} 毫升`)
  } catch {
    showToast('目标没能保存，请稍后重试')
  } finally {
    savingGoal.value = false
  }
}

async function removeEntry(entry: WaterEntry) {
  undoEntry.value = { ...entry }
  await remove(entry.id)
  showToast('已删除一杯水')
}

async function undoRemove() {
  const entry = undoEntry.value
  if (!entry) return
  undoEntry.value = null
  toast.value = ''
  if (toastTimer) clearTimeout(toastTimer)
  await add(entry.amount, entry.note)
}

onMounted(() => {
  refresh()
})
usePageRefresh(refresh)
</script>

<template>
  <div class="mx-auto flex w-full max-w-4xl flex-col space-y-4 px-4 pb-12 pt-1 select-none">
    <!-- Editorial title -->
    <div class="flex items-end justify-between px-1">
      <div>
        <span class="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#6E716E]">
          Hydration Chronicle
        </span>
        <h2 class="mt-0.5 font-display text-[30px] font-semibold leading-[38px] tracking-tight text-primary">
          喝水
        </h2>
      </div>
      <div class="flex items-center space-x-2 pb-1">
        <button
          type="button"
          aria-label="饮水历史分析"
          class="flex h-9 w-9 items-center justify-center rounded-full bg-surface-container text-primary shadow-sm active:scale-95"
          @click="scrollToWeek"
        >
          <span class="material-symbols-outlined text-[20px]">analytics</span>
        </button>
        <button
          type="button"
          aria-label="设置饮水目标"
          class="flex h-9 items-center space-x-1 rounded-full bg-surface-container px-3 text-primary shadow-sm active:scale-95"
          @click="openGoal"
        >
          <span class="material-symbols-outlined text-[18px]">tune</span>
          <span class="text-xs font-semibold tabular-nums">{{ formatMl(goal) }}ml</span>
        </button>
      </div>
    </div>

    <!-- Ring hero card -->
    <section class="relative flex w-full flex-col items-center overflow-hidden rounded-2xl bg-white p-5 shadow-sm">
      <div
        class="pointer-events-none absolute -right-12 -top-16 h-44 w-44 rounded-full bg-secondary-container/40 blur-3xl"
      ></div>
      <div
        class="pointer-events-none absolute -bottom-16 -left-12 h-44 w-44 rounded-full bg-surface-container-high/60 blur-3xl"
      ></div>

      <div class="relative my-1 flex h-60 w-60 items-center justify-center">
        <svg class="h-full w-full -rotate-90" viewBox="0 0 240 240">
          <defs>
            <linearGradient id="waterLiquidGrad" x1="0%" x2="100%" y1="0%" y2="100%">
              <stop offset="0%" stop-color="#435e4b" />
              <stop offset="70%" stop-color="#729b79" />
              <stop offset="100%" stop-color="#a6cbb0" />
            </linearGradient>
            <filter id="waterSoftGlow" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur in="SourceGraphic" stdDeviation="3.5" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
          </defs>
          <circle
            cx="120"
            cy="120"
            r="98"
            fill="none"
            stroke="#efeeea"
            stroke-linecap="round"
            stroke-width="16"
          />
          <circle
            cx="120"
            cy="120"
            r="98"
            fill="none"
            stroke="url(#waterLiquidGrad)"
            stroke-linecap="round"
            stroke-width="16"
            :stroke-dasharray="RING_PERIMETER"
            :stroke-dashoffset="ringOffset"
            filter="url(#waterSoftGlow)"
            class="transition-all duration-700 ease-out"
          />
        </svg>

        <div
          class="absolute inset-8 flex flex-col items-center justify-center rounded-full bg-surface/90 shadow-inner backdrop-blur-md"
        >
          <div class="relative mb-1 flex items-center justify-center">
            <div
              class="flex h-8 w-8 items-center justify-center rounded-full bg-secondary-container/60 text-primary shadow-sm"
            >
              <span class="material-symbols-outlined filled-icon text-[19px]">water_drop</span>
            </div>
            <span class="absolute -right-2 -top-1 flex h-2 w-2">
              <span
                class="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary/40 opacity-75"
              ></span>
              <span class="relative inline-flex h-2 w-2 rounded-full bg-primary"></span>
            </span>
          </div>
          <div class="flex items-baseline space-x-0.5">
            <span
              class="font-display text-[30px] font-bold leading-[38px] tracking-tight text-primary tabular-nums"
            >{{ formatMl(todayTotal) }}</span>
            <span class="text-xs font-medium text-[#6E716E]">/ {{ formatMl(goal) }} ml</span>
          </div>
          <div
            class="mt-1 rounded-full bg-secondary-container/70 px-2.5 py-0.5 text-[10px] font-semibold tracking-wide text-on-secondary-container"
          >
            达成率 {{ percentLabel }}%
          </div>
        </div>
      </div>

      <div
        class="mt-2 flex w-full items-center justify-between rounded-xl bg-surface-container-low/70 px-3.5 py-2.5"
      >
        <div class="flex min-w-0 items-center space-x-2">
          <span class="material-symbols-outlined shrink-0 text-[18px] text-primary">hourglass_top</span>
          <p class="truncate text-xs text-on-surface">
            <template v-if="remaining > 0">
              离目标还差
              <span class="font-semibold text-primary">{{ formatMl(remaining) }} ml</span>
              ，轻触上方杯量继续补充
            </template>
            <template v-else>
              今日目标已达成，保持这份节奏就很好
            </template>
          </p>
        </div>
      </div>
    </section>

    <!-- Quick cups 2x2 -->
    <section class="flex w-full flex-col space-y-2">
      <div class="flex items-center justify-between px-1">
        <span class="text-xs font-semibold tracking-tight text-on-surface">快捷记录杯量</span>
        <span class="text-[10px] font-semibold text-[#6E716E]">轻触注入记录</span>
      </div>
      <div class="grid grid-cols-2 gap-2.5">
        <button
          v-for="item in quick"
          :key="item.value"
          type="button"
          class="group relative flex items-center justify-between overflow-hidden rounded-xl bg-white p-3.5 text-left shadow-sm active:scale-[0.96]"
          @click="addQuick(item.value, item.note)"
        >
          <div class="flex items-center space-x-3">
            <div
              class="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-container text-primary transition-colors group-hover:bg-secondary-container"
            >
              <span class="material-symbols-outlined text-[20px]">{{ item.icon }}</span>
            </div>
            <div>
              <div class="text-[15px] font-semibold text-on-surface tabular-nums">{{ item.value }} ml</div>
              <div class="text-[10px] font-medium text-[#6E716E]">{{ item.label }}</div>
            </div>
          </div>
          <span
            class="material-symbols-outlined text-[18px] text-[#6E716E] transition-colors group-hover:text-primary"
          >add_circle</span>
        </button>
      </div>
      <button
        type="button"
        class="flex h-11 w-full items-center justify-center space-x-2 rounded-xl bg-white px-4 text-primary shadow-sm active:scale-[0.98] hover:bg-surface-container-low"
        @click="open = true"
      >
        <span class="material-symbols-outlined text-[20px]">edit_note</span>
        <span class="text-xs font-semibold">+ 自定义水量或饮品种类</span>
      </button>
    </section>

    <!-- 7-day bars -->
    <section ref="weekSectionEl" class="w-full space-y-3 rounded-2xl bg-white p-4 shadow-sm">
      <div class="flex items-center justify-between">
        <div class="flex items-center space-x-1.5">
          <span class="text-xs font-semibold text-on-surface">近 7 日饮水趋势</span>
          <span class="h-1.5 w-1.5 rounded-full bg-secondary"></span>
        </div>
        <span class="text-[10px] font-semibold text-primary tabular-nums">
          最高 {{ formatMl(weekPeak) }}ml
        </span>
      </div>
      <div class="grid h-32 grid-cols-7 items-end gap-2 px-1 pb-1 pt-3">
        <div
          v-for="day in week"
          :key="day.key"
          class="group flex h-full flex-col items-center justify-end"
        >
          <span
            class="mb-1 text-[9px] tabular-nums transition-opacity"
            :class="
              day.key === todayKey || day.key === peakDayKey
                ? 'font-bold text-primary opacity-100'
                : 'text-[#6E716E] opacity-0 group-hover:opacity-100'
            "
          >
            {{ day.key === todayKey ? '今日' : formatShortMl(day.total) }}
          </span>
          <div
            class="relative w-full rounded-t-md transition-all"
            :class="{
              'bg-secondary/70': barTone(day) === 'today',
              'bg-primary': barTone(day) === 'peak',
              'bg-secondary-container': barTone(day) === 'hit',
              'bg-surface-container': barTone(day) === 'plain',
            }"
            :style="{ height: barHeight(day.total) }"
          >
            <div
              v-if="barTone(day) === 'peak' || barTone(day) === 'hit'"
              class="absolute inset-x-0 top-0 h-1 rounded-full"
              :class="barTone(day) === 'peak' ? 'bg-primary' : 'bg-secondary'"
            ></div>
            <div
              v-if="barTone(day) === 'today'"
              class="absolute -top-1 left-1/2 h-1.5 w-1.5 -translate-x-1/2 rounded-full bg-primary"
            ></div>
          </div>
          <span
            class="mt-2 text-[11px]"
            :class="
              day.key === todayKey
                ? 'font-bold text-primary'
                : day.total >= goal
                  ? 'font-semibold text-on-surface'
                  : 'text-[#6E716E]'
            "
          >{{ day.label }}</span>
        </div>
      </div>
    </section>

    <!-- Today entries -->
    <section class="flex w-full flex-col space-y-2 pb-2">
      <div class="flex items-center justify-between px-1">
        <span class="text-xs font-semibold text-on-surface">今日饮水流水</span>
        <span class="text-[10px] font-semibold text-[#6E716E]">已记录 {{ todayEntries.length }} 次</span>
      </div>
      <div v-if="sortedToday.length" class="space-y-2">
        <div
          v-for="entry in sortedToday"
          :key="entry.id"
          class="flex items-center justify-between rounded-xl bg-white px-3.5 py-3 shadow-sm"
        >
          <div class="flex min-w-0 items-center space-x-3">
            <div
              class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-primary"
              :class="
                /茶|绿|运动|电解/.test(entry.note || '')
                  ? 'bg-secondary-container/50'
                  : 'bg-surface-container'
              "
            >
              <span class="material-symbols-outlined text-[17px]">{{ entryIcon(entry.note) }}</span>
            </div>
            <div class="min-w-0">
              <div class="truncate text-xs font-medium text-on-surface">{{ entry.note || '日常饮水' }}</div>
              <div class="text-[11px] text-[#6E716E]">{{ timeLabel(entry.time) }}</div>
            </div>
          </div>
          <div class="flex shrink-0 items-center gap-1">
            <span class="text-xs font-semibold text-primary tabular-nums">+{{ entry.amount }} ml</span>
            <button
              type="button"
              class="flex h-9 w-9 items-center justify-center rounded-full text-[#6E716E] hover:bg-surface-container active:scale-90"
              aria-label="删除记录"
              @click="removeEntry(entry)"
            >
              <span class="material-symbols-outlined text-[18px]">delete</span>
            </button>
          </div>
        </div>
      </div>
      <EmptyState v-else title="今天还没喝水" message="轻触上方杯量，记录第一杯。" />
    </section>
  </div>

  <ActionSheet v-model:open="open" title="记录自定义水量" confirm-label="添加" @confirm="addCustom">
    <form class="flex flex-col gap-3" @submit.prevent="addCustom">
      <label class="text-sm font-semibold text-on-surface-variant" for="water-amount">水量（毫升）</label>
      <input
        id="water-amount"
        v-model.number="amount"
        type="number"
        min="50"
        class="w-full rounded-lg border border-surface-container-highest bg-surface-container-low px-4 py-3 outline-none transition-colors focus:border-primary"
      />
    </form>
  </ActionSheet>

  <ActionSheet
    v-model:open="goalOpen"
    title="每日喝水目标"
    confirm-label="保存"
    :confirm-disabled="savingGoal"
    @confirm="saveGoal"
  >
    <form class="flex flex-col gap-3" @submit.prevent="saveGoal">
      <p class="text-sm text-on-surface-variant">选一个常用目标，或自己填毫升数。</p>
      <div class="flex flex-wrap gap-2">
        <button
          v-for="preset in goalPresets"
          :key="preset"
          type="button"
          class="rounded-full px-3 py-1.5 text-sm"
          :class="goalDraft === preset ? 'bg-primary text-on-primary' : 'bg-surface-container text-on-surface-variant'"
          @click="goalDraft = preset"
        >
          {{ preset }} 毫升
        </button>
      </div>
      <label class="text-sm font-semibold text-on-surface-variant" for="water-goal">自定义（500–8000）</label>
      <input
        id="water-goal"
        v-model.number="goalDraft"
        type="number"
        min="500"
        max="8000"
        step="50"
        class="w-full rounded-lg border border-surface-container-highest bg-surface-container-low px-4 py-3 outline-none transition-colors focus:border-primary"
      />
    </form>
  </ActionSheet>

  <Transition name="ms-toast">
    <div
      v-if="toast"
      class="fixed left-1/2 top-[12%] z-[130] flex -translate-x-1/2 items-center gap-3 rounded-full bg-inverse-surface px-4 py-2 text-sm text-on-inverse-surface shadow-lift"
    >
      <span>{{ toast }}</span>
      <button
        v-if="undoEntry"
        type="button"
        class="font-semibold text-primary-container underline"
        @click="undoRemove"
      >
        撤销
      </button>
    </div>
  </Transition>
</template>

<style scoped>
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
</style>
