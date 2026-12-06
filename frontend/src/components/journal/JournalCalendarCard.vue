<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { dateKey } from '../../utils/date'
import { colorForKind } from '../../composables/useJournal'
import type { JournalKindId } from '../../types'

const props = defineProps<{
  year: number
  month: number
  selected: string
  markedDates: Set<string>
  dateKinds?: Record<string, string[]>
  filterChips: Array<{ id: 'all' | JournalKindId; label: string }>
  viewFilter: 'all' | JournalKindId
}>()

const emit = defineEmits<{
  (e: 'select', date: string): void
  (e: 'change-month', payload: { year: number; month: number }): void
  (e: 'update:viewFilter', id: 'all' | JournalKindId): void
}>()

const weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
const expanded = ref(false)
const pickerOpen = ref(false)
const pickerYear = ref(props.year)

watch(
  () => props.year,
  (y) => {
    pickerYear.value = y
  },
)

const monthYearLabel = computed(() => `${props.year} 年 ${props.month + 1} 月`)

const monthCells = computed(() => {
  const first = new Date(props.year, props.month, 1)
  const startPad = (first.getDay() + 6) % 7
  const daysInMonth = new Date(props.year, props.month + 1, 0).getDate()
  const list: Array<{ key: string; day: number; muted: boolean }> = []
  const prevMonthDays = new Date(props.year, props.month, 0).getDate()
  for (let i = 0; i < startPad; i++) {
    const d = prevMonthDays - startPad + i + 1
    const prev = new Date(props.year, props.month - 1, d)
    list.push({ key: dateKey(prev), day: d, muted: true })
  }
  for (let d = 1; d <= daysInMonth; d++) {
    const m = `${props.month + 1}`.padStart(2, '0')
    const day = `${d}`.padStart(2, '0')
    list.push({ key: `${props.year}-${m}-${day}`, day: d, muted: false })
  }
  const trail = (7 - (list.length % 7)) % 7
  for (let i = 0; i < trail; i++) {
    const next = new Date(props.year, props.month + 1, i + 1)
    list.push({ key: dateKey(next), day: i + 1, muted: true })
  }
  return list
})

/** 含选中日的周一～周日 */
const weekCells = computed(() => {
  const selected = new Date(`${props.selected}T12:00:00`)
  const mondayOffset = (selected.getDay() + 6) % 7
  const monday = new Date(selected)
  monday.setDate(selected.getDate() - mondayOffset)
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(monday)
    d.setDate(monday.getDate() + i)
    return { key: dateKey(d), day: d.getDate() }
  })
})

function dotsFor(key: string): string[] {
  return ((props.dateKinds ?? {})[key] ?? []).slice(0, 3)
}

function isToday(key: string) {
  return key === dateKey()
}

function isSelected(key: string) {
  return key === props.selected
}

function hasMark(key: string) {
  return props.markedDates.has(key)
}

function colorFor(kind: string) {
  return colorForKind(kind)
}

function selectDay(key: string, muted = false) {
  if (muted) {
    const d = new Date(`${key}T12:00:00`)
    emit('change-month', { year: d.getFullYear(), month: d.getMonth() })
  }
  emit('select', key)
  pickerOpen.value = false
}

function toggleExpanded() {
  expanded.value = !expanded.value
}

function togglePicker() {
  pickerOpen.value = !pickerOpen.value
  if (pickerOpen.value) pickerYear.value = props.year
}

function closePicker() {
  pickerOpen.value = false
}

function pickMonth(monthIndex: number) {
  emit('change-month', { year: pickerYear.value, month: monthIndex })
  closePicker()
}

function resetToCurrentMonth() {
  const now = new Date()
  emit('change-month', { year: now.getFullYear(), month: now.getMonth() })
  emit('select', dateKey(now))
  closePicker()
}

function goToday() {
  const now = new Date()
  emit('change-month', { year: now.getFullYear(), month: now.getMonth() })
  emit('select', dateKey(now))
}

function shiftSelectedDays(delta: number) {
  const d = new Date(`${props.selected}T12:00:00`)
  d.setDate(d.getDate() + delta)
  emit('change-month', { year: d.getFullYear(), month: d.getMonth() })
  emit('select', dateKey(d))
}

function prevCycle() {
  if (expanded.value) {
    const d = new Date(props.year, props.month - 1, 1)
    emit('change-month', { year: d.getFullYear(), month: d.getMonth() })
  } else {
    shiftSelectedDays(-7)
  }
}

function nextCycle() {
  if (expanded.value) {
    const d = new Date(props.year, props.month + 1, 1)
    emit('change-month', { year: d.getFullYear(), month: d.getMonth() })
  } else {
    shiftSelectedDays(7)
  }
}

function onDocClick() {
  if (pickerOpen.value) closePicker()
}

defineExpose({ toggleExpanded })
</script>

