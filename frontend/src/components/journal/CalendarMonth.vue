<script setup lang="ts">
import { computed } from 'vue'
import { dateKey } from '../../utils/date'
import { colorForKind, metaForKind } from '../../composables/useJournal'

const props = defineProps<{
  year: number
  month: number
  selected: string
  markedDates: Set<string>
  /** 日期 → 该日存在的记录类型 */
  dateKinds?: Record<string, string[]>
  /** 是否显示内置月导航（外层已有时可关） */
  showHeader?: boolean
}>()

const emit = defineEmits<{
  (e: 'select', date: string): void
  (e: 'prev'): void
  (e: 'next'): void
}>()

/** 周一至周日，对齐 Stitch */
const weekdays = ['一', '二', '三', '四', '五', '六', '日']
const systemOrder = ['diary', 'water', 'todo', 'period', 'intimacy', 'ledger']

const cells = computed(() => {
  const first = new Date(props.year, props.month, 1)
  const startPad = (first.getDay() + 6) % 7
  const daysInMonth = new Date(props.year, props.month + 1, 0).getDate()
  const list: Array<{ key: string; day: number; muted: boolean }> = []

  const prevMonthDays = new Date(props.year, props.month, 0).getDate()
  for (let i = 0; i < startPad; i++) {
    list.push({ key: `pad-prev-${i}`, day: prevMonthDays - startPad + i + 1, muted: true })
  }
  for (let d = 1; d <= daysInMonth; d++) {
    const m = `${props.month + 1}`.padStart(2, '0')
    const day = `${d}`.padStart(2, '0')
    list.push({ key: `${props.year}-${m}-${day}`, day: d, muted: false })
  }
  const trail = (7 - (list.length % 7)) % 7
  for (let i = 0; i < trail; i++) {
    list.push({ key: `pad-next-${i}`, day: i + 1, muted: true })
  }
  return list
})

const monthLabel = computed(() => `${props.year}年 ${props.month + 1}月`)

/** 本月实际出现的类型（系统优先、自定义跟后），用于图例 */
const monthKinds = computed(() => {
  const seen = new Set<string>()
  for (const kinds of Object.values(props.dateKinds ?? {})) {
    for (const k of kinds) seen.add(k)
  }
  const system = systemOrder.filter((k) => seen.has(k))
  const custom = [...seen].filter((k) => !systemOrder.includes(k)).sort()
  return [...system, ...custom]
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

function labelFor(kind: string) {
  return metaForKind(kind).label
}

const showHeader = computed(() => props.showHeader !== false)
</script>

<template>
  <section class="cal">
    <header v-if="showHeader" class="cal__head">
      <p class="cal__month">{{ monthLabel }}</p>
      <div class="cal__nav">
        <button
          type="button"
          class="cal__chev press-spring"
          aria-label="上个月"
          @click="emit('prev')"
        >
          <span class="material-symbols-outlined text-[16px]">chevron_left</span>
        </button>
        <button
          type="button"
          class="cal__chev press-spring"
          aria-label="下个月"
          @click="emit('next')"
        >
          <span class="material-symbols-outlined text-[16px]">chevron_right</span>
        </button>
      </div>
    </header>

    <div class="cal__weekdays">
      <span
        v-for="(w, i) in weekdays"
        :key="w"
        :class="i >= 5 ? 'cal__weekday cal__weekday--weekend' : 'cal__weekday'"
      >{{ w }}</span>
    </div>

    <div class="cal__grid">
      <button
        v-for="cell in cells"
        :key="cell.key"
        type="button"
        class="cal__cell"
        :class="{
          'cal__cell--muted': cell.muted,
          'cal__cell--selected': !cell.muted && isSelected(cell.key),
          'cal__cell--today': !cell.muted && isToday(cell.key) && !isSelected(cell.key),
        }"
        :disabled="cell.muted"
        @click="!cell.muted && emit('select', cell.key)"
      >
        <span
          class="cal__day"
          :class="{
            'cal__day--selected': !cell.muted && isSelected(cell.key),
          }"
        >{{ cell.day }}</span>
        <span class="cal__dots" aria-hidden="true">
          <template v-if="!cell.muted && dotsFor(cell.key).length">
            <span
              v-for="(kind, i) in dotsFor(cell.key)"
              :key="i"
              class="cal__dot"
              :style="{ backgroundColor: colorFor(kind) }"
            ></span>
          </template>
          <span
            v-else-if="!cell.muted && hasMark(cell.key)"
            class="cal__dot cal__dot--fallback"
          ></span>
        </span>
      </button>
    </div>

    <div v-if="monthKinds.length" class="cal__legend">
      <span v-for="kind in monthKinds" :key="kind" class="cal__legend-item">
        <span class="cal__legend-dot" :style="{ backgroundColor: colorFor(kind) }"></span>
        {{ labelFor(kind) }}
      </span>
    </div>
  </section>
</template>

<style scoped>
.cal {
  width: 100%;
}

.cal__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.cal__month {
  margin: 0;
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 500;
  line-height: 28px;
  color: var(--color-on-surface);
}

.cal__nav {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 2px;
  border-radius: 8px;
  background: var(--color-surface-container);
}

.cal__chev {
  display: flex;
  width: 24px;
  height: 24px;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  color: var(--color-on-surface-variant);
}

.cal__weekdays {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  margin-bottom: 4px;
  text-align: center;
}

.cal__weekday {
  padding: 4px 0;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.3px;
  line-height: 12px;
  color: var(--text-muted, #6e716e);
}

.cal__weekday--weekend {
  color: var(--color-primary);
}

.cal__grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  row-gap: 6px;
  text-align: center;
}

.cal__cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 4px 0;
  min-height: 40px;
}

.cal__cell--muted {
  opacity: 0.3;
  pointer-events: none;
}

.cal__day {
  display: flex;
  width: 28px;
  height: 28px;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 600;
  line-height: 18px;
  color: var(--color-on-surface);
}

.cal__day--selected {
  background: var(--color-primary);
  color: var(--color-on-primary);
  box-shadow: 0 1px 2px rgba(44, 70, 53, 0.2);
}

.cal__cell--today .cal__day {
  background: var(--color-primary-container);
  color: var(--color-on-primary-container);
}

.cal__dots {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-height: 6px;
  margin-top: 2px;
}

.cal__dot {
  width: 4px;
  height: 4px;
  border-radius: 999px;
}

.cal__dot--fallback {
  background: var(--color-primary);
}

.cal__legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 0.5px solid rgba(232, 232, 236, 0.8);
}

.cal__legend-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.3px;
  color: var(--text-muted, #6e716e);
}

.cal__legend-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
}
</style>
