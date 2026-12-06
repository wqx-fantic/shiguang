<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import {
  periodFlowOptions,
  periodPainOptions,
  periodSymptomOptions,
} from '../../../config/journal'
import type { BodyRecordInput } from '../../../composables/useJournal'

const props = defineProps<{
  initial?: BodyRecordInput
  allowIntimacy?: boolean
}>()

const emit = defineEmits<{
  (e: 'submit', payload: BodyRecordInput): void
}>()

const state = reactive<BodyRecordInput>({
  period: false,
  periodStart: false,
  intimacy: false,
  flow: 'medium',
  pain: 'none',
  symptoms: [],
  protection: undefined,
  intimacyNote: '',
})

watch(
  () => props.initial,
  (value) => {
    if (!value) return
    state.period = value.period ?? false
    state.periodStart = value.periodStart ?? false
    state.intimacy = props.allowIntimacy ? (value.intimacy ?? false) : false
    state.flow = value.flow ?? 'medium'
    state.pain = value.pain ?? 'none'
    state.symptoms = value.symptoms ? [...value.symptoms] : []
    state.protection = value.protection
    state.intimacyNote = value.intimacyNote ?? ''
  },
  { immediate: true },
)

const isValid = computed(() => Boolean(state.period || state.intimacy))

/** 经期与爱爱互斥：选择一项时自动取消另一项；再次点击当前项则取消选择 */
function selectPeriod() {
  state.period = !state.period
  if (state.period) state.intimacy = false
}

function selectIntimacy() {
  if (!props.allowIntimacy) return
  state.intimacy = !state.intimacy
  if (state.intimacy) state.period = false
}

function toggleSymptom(name: string) {
  const idx = state.symptoms?.indexOf(name) ?? -1
  if (idx >= 0) {
    state.symptoms?.splice(idx, 1)
  } else {
    state.symptoms = [...(state.symptoms ?? []), name]
  }
}

function submit() {
  if (!isValid.value) return
  emit('submit', {
    period: state.period,
    periodStart: state.periodStart,
    intimacy: state.intimacy,
    flow: state.period ? state.flow : undefined,
    pain: state.period ? state.pain : undefined,
    symptoms: state.period ? [...(state.symptoms ?? [])] : undefined,
    protection: state.intimacy ? state.protection : undefined,
    intimacyNote: state.intimacy ? state.intimacyNote : undefined,
  })
}

defineExpose({
  submit,
  get canSubmit() {
    return isValid.value
  },
})
</script>

<template>
  <form class="journal-form space-y-3" @submit.prevent="submit">
    <section class="form-section">
      <p class="form-label">快速记录</p>
      <div class="check-cards" :class="{ 'check-cards--single': !allowIntimacy }">
        <label class="check-card" :class="{ 'check-card--period': state.period }">
          <input
            type="radio"
            class="sr-only"
            name="body-type"
            :checked="state.period"
            @change="selectPeriod"
          />
          <span class="material-symbols-outlined check-card__icon text-error">female</span>
          <span class="check-card__title">经期</span>
          <span
            class="check-card__mark"
            :class="{ 'check-card__mark--on': state.period }"
          ></span>
        </label>

        <label
          v-if="allowIntimacy"
          class="check-card"
          :class="{ 'check-card--intimacy': state.intimacy }"
        >
          <input
            type="radio"
            class="sr-only"
            name="body-type"
            :checked="state.intimacy"
            @change="selectIntimacy"
          />
          <span class="material-symbols-outlined check-card__icon text-tertiary">favorite</span>
          <span class="check-card__title">爱爱</span>
          <span
            class="check-card__mark"
            :class="{ 'check-card__mark--on': state.intimacy }"
          ></span>
        </label>
      </div>
      <p v-if="allowIntimacy" class="radio-hint">经期与爱爱只能记录一项，选择后自动切换</p>

      <label
        v-if="state.period"
        class="sub-check mt-3 flex items-center gap-2 rounded-xl border border-dashed border-error/25 px-3 py-2.5"
      >
        <input v-model="state.periodStart" type="checkbox" class="accent-error" />
        <span class="text-sm text-on-surface">今天是经期第一天</span>
      </label>
    </section>

    <section v-if="state.period" class="form-section">
      <p class="form-label">流量</p>
      <div class="chip-row">
        <button
          v-for="opt in periodFlowOptions"
          :key="opt.id"
          type="button"
          class="chip"
          :class="{ 'chip--error': state.flow === opt.id }"
          @click="state.flow = opt.id"
        >
          {{ opt.label }}
        </button>
      </div>

      <p class="form-label mt-4">不适</p>
      <div class="chip-row">
        <button
          v-for="opt in periodPainOptions"
          :key="opt.id"
          type="button"
          class="chip"
          :class="{ 'chip--error': state.pain === opt.id }"
          @click="state.pain = opt.id"
        >
          {{ opt.label }}
        </button>
      </div>

      <p class="form-label mt-4">症状</p>
      <div class="chip-row">
        <button
          v-for="name in periodSymptomOptions"
          :key="name"
          type="button"
          class="chip"
          :class="{ 'chip--secondary': state.symptoms?.includes(name) }"
          @click="toggleSymptom(name)"
        >
          {{ name }}
        </button>
      </div>
    </section>

    <section v-if="state.intimacy" class="form-section">
      <p class="form-label">保护措施</p>
      <div class="split-row">
        <button
          type="button"
          class="split-btn"
          :class="{ 'split-btn--active': state.protection === true }"
          @click="state.protection = true"
        >
          有保护
        </button>
        <button
          type="button"
          class="split-btn"
          :class="{ 'split-btn--active': state.protection === false }"
          @click="state.protection = false"
        >
          无保护
        </button>
      </div>
      <input
        v-model="state.intimacyNote"
        class="form-input mt-3"
        placeholder="备注（可选）"
      />
    </section>

    <section v-if="!state.period && !state.intimacy" class="empty-hint">
      <span class="material-symbols-outlined text-[28px] text-outline-variant">touch_app</span>
      <p>勾选上方卡片开始记录</p>
    </section>
  </form>
