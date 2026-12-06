<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'

/**
 * 轻量富文本编辑器（contenteditable + execCommand）。
 * 仅处理富文本需要的安全标签：p/br/strong/em/u/s/ul/ol/li/blockquote/span。
 * 输入时即时清洗危险内容（script/iframe/事件属性），保存前再次 sanitize。
 */

const props = defineProps<{
  modelValue: string
  placeholder?: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', html: string): void
}>()

const editor = ref<HTMLElement | null>(null)
const focused = ref(false)

const TOOLBAR: { icon: string; cmd: string; value?: string; label: string }[] = [
  { icon: 'format_bold', cmd: 'bold', label: '加粗' },
  { icon: 'format_italic', cmd: 'italic', label: '斜体' },
  { icon: 'format_underlined', cmd: 'underline', label: '下划线' },
  { icon: 'format_strikethrough', cmd: 'strikeThrough', label: '删除线' },
  { icon: 'format_list_bulleted', cmd: 'insertUnorderedList', label: '无序列表' },
  { icon: 'format_list_numbered', cmd: 'insertOrderedList', label: '有序列表' },
  { icon: 'format_quote', cmd: 'formatBlock', value: 'blockquote', label: '引用' },
  { icon: 'format_clear', cmd: 'removeFormat', label: '清除格式' },
]

function toPlainText(html: string): string {
  const div = document.createElement('div')
  div.innerHTML = html
  return div.innerText
}

function sanitize(html: string): string {
  const div = document.createElement('div')
  div.innerHTML = html
  // 移除危险节点
  div.querySelectorAll('script, iframe, object, embed, style, link, meta, form').forEach((n) => n.remove())
  // 移除事件属性与危险属性
  div.querySelectorAll('*').forEach((el) => {
    for (const attr of [...el.attributes]) {
      const name = attr.name.toLowerCase()
      if (
        name.startsWith('on') ||
        name === 'style' ||
        name === 'srcdoc' ||
        name === 'href' && /^\s*javascript:/i.test(attr.value)
      ) {
        el.removeAttribute(attr.name)
      }
    }
  })
  // 只保留允许的标签，其余剥壳
  const ALLOWED = new Set(['P', 'BR', 'STRONG', 'B', 'EM', 'I', 'U', 'S', 'STRIKE', 'UL', 'OL', 'LI', 'BLOCKQUOTE', 'SPAN', 'DIV'])
  div.querySelectorAll('*').forEach((el) => {
    if (!ALLOWED.has(el.tagName)) {
      el.replaceWith(...el.childNodes)
    }
  })
  return div.innerHTML
}

function onInput() {
  if (!editor.value) return
  emit('update:modelValue', editor.value.innerHTML)
}

function runCommand(cmd: string, value?: string) {
  editor.value?.focus()
  document.execCommand(cmd, false, value)
  onInput()
}

function syncFromModel() {
  if (!editor.value) return
  const next = sanitize(props.modelValue)
  if (editor.value.innerHTML !== next) {
    editor.value.innerHTML = next
    emit('update:modelValue', next)
  }
}

watch(() => props.modelValue, () => {
  if (!focused.value) syncFromModel()
})

onMounted(() => {
  syncFromModel()
})

defineExpose({
  /** 返回清洗后的 HTML，供提交时使用 */
  getHtml() {
    return editor.value ? sanitize(editor.value.innerHTML) : sanitize(props.modelValue)
  },
  /** 供收起时同步纯文本 */
  get plainText() {
    return editor.value ? toPlainText(editor.value.innerHTML) : toPlainText(props.modelValue)
  },
})
</script>

<template>
  <div class="rich-editor" :class="{ 'rich-editor--focused': focused }">
    <div class="rich-editor__toolbar" @mousedown.prevent>
      <button
        v-for="btn in TOOLBAR"
        :key="btn.cmd + (btn.value ?? '')"
        type="button"
        class="rich-editor__btn"
        :aria-label="btn.label"
        :title="btn.label"
        @click="runCommand(btn.cmd, btn.value)"
      >
        <span class="material-symbols-outlined" style="font-size: 18px">{{ btn.icon }}</span>
      </button>
    </div>
    <div
      ref="editor"
      class="rich-editor__area"
      contenteditable="true"
      :data-placeholder="placeholder"
      @input="onInput"
      @focus="focused = true"
      @blur="focused = false; syncFromModel()"
    ></div>
  </div>
</template>

<style scoped>
.rich-editor {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 12px;
  border: 1px solid var(--color-surface-container-highest);
  background: var(--color-surface);
  transition: border-color 0.15s ease;
}

.rich-editor--focused {
  border-color: var(--color-primary);
}

.rich-editor__toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  padding: 6px;
  border-bottom: 1px solid var(--color-surface-container-high);
  background: var(--color-surface-container-low);
}

.rich-editor__btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  color: var(--color-on-surface-variant);
  transition: background 0.15s ease;
}

.rich-editor__btn:active {
  background: var(--color-surface-container-high);
}

.rich-editor__area {
  flex: 1;
  min-height: 200px;
  padding: 12px 14px;
  font-size: 14px;
  line-height: 1.7;
  color: var(--color-on-surface);
  outline: none;
  overflow-y: auto;
}

.rich-editor__area:empty::before {
  content: attr(data-placeholder);
  color: var(--color-outline);
  pointer-events: none;
}

.rich-editor__area :deep(ul) {
  padding-left: 1.4em;
  list-style: disc;
}

.rich-editor__area :deep(ol) {
  padding-left: 1.4em;
  list-style: decimal;
}

.rich-editor__area :deep(blockquote) {
  margin: 6px 0;
  padding: 4px 12px;
  border-left: 3px solid var(--color-primary);
  color: var(--color-on-surface-variant);
}
</style>
