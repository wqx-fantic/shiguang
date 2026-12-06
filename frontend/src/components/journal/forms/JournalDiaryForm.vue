<script setup lang="ts">
import { computed, inject, ref, type Ref } from 'vue'
import RichTextEditor from '../RichTextEditor.vue'
import { diaryMoodOptions } from '../../../config/journal'
import { escapeHtml, sanitizeHtml, stripHtmlTags } from '../../../utils/text'
import type { DiaryMood } from '../../../types'

const emit = defineEmits<{
  (
    e: 'submit',
    payload: { title: string; mood?: DiaryMood; content?: string },
  ): void
}>()

const title = ref('')
const mood = ref<DiaryMood | undefined>(undefined)
/** 正文统一以 HTML 存储（纯文本输入时自动转义），全屏富文本与收起态 textarea 共用 */
const contentHtml = ref('')

/** ActionSheet 全屏状态：全屏时正文切换为富文本编辑器 */
const sheetExpanded = inject<Ref<boolean>>('actionSheetExpanded', ref(false))
const richEditor = ref<InstanceType<typeof RichTextEditor> | null>(null)

const isValid = computed(() => Boolean(mood.value))

/** 收起态 textarea：显示纯文本，输入时转义为 HTML 保存 */
const contentPlain = computed({
  get: () => stripHtmlTags(contentHtml.value),
  set: (value: string) => {
    contentHtml.value = escapeHtml(value)
  },
})

const moodHint = computed(() => {
  const item = diaryMoodOptions.find((m) => m.id === mood.value)
  return item ? `${item.emoji} ${item.label}` : undefined
})

function submit() {
  if (!isValid.value) return
  // 全屏富文本模式：提交前从编辑器同步一次（含清洗）
  if (sheetExpanded.value && richEditor.value) {
    contentHtml.value = richEditor.value.getHtml()
  }
  const content = sanitizeHtml(contentHtml.value).trim()
  emit('submit', {
    title: title.value.trim(),
    mood: mood.value,
    content: content || undefined,
  })
}

defineExpose({
  submit,
  get canSubmit() {
    return isValid.value
  },
  get submitHint() {
    return moodHint.value
  },
})
</script>

<template>
  <form class="journal-form space-y-4" @submit.prevent="submit">
    <section class="form-section">
      <p class="form-label">今天心情 <span class="required-tag">必选</span></p>
      <div class="chip-row">
        <button
          v-for="opt in diaryMoodOptions"
          :key="opt.id"
          type="button"
          class="chip"
          :class="{ 'chip--active': mood === opt.id }"
          @click="mood = opt.id"
        >
          <span>{{ opt.emoji }}</span>
          {{ opt.label }}
        </button>
      </div>
      <p class="form-note">只选心情也可以保存，标题和正文可选。</p>
    </section>

    <section class="form-section">
      <label class="form-label" for="diary-title">标题（可选）</label>
      <input
        id="diary-title"
        v-model="title"
        class="form-input"
        placeholder="用一句话概括今天"
      />
    </section>

    <section class="form-section form-section--grow">
      <label class="form-label" for="diary-content">正文（可选）</label>
      <RichTextEditor
        v-if="sheetExpanded"
        ref="richEditor"
        v-model="contentHtml"
        placeholder="写下今天的故事、想法或备忘…"
      />
      <textarea
        v-else
        id="diary-content"
        v-model="contentPlain"
        class="form-textarea"
        placeholder="写下今天的故事、想法或备忘…"
      ></textarea>
    </section>
  </form>
</template>

<style scoped>
.form-section {
  border-radius: 14px;
  background: var(--color-surface-container-low);
  padding: 14px;
}

.form-section--grow {
  min-height: 140px;
  display: flex;
  flex-direction: column;
}

.form-section--grow :deep(.rich-editor) {
  flex: 1;
  min-height: 0;
}

.form-label {
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--color-on-surface-variant);
}

.required-tag {
  margin-left: 4px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--color-error-container);
  color: var(--color-on-error-container);
  font-size: 10px;
  font-weight: 600;
}

.form-note {
  margin-top: 10px;
  font-size: 11px;
  color: var(--color-outline);
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border-radius: 999px;
  padding: 8px 12px;
  font-size: 13px;
  background: var(--color-surface-container);
  color: var(--color-on-surface-variant);
  transition: background 0.15s ease;
}

.chip--active {
  background: var(--color-primary-container);
  color: var(--color-on-primary-container);
}

.form-input,
.form-textarea {
  width: 100%;
  border-radius: 12px;
  border: 1px solid var(--color-surface-container-highest);
  background: var(--color-surface);
  padding: 12px 14px;
  font-size: 14px;
  outline: none;
}

.form-input:focus,
.form-textarea:focus {
  border-color: var(--color-primary);
}

.form-textarea {
  flex: 1;
  min-height: 120px;
  resize: none;
  line-height: 1.6;
}
</style>