</template>

<style scoped>
.form-section {
  border-radius: 14px;
  background: var(--color-surface-container-low);
  padding: 14px;
}

.form-label {
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
}

.check-cards {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.check-cards--single {
  grid-template-columns: 1fr;
}

.check-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 16px 12px;
  border-radius: 14px;
  border: 1.5px solid var(--color-surface-container-highest);
  background: var(--color-surface);
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.check-card--period {
  border-color: color-mix(in srgb, var(--color-error) 35%, transparent);
  background: color-mix(in srgb, var(--color-error-container) 25%, var(--color-surface));
}

.check-card--intimacy {
  border-color: color-mix(in srgb, var(--color-tertiary) 35%, transparent);
  background: color-mix(in srgb, var(--color-tertiary-container) 30%, var(--color-surface));
}

.check-card__icon {
  font-size: 22px;
}

.check-card__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-on-surface);
}

.check-card__mark {
  position: absolute;
  top: 10px;
  right: 10px;
  width: 18px;
  height: 18px;
  border-radius: 999px;
  border: 2px solid var(--color-outline-variant);
  background: var(--color-surface);
  transition: border-color 0.15s ease, background 0.15s ease;
}

.check-card__mark--on {
  border-color: var(--color-primary);
  background: var(--color-primary);
  box-shadow: inset 0 0 0 4px var(--color-surface);
}

.radio-hint {
  margin-top: 10px;
  font-size: 11px;
  color: var(--color-outline);
  text-align: center;
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chip {
  border-radius: 999px;
  padding: 7px 12px;
  font-size: 13px;
  background: var(--color-surface-container);
  color: var(--color-on-surface-variant);
}

.chip--error {
  background: var(--color-error-container);
  color: var(--color-on-error-container);
}

.chip--secondary {
  background: var(--color-secondary-container);
  color: var(--color-on-secondary-container);
}

.split-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.split-btn {
  border-radius: 12px;
  padding: 10px;
  font-size: 13px;
  background: var(--color-surface-container);
  color: var(--color-on-surface-variant);
}

.split-btn--active {
  background: var(--color-tertiary-container);
  color: var(--color-on-tertiary-container);
}

.form-input {
  width: 100%;
  border-radius: 12px;
  border: 1px solid var(--color-surface-container-highest);
  background: var(--color-surface);
  padding: 12px 14px;
  font-size: 14px;
  outline: none;
}

.form-input:focus {
  border-color: var(--color-primary);
}

.empty-hint {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 160px;
  text-align: center;
  font-size: 13px;
  color: var(--color-outline);
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
