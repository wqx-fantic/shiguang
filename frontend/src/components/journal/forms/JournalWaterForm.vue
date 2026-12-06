<script setup lang="ts">
import { computed, ref } from 'vue'
import { waterQuickOptions } from '../../../config/journal'

const emit = defineEmits<{
  (e: 'submit', payload: { amount: number; note?: string }): void
}>()

const selectedAmount = ref(250)
const customAmount = ref(250)
const note = ref('')

const isValid = computed(() => selectedAmount.value > 0)

const amountHint = computed(() => `${selectedAmount.value} ml`)

function selectAmount(value: number) {
  selectedAmount.value = value
  customAmount.value = value
}

function onCustomInput() {
  if (customAmount.value > 0) selectedAmount.value = customAmount.value
}

function submit() {
  if (!isValid.value) return
  emit('submit', { amount: selectedAmount.value, note: note.value.trim() || undefined })
}

defineExpose({
  submit,
  get canSubmit() {
    return isValid.value
  },
  get submitHint() {
    return amountHint.value
  },
})
</script>

<template>
  <div class="journal-form space-y-4">
    <section class="form-section">
      <p class="form-label">快捷水量</p>
      <div class="water-grid">
        <button
          v-for="opt in waterQuickOptions"
          :key="opt.value"
          type="button"
          class="water-card"
          :class="{ 'water-card--active': selectedAmount === opt.value }"
          @click="selectAmount(opt.value)"
        >
          <span class="material-symbols-outlined text-[24px]">{{ opt.icon }}</span>
          <span class="water-card__name">{{ opt.label }}</span>
          <span class="water-card__ml">{{ opt.value }} ml</span>
        </button>
      </div>
    </section>

    <section class="form-section">
      <p class="form-label">自定义</p>
      <div class="custom-row">
        <input
          v-model.number="customAmount"
          type="number"
          min="50"
          step="50"
          class="form-input"
          @input="onCustomInput"
        />
        <span class="unit">ml</span>
      </div>
      <input v-model="note" class="form-input mt-3" placeholder="备注（可选）" />
    </section>

    <section class="sync-note">
      <span class="material-symbols-outlined text-[16px]">sync</span>
      将同步写入「喝水」模块
    </section>
  </div>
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

.water-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}

.water-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 14px 8px;
  border-radius: 14px;
  border: 1.5px solid transparent;
  background: var(--color-surface);
  color: var(--color-primary);
  transition:
    border-color 0.15s ease,
    background 0.15s ease,
    transform 0.12s ease;
}

.water-card:active {
  transform: scale(0.98);
}

.water-card--active {
  border-color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary-container) 45%, var(--color-surface));
}

.water-card__name {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-on-surface);
}

.water-card__ml {
  font-size: 11px;
  color: var(--color-on-surface-variant);
}

.custom-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.form-input {
  flex: 1;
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

.unit {
  font-size: 13px;
  color: var(--color-on-surface-variant);
}

.sync-note {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px;
  font-size: 12px;
  color: var(--color-outline);
}
</style>
