<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { useSearchHistory } from '../composables/useSearchHistory'

/**
 * 搜索玻璃蒙版（小红书风格）：
 * 点击搜索框后停留在原页面，玻璃蒙版覆盖内容，输入关键词点击「搜索」才进入搜索页。
 * - 顶部：搜索输入框（自动聚焦）+ 搜索 / 取消
 * - 下方：历史搜索词胶囊（可点击直搜、可清空）
 */

const props = defineProps<{
  open: boolean
  module: 'crochet' | 'recipe'
  placeholder?: string
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'search', keyword: string): void
}>()

const { history, record, clear, reload } = useSearchHistory(props.module)

const keyword = ref('')
const inputRef = ref<HTMLInputElement | null>(null)
/** 遮罩层从顶部菜单栏下方开始，保留顶部菜单栏 */
const topOffset = ref(64)

function measureTopOffset() {
  const bar = document.querySelector('[data-app-topbar]')
  if (bar) topOffset.value = bar.getBoundingClientRect().bottom
}

watch(
  () => props.open,
  async (isOpen) => {
    if (!isOpen) return
    reload() // 保持与搜索页记录的历史词一致
    measureTopOffset()
    keyword.value = ''
    await nextTick()
    inputRef.value?.focus()
  },
)

function submit() {
  const kw = keyword.value.trim()
  if (!kw) return
  record(kw)
  emit('search', kw)
}

function pick(word: string) {
  record(word)
  emit('search', word)
}

function cancel() {
  emit('update:open', false)
}
</script>

<template>
  <Teleport to="body">
    <Transition name="overlay-fade">
      <div
        v-if="open"
        class="search-overlay"
        :style="{ top: topOffset + 'px' }"
        role="dialog"
        aria-modal="true"
        aria-label="搜索"
        @touchmove.prevent
      >
        <div class="search-overlay__panel">
          <!-- 搜索输入 -->
          <div class="flex items-center gap-2">
            <div class="flex h-12 min-w-0 flex-1 items-center gap-2 rounded-full border border-surface-container-highest bg-surface px-4 shadow-sm focus-within:border-primary">
              <span class="material-symbols-outlined shrink-0 text-[20px] text-outline">search</span>
              <input
                ref="inputRef"
                v-model="keyword"
                class="h-full min-w-0 flex-1 bg-transparent text-sm text-on-surface outline-none placeholder:text-outline"
                :placeholder="placeholder"
                enterkeyhint="search"
                @keyup.enter="submit"
              />
              <button
                v-if="keyword"
                class="shrink-0 text-outline hover:text-on-surface-variant"
                aria-label="清空"
                @click="keyword = ''"
              >
                <span class="material-symbols-outlined text-[18px]">close</span>
              </button>
            </div>
            <button
              type="button"
              class="shrink-0 rounded-full bg-primary px-4 py-2.5 text-sm font-semibold text-on-primary transition-transform active:scale-95"
              :disabled="!keyword.trim()"
              @click="submit"
            >
              搜索
            </button>
            <button
              type="button"
              class="shrink-0 px-1 text-sm font-medium text-on-surface-variant"
              @click="cancel"
            >
              取消
            </button>
          </div>

          <!-- 历史搜索词 -->
          <div v-if="!keyword && history.length" class="mt-6">
            <div class="mb-3 flex items-center justify-between">
              <p class="text-xs font-semibold uppercase tracking-wider text-on-surface-variant">
                最近搜索
              </p>
              <button
                type="button"
                class="text-xs text-outline hover:text-on-surface-variant"
                @click="clear"
              >
                清空
              </button>
            </div>
            <div class="flex flex-wrap gap-2">
              <button
                v-for="word in history"
                :key="word"
                type="button"
                class="rounded-full bg-surface px-3.5 py-1.5 text-sm text-on-surface-variant shadow-sm transition-all hover:bg-surface-container-high active:scale-95"
                @click="pick(word)"
              >
                {{ word }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.search-overlay {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 90;
  background: rgba(248, 250, 241, 0.42);
  backdrop-filter: blur(18px) saturate(1.3);
  -webkit-backdrop-filter: blur(18px) saturate(1.3);
  display: flex;
  justify-content: center;
}

.search-overlay__panel {
  width: 100%;
  max-width: 640px;
  padding: 16px 20px;
}

.overlay-fade-enter-active,
.overlay-fade-leave-active {
  transition: opacity 0.22s ease;
}

.overlay-fade-enter-from,
.overlay-fade-leave-to {
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .overlay-fade-enter-active,
  .overlay-fade-leave-active {
    transition: none;
  }
}
</style>
