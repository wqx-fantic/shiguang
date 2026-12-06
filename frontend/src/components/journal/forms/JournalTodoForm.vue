<script setup lang="ts">
import { computed, ref } from 'vue'

const emit = defineEmits<{
  (
    e: 'submit',
    payload: { title: string; note?: string; priority: 'high' | 'normal' },
  ): void
}>()

const title = ref('')
const note = ref('')
const priority = ref<'high' | 'normal'>('normal')

const isValid = computed(() => Boolean(title.value.trim()))

function submit() {
  if (!isValid.value) return
  emit('submit', {
    title: title.value.trim(),
    note: note.value.trim() || undefined,
    priority: priority.value,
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
  <form class="journal-form space-y-4" @submit.prevent="submit">
    <section class="form-section">
      <label class="form-label" for="todo-title">待办内容</label>
      <input
        id="todo-title"
        v-model="title"
        class="form-input"
        placeholder="今天要完成什么？"
      />
    </section>

    <section class="form-section">
      <label class="form-label" for="todo-note">备注</label>
      <input id="todo-note" v-model="note" class="form-input" placeholder="可选" />
    </section>

    <section class="form-section">
      <p class="form-label">优先级</p>
      <div class="split-row">
        <button
          type="button"
          class="split-btn"
          :class="{ 'split-btn--active': priority === 'normal' }"
          @click="priority = 'normal'"
        >
          普通
        </button>
        <button
          type="button"
          class="split-btn"
          :class="{ 'split-btn--active split-btn--high': priority === 'high' }"
          @click="priority = 'high'"
        >
          高优先级
        </button>
      </div>
    </section>

    <section class="sync-note">
      <span class="material-symbols-outlined text-[16px]">sync</span>
      将同步写入「待办」模块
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
  display: block;
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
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

.split-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.split-btn {
  border-radius: 12px;
  padding: 11px;
  font-size: 13px;
  font-weight: 600;
  background: var(--color-surface-container);
  color: var(--color-on-surface-variant);
}

.split-btn--active {
  background: var(--color-secondary-container);
  color: var(--color-on-secondary-container);
}

.split-btn--high.split-btn--active {
  background: var(--color-error-container);
  color: var(--color-on-error-container);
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
