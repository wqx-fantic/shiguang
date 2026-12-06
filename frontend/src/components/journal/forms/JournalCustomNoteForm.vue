<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  typeLabel: string
}>()

const emit = defineEmits<{
  (e: 'submit', payload: { title: string; content: string }): void
}>()

const title = ref('')
const content = ref('')

const canSubmit = computed(() => Boolean(title.value.trim() || content.value.trim()))

function submit() {
  if (!canSubmit.value) return
  emit('submit', {
    title: title.value.trim() || props.typeLabel,
    content: content.value.trim(),
  })
}

defineExpose({ canSubmit, submit })
</script>

<template>
  <div class="journal-form space-y-3">
    <p class="text-[12px] text-[var(--text-muted)]">记录到「{{ typeLabel }}」</p>
    <input
      v-model="title"
      type="text"
      maxlength="80"
      class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-[15px] outline-none"
      placeholder="标题（可选）"
    />
    <textarea
      v-model="content"
      rows="6"
      maxlength="4000"
      class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-[15px] leading-relaxed outline-none"
      placeholder="写下这一刻…"
    />
  </div>
</template>