<template>
  <div
    class="relative flex flex-col gap-3 rounded-2xl bg-white/85 p-3.5 shadow-[0_8px_30px_rgba(44,70,53,0.06)] backdrop-blur-xl"
    @click="onDocClick"
  >
    <!-- Dial header -->
    <div class="flex items-center justify-between gap-2 pb-1">
      <button
        type="button"
        class="press-spring flex items-center gap-1.5 rounded-full border border-[rgba(232,232,236,0.6)] bg-surface-container-low/70 px-2.5 py-1 shadow-sm"
        @click.stop="togglePicker"
      >
        <span class="whitespace-nowrap text-[19px] font-semibold tracking-tight text-on-surface font-display">
          {{ monthYearLabel }}
        </span>
        <span
          class="material-symbols-outlined text-[16px] text-[var(--text-muted,#6E716E)] transition-transform duration-300"
          :class="{ 'rotate-180': pickerOpen }"
        >expand_more</span>
      </button>

      <div
        class="hidden items-center gap-1 rounded-full border border-secondary/20 bg-secondary-container/40 px-2.5 py-0.5 text-[11px] font-medium text-on-secondary-fixed-variant opacity-50 sm:inline-flex"
        title="节气即将上线"
      >
        <span class="h-1.5 w-1.5 rounded-full bg-secondary"></span>
        <span>节气</span>
      </div>

      <div
        class="flex items-center rounded-full border border-[rgba(232,232,236,0.5)] bg-surface-container-low/90 p-0.5 shadow-sm"
      >
        <button
          type="button"
          class="press-spring flex h-7 w-7 items-center justify-center rounded-full text-on-surface-variant"
          aria-label="上一周期"
          @click.stop="prevCycle"
        >
          <span class="material-symbols-outlined text-[17px]">chevron_left</span>
        </button>
        <button
          type="button"
          class="press-spring mx-0.5 h-6 rounded-full bg-white px-2.5 text-[10px] font-semibold text-primary shadow-sm"
          @click.stop="goToday"
        >
          今天
        </button>
        <button
          type="button"
          class="press-spring flex h-7 w-7 items-center justify-center rounded-full text-on-surface-variant"
          aria-label="下一周期"
          @click.stop="nextCycle"
        >
          <span class="material-symbols-outlined text-[17px]">chevron_right</span>
        </button>
      </div>
    </div>

    <!-- Year/month picker -->
    <div
      v-if="pickerOpen"
      class="absolute inset-x-3.5 top-14 z-30 flex flex-col gap-3.5 rounded-3xl border border-white/80 bg-white/95 p-4 shadow-[0_16px_36px_rgba(44,70,53,0.12)] backdrop-blur-xl"
      @click.stop
    >
      <div class="flex items-center justify-between border-b border-[rgba(232,232,236,0.8)] pb-2.5">
        <button
          type="button"
          class="press-spring flex h-8 w-8 items-center justify-center rounded-full bg-surface-container-low text-[var(--text-muted,#6E716E)]"
          @click="pickerYear -= 1"
        >
          <span class="material-symbols-outlined text-[18px]">chevron_left</span>
        </button>
        <span class="font-display text-[18px] font-bold tracking-tight text-on-surface">
          {{ pickerYear }} 年
        </span>
        <button
          type="button"
          class="press-spring flex h-8 w-8 items-center justify-center rounded-full bg-surface-container-low text-[var(--text-muted,#6E716E)]"
          @click="pickerYear += 1"
        >
          <span class="material-symbols-outlined text-[18px]">chevron_right</span>
        </button>
      </div>
      <div class="grid grid-cols-4 gap-2 text-center">
        <button
          v-for="m in 12"
          :key="m"
          type="button"
          class="press-spring rounded-xl px-1 py-2 text-[12px] font-medium transition-all"
          :class="
            pickerYear === year && m - 1 === month
              ? 'scale-105 bg-primary font-semibold text-on-primary shadow-md shadow-primary/25'
              : 'text-[var(--text-muted,#6E716E)] hover:bg-surface-container-low'
          "
          @click="pickMonth(m - 1)"
        >
          {{ m }} 月
        </button>
      </div>
      <div class="flex items-center justify-between border-t border-[rgba(232,232,236,0.6)] pt-1 text-[10px]">
        <button
          type="button"
          class="rounded-lg px-2 py-1 font-medium text-[var(--text-muted,#6E716E)]"
          @click="resetToCurrentMonth"
        >
          回到当月
        </button>
        <button
          type="button"
          class="press-spring rounded-full bg-primary px-4 py-1.5 text-[12px] font-semibold text-on-primary shadow-sm"
          @click="closePicker"
        >
          完成
        </button>
      </div>
    </div>

    <!-- Weekdays -->
    <div class="grid grid-cols-7 gap-1.5 px-0.5 text-center">
      <span
        v-for="(w, i) in weekdays"
        :key="w"
        class="text-[10px] font-medium tracking-wide text-[var(--text-muted,#6E716E)]"
        :class="{ 'font-semibold text-primary': i === 5 }"
      >{{ w }}</span>
    </div>

    <!-- Week strip -->
    <div v-if="!expanded" class="grid grid-cols-7 gap-1.5 text-center">
      <button
        v-for="cell in weekCells"
        :key="cell.key"
        type="button"
        class="press-spring flex flex-col items-center rounded-xl px-1 py-2 transition-colors"
        :class="
          isSelected(cell.key)
            ? 'bg-primary text-on-primary shadow-sm ring-2 ring-primary/20'
            : 'bg-surface-container-low/60 hover:bg-surface-container'
        "
        @click.stop="selectDay(cell.key)"
      >
        <span
          class="text-[17px] font-semibold tracking-tight"
          :class="isSelected(cell.key) ? 'text-on-primary' : 'text-on-surface'"
        >{{ cell.day }}</span>
        <span
          class="-mt-0.5 scale-90 text-[10px]"
          :class="isSelected(cell.key) ? 'font-medium text-on-primary/90' : 'text-[var(--text-muted,#6E716E)]'"
        >{{ isToday(cell.key) ? '今天' : '' }}</span>
        <span class="mt-1 flex h-1 gap-0.5">
          <span
            v-for="(kind, i) in dotsFor(cell.key)"
            :key="i"
            class="h-1 w-1 rounded-full"
            :style="{
              backgroundColor: isSelected(cell.key) ? 'rgba(255,255,255,0.85)' : colorFor(kind),
            }"
          ></span>
          <span
            v-if="!dotsFor(cell.key).length && hasMark(cell.key)"
            class="h-1 w-1 rounded-full"
            :class="isSelected(cell.key) ? 'bg-white/80' : 'bg-outline-variant'"
          ></span>
        </span>
      </button>
    </div>

    <!-- Month grid -->
    <div v-else class="grid grid-cols-7 gap-1.5 text-center">
      <button
        v-for="cell in monthCells"
        :key="cell.key"
        type="button"
        class="press-spring flex flex-col items-center rounded-xl px-0.5 py-1.5 transition-colors"
        :class="{
          'opacity-40': cell.muted,
          'bg-primary text-on-primary shadow-sm ring-2 ring-primary/20':
            !cell.muted && isSelected(cell.key),
          'hover:bg-surface-container-low': !cell.muted && !isSelected(cell.key),
        }"
        @click.stop="selectDay(cell.key, cell.muted)"
      >
        <span
          class="text-[12px] leading-tight"
          :class="{
            'font-bold text-on-primary': !cell.muted && isSelected(cell.key),
            'font-medium text-primary': !cell.muted && isToday(cell.key) && !isSelected(cell.key),
            'text-on-surface': !cell.muted && !isSelected(cell.key) && !isToday(cell.key),
            'text-[var(--text-muted,#6E716E)]': cell.muted,
          }"
        >{{ cell.day }}</span>
        <span
          v-if="!cell.muted && isToday(cell.key) && isSelected(cell.key)"
          class="text-[9px] leading-none text-[var(--warm-tint,#F8FAF1)]"
        >今天</span>
        <span class="mt-0.5 flex h-1 justify-center gap-0.5">
          <template v-if="!cell.muted && dotsFor(cell.key).length">
            <span
              v-for="(kind, i) in dotsFor(cell.key)"
              :key="i"
              class="h-1 w-1 rounded-full"
              :style="{
                backgroundColor: isSelected(cell.key) ? 'rgba(255,255,255,0.85)' : colorFor(kind),
              }"
            ></span>
          </template>
        </span>
      </button>
    </div>

    <!-- Filter chips -->
    <div
      class="no-scrollbar flex items-center gap-2 overflow-x-auto border-t border-[rgba(232,232,236,0.6)] pt-1"
    >
      <button
        v-for="chip in filterChips"
        :key="chip.id"
        type="button"
        class="press-spring shrink-0 whitespace-nowrap rounded-full px-3 py-1.5 text-[12px] font-medium transition-colors"
        :class="
          viewFilter === chip.id
            ? 'bg-primary text-on-primary shadow-sm'
            : 'bg-surface-container-low text-on-surface hover:bg-surface-container'
        "
        @click.stop="emit('update:viewFilter', chip.id)"
      >
        {{ chip.label }}
      </button>
    </div>

    <!-- Expand grabber -->
    <div class="-mb-1 flex justify-center pt-1">
      <button
        type="button"
        class="press-spring flex items-center gap-1 rounded-full bg-surface-container-low/80 px-3 py-1 text-[10px] font-medium text-[var(--text-muted,#6E716E)] hover:bg-surface-container hover:text-on-surface"
        @click.stop="toggleExpanded"
      >
        <span
          class="material-symbols-outlined text-[15px] transition-transform duration-300"
          :class="{ 'rotate-180': expanded }"
        >keyboard_arrow_down</span>
        <span>{{ expanded ? '收起为周' : '展开整月' }}</span>
      </button>
    </div>
  </div>
</template>
