<script setup lang="ts">
import { computed, nextTick, onActivated, onMounted, ref, watch } from 'vue'
import ActionSheet from './ActionSheet.vue'
import { useAiChat, type AiMessage, MAX_IMAGES } from '../composables/useAiChat'
import { useKeyboardInset } from '../composables/useKeyboardInset'
import { useOverlayCompactScroll, usePageAction } from '../composables/usePageChrome'
import { toolLabel } from '../api/ai'
import { renderMarkdown } from '../utils/markdown'

const {
  messages,
  streaming,
  enabled,
  canSend,
  activeToolLabel,
  visionHint,
  historyOpen,
  conversations,
  historyLoading,
  pendingImages,
  conversationId,
  ensureReady,
  loadConversations,
  openConversation,
  startNewConversation,
  removeConversation,
  send,
  stop,
  pickImages,
  removeImage,
  confirm,
  cancel,
} = useAiChat()

const draft = ref('')
const scrollRef = ref<HTMLElement | null>(null)
const inputRef = ref<HTMLTextAreaElement | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)

const SUGGESTIONS: Array<{ text: string; icon: string }> = [
  { text: '查一下今天值得关注的新闻', icon: 'language' },
  { text: '去小红书找找钩织灵感', icon: 'travel_explore' },
  { text: '记一条喝水 250ml', icon: 'water_drop' },
  { text: '我今天喝够水了吗？', icon: 'local_cafe' },
  { text: '还有哪些待办没做完？', icon: 'check_circle' },
  { text: '帮我加个待办：明天买牛奶', icon: 'edit_note' },
  { text: '我这周都记了些什么？', icon: 'summarize' },
]

const stickToBottom = ref(true)

function onTranscriptScroll() {
  const el = scrollRef.value
  if (!el) return
  stickToBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 80
  scrolled.value = el.scrollTop > 44
}

async function scrollToBottom() {
  await nextTick()
  const el = scrollRef.value
  if (el && stickToBottom.value) el.scrollTop = el.scrollHeight
  if (el) scrolled.value = el.scrollTop > 44
}

function formatElapsed(ms: number) {
  const seconds = Math.max(1, Math.round(ms / 1000))
  return seconds < 60 ? `${seconds} 秒` : `${Math.floor(seconds / 60)} 分 ${seconds % 60} 秒`
}

function stepSummary(message: AiMessage) {
  const labels = [...new Set(message.steps.map((step) => step.label))]
  return labels.join('、')
}

function publicSources(message: AiMessage) {
  return [...new Set(message.tools)]
    .filter((name) => name === 'web_search' || name === 'search_xhs')
    .map(toolLabel)
}

const { isOpen: keyboardOpen, visualHeight } = useKeyboardInset()
const scrolled = ref(false)
/** 大标题滑走后，或键盘弹起时，留下一行可点的顶栏 */
const compactShown = computed(() => keyboardOpen.value || scrolled.value)
const hasMessages = computed(() => messages.value.length > 0)

watch(messages, scrollToBottom, { deep: true })
watch([keyboardOpen, visualHeight], () => {
  if (keyboardOpen.value) void scrollToBottom()
})

async function enterPage() {
  await ensureReady()
  void loadConversations()
  await scrollToBottom()
}

onMounted(() => {
  void enterPage()
})

onActivated(() => {
  void enterPage()
})

const PIN_STORAGE_KEY = 'shiguang.ai.pinned'

function loadPinnedIds(): Set<string> {
  try {
    const raw = localStorage.getItem(PIN_STORAGE_KEY)
    if (!raw) return new Set()
    const parsed = JSON.parse(raw) as unknown
    if (!Array.isArray(parsed)) return new Set()
    return new Set(parsed.filter((id): id is string => typeof id === 'string'))
  } catch {
    return new Set()
  }
}

const pinnedIds = ref<Set<string>>(loadPinnedIds())
const historyManaging = ref(false)

function persistPinned() {
  localStorage.setItem(PIN_STORAGE_KEY, JSON.stringify([...pinnedIds.value]))
}

function isPinned(id: string) {
  return pinnedIds.value.has(id)
}

function togglePin(id: string) {
  const next = new Set(pinnedIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  pinnedIds.value = next
  persistPinned()
}

function closeHistory() {
  historyOpen.value = false
  historyManaging.value = false
}

function onNewConversation() {
  void startNewConversation()
  closeHistory()
}

async function onOpenConversation(id: string) {
  if (historyManaging.value) return
  await openConversation(id)
  closeHistory()
}

async function onDeleteConversation(id: string) {
  const ok = await removeConversation(id)
  if (!ok) return
  if (pinnedIds.value.has(id)) {
    const next = new Set(pinnedIds.value)
    next.delete(id)
    pinnedIds.value = next
    persistPinned()
  }
}

const historyFilterChips = [
  { id: 'all', label: '全部', enabled: true },
  { id: 'starred', label: '已收藏', enabled: true },
  { id: 'craft', label: '手作编织', enabled: false },
  { id: 'food', label: '饮食', enabled: false },
  { id: 'mood', label: '情绪', enabled: false },
] as const

const historyFilter = ref<(typeof historyFilterChips)[number]['id']>('all')
const historySearch = ref('')

function openHistory() {
  historyOpen.value = true
  historySearch.value = ''
  historyFilter.value = 'all'
  historyManaging.value = false
  pinnedIds.value = loadPinnedIds()
  void loadConversations()
}

watch(historyOpen, (open) => {
  if (!open) historyManaging.value = false
})

usePageAction(() => ({
  label: '历史',
  icon: 'schedule',
  ariaLabel: '历史会话',
  onClick: openHistory,
}))
useOverlayCompactScroll(scrollRef)

const filteredConversations = computed(() => {
  const q = historySearch.value.trim().toLowerCase()
  let list = conversations.value
  if (historyFilter.value === 'starred') {
    list = list.filter((c) => pinnedIds.value.has(c.id))
  }
  if (q) {
    list = list.filter((c) => {
      const title = c.title.toLowerCase()
      const snippet = (c.snippet || '').toLowerCase()
      return title.includes(q) || snippet.includes(q)
    })
  }
  return [...list].sort((a, b) => {
    const ap = pinnedIds.value.has(a.id) ? 1 : 0
    const bp = pinnedIds.value.has(b.id) ? 1 : 0
    if (ap !== bp) return bp - ap
    return (b.updated_at || '').localeCompare(a.updated_at || '')
  })
})

const historyGroups = computed(() => {
  const buckets: Record<'today' | 'yesterday' | 'older', typeof conversations.value> = {
    today: [],
    yesterday: [],
    older: [],
  }
  for (const conv of filteredConversations.value) {
    buckets[historyBucket(conv.updated_at)].push(conv)
  }
  return (
    [
      { id: 'today', label: '今日 · TODAY', items: buckets.today },
      { id: 'yesterday', label: '昨日 · YESTERDAY', items: buckets.yesterday },
      { id: 'older', label: '更早 · EARLIER', items: buckets.older },
    ] as const
  ).filter((group) => group.items.length)
})

function historyBucket(iso: string): 'today' | 'yesterday' | 'older' {
  const then = new Date(iso)
  if (Number.isNaN(then.getTime())) return 'older'
  const startToday = new Date()
  startToday.setHours(0, 0, 0, 0)
  const startYesterday = new Date(startToday)
  startYesterday.setDate(startYesterday.getDate() - 1)
  if (then >= startToday) return 'today'
  if (then >= startYesterday) return 'yesterday'
  return 'older'
}

function groupHint(id: string, count: number) {
  if (id === 'today') return count ? `${count} 场对话` : ''
  if (id === 'yesterday') return `${count} 条档案`
  return `${count} 条`
}

function autoGrow() {
  const el = inputRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 120)}px`
}

async function submit() {
  const text = draft.value.trim()
  const hasReady = pendingImages.value.some((img) => img.status === 'ready' && img.publicUrl)
  if ((!text && !hasReady) || !canSend.value) return
  stickToBottom.value = true
  draft.value = ''
  await nextTick()
  autoGrow()
  await send(text)
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
    event.preventDefault()
    void submit()
  }
}

function useSuggestion(text: string) {
  draft.value = text
  void submit()
}

function onFiles(event: Event) {
  const input = event.target as HTMLInputElement
  if (input.files?.length) void pickImages(input.files)
  input.value = ''
}

function actionHint(message: AiMessage) {
  switch (message.actionState) {
    case 'confirmed':
      return '已确认，数据已写入'
    case 'cancelled':
      return '已取消'
    case 'failed':
      return '执行失败，可能已过期，请重新发起'
    default:
      return ''
  }
}

function timeLabel(iso: string) {
  const then = new Date(iso)
  if (Number.isNaN(then.getTime())) return ''
  const minutes = Math.floor((Date.now() - then.getTime()) / 60000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days} 天前`
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${then.getFullYear()}-${pad(then.getMonth() + 1)}-${pad(then.getDate())}`
}

const showQuickChips = computed(
  () => enabled.value && messages.value.length <= 2 && !keyboardOpen.value,
)
</script>

<template>
  <div class="ai-host">
    <section
      class="ai-panel"
      :class="{
        'ai-panel--empty': !hasMessages,
        'ai-panel--chatting': hasMessages,
        'ai-panel--keyboard': keyboardOpen,
      }"
      aria-label="助手"
    >
      <header class="ai-mini" :class="{ shown: compactShown }" :aria-hidden="!compactShown">
        <div class="ai-mini__veil" aria-hidden="true"></div>
        <div class="ai-mini__row">
          <span class="ai-mini__title">助手</span>
          <button
            type="button"
            class="press-spring relative flex h-9 items-center gap-1.5 rounded-full bg-white/78 px-3.5 shadow-sm backdrop-blur-md"
            aria-label="查看历史会话"
            @click="openHistory"
          >
            <span class="material-symbols-outlined text-[18px] text-primary">schedule</span>
            <span class="text-[13px] font-semibold tracking-[0.1px] text-on-surface">历史</span>
            <span
              v-if="conversations.length"
              class="ml-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#435E4B] px-1 text-[10px] font-semibold text-white"
            >{{ conversations.length > 99 ? '99+' : conversations.length }}</span>
          </button>
        </div>
      </header>

      <div ref="scrollRef" class="ai-panel__scroll" @scroll.passive="onTranscriptScroll">
        <header class="ai-panel__hero">
          <div class="flex items-end justify-between">
            <div class="flex flex-col">
              <span class="ai-panel__eyebrow text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--text-muted)]">Personal Archival AI</span>
              <h1 class="mt-0.5 font-display text-[30px] font-semibold leading-[38px] tracking-[-0.3px] text-on-surface">助手</h1>
            </div>
            <button
              type="button"
              class="press-spring relative flex h-9 items-center gap-1.5 rounded-full bg-white/78 px-3.5 shadow-sm backdrop-blur-md"
              aria-label="查看历史会话"
              @click="openHistory"
            >
              <span class="material-symbols-outlined text-[18px] text-primary">schedule</span>
              <span class="text-[13px] font-semibold tracking-[0.1px] text-on-surface">历史</span>
              <span
                v-if="conversations.length"
                class="ml-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#435E4B] px-1 text-[10px] font-semibold text-white"
              >{{ conversations.length > 99 ? '99+' : conversations.length }}</span>
            </button>
          </div>
        </header>
        <div v-if="!enabled" class="ai-chat__notice">
          AI 助手尚未配置，请在服务端设置 <code>AI_API_KEY</code> 后重试。
        </div>

        <div v-else-if="messages.length === 0" class="ai-chat__empty">
          <div
            class="mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-[#435E4B] text-white shadow-sm"
          >
            <span class="material-symbols-outlined text-[22px]">auto_awesome</span>
          </div>
          <h2 class="font-display text-[20px] font-medium text-on-surface">问点什么吧</h2>
          <p class="mt-1 max-w-[18rem] text-[14px] leading-relaxed text-[var(--text-muted)]">
            我能查公开网页和小红书，也能翻你的日记、待办、饮水与菜谱。
          </p>
        </div>

        <div
          v-if="messages.length"
          class="flex items-center justify-center py-1"
        >
          <div
            class="flex items-center gap-2 rounded-full bg-surface-container/60 px-3 py-1 backdrop-blur-sm"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-secondary"></span>
            <span class="text-[10px] font-semibold tracking-[0.3px] text-[var(--text-muted)]">
              今日对话
            </span>
          </div>
        </div>

        <article
          v-for="(message, index) in messages"
          :key="message.id"
          class="ai-msg"
          :class="`ai-msg--${message.role}`"
        >
          <div
            v-if="message.role === 'assistant'"
            class="mb-1.5 flex items-center gap-2 pl-1"
          >
            <div
              class="flex h-5 w-5 items-center justify-center rounded-full bg-[#435E4B] shadow-sm"
            >
              <span class="material-symbols-outlined text-[12px] text-white">auto_awesome</span>
            </div>
            <span class="text-[10px] font-medium text-[var(--text-muted)]">拾光助手</span>
          </div>

          <div
            v-if="message.role === 'assistant' && (message.steps.length || message.elapsedMs || (streaming && index === messages.length - 1 && !message.text))"
            class="ai-trace"
          >
            <button
              v-if="message.steps.length && !(streaming && index === messages.length - 1)"
              type="button"
              class="ai-trace__summary"
              @click="message.traceOpen = !message.traceOpen"
            >
              <span>{{ stepSummary(message) }}</span>
              <span v-if="message.elapsedMs"> · {{ formatElapsed(message.elapsedMs) }}</span>
            </button>
            <p
              v-else-if="message.elapsedMs && !message.steps.length"
              class="ai-trace__summary"
            >
              用时 {{ formatElapsed(message.elapsedMs) }}
            </p>
            <p
              v-else-if="streaming && index === messages.length - 1"
              class="ai-trace__now"
            >
              <span class="ai-trace__pulse" />
              {{ message.phase || activeToolLabel || '正在思考' }}
            </p>
            <ol v-if="message.traceOpen || (streaming && index === messages.length - 1 && message.steps.length)">
              <li
                v-for="step in message.steps"
                :key="step.id"
                :data-state="step.state"
              >
                {{ step.label }}
              </li>
            </ol>
          </div>

          <div
            v-if="message.text || message.error || message.action || message.attachments?.length"
            class="ai-msg__bubble"
          >
            <div v-if="message.attachments?.length" class="ai-panel__images">
              <template v-for="file in message.attachments" :key="file.file_id">
                <img
                  v-if="file.kind === 'image'"
                  class="ai-msg__attach"
                  :src="file.url"
                  :alt="file.filename || '图片'"
                />
                <a
                  v-else-if="file.url"
                  class="ai-msg__file"
                  :href="file.url"
                  :download="file.filename || '文件'"
                  target="_blank"
                  rel="noopener"
                >{{ file.filename || '下载文件' }}</a>
                <span v-else class="ai-msg__file">{{ file.filename || '文件' }}</span>
              </template>
            </div>
            <p v-if="message.text && message.role === 'user'" class="ai-msg__text">
              {{ message.text }}
            </p>
            <p
              v-else-if="message.text && message.role === 'assistant' && streaming && index === messages.length - 1"
              class="ai-msg__text ai-msg__stream"
            >
              {{ message.text }}<span class="ai-msg__caret" />
            </p>
            <div
              v-else-if="message.text"
              class="ai-msg__text ai-msg__md"
              v-html="renderMarkdown(message.text)"
            ></div>

            <div
              v-if="message.role === 'assistant' && !streaming && publicSources(message).length"
              class="ai-msg__sources"
              aria-label="回答来源"
            >
              <span class="material-symbols-outlined">verified</span>
              <span>参考了 {{ publicSources(message).join('、') }} 的本次结果</span>
            </div>

            <p v-if="message.error" class="ai-msg__error">{{ message.error }}</p>

            <div v-if="message.action" class="ai-action">
              <div class="ai-action__head">
                <span class="material-symbols-outlined">task_alt</span>
                <span>{{ message.action.title }}</span>
              </div>
              <p class="ai-action__summary">{{ message.action.summary }}</p>
              <div v-if="message.actionState === 'pending'" class="ai-action__buttons">
                <button type="button" class="ai-action__cancel" @click="cancel(message)">
                  取消
                </button>
                <button type="button" class="ai-action__confirm" @click="confirm(message)">
                  确认写入
                </button>
              </div>
              <p v-else class="ai-action__hint">{{ actionHint(message) }}</p>
            </div>

            <p v-if="message.tools.length && !message.steps.length" class="ai-msg__tools">
              <span v-for="name in message.tools" :key="name" class="ai-msg__tool">
                {{ toolLabel(name) }}
              </span>
            </p>
          </div>
        </article>

        <!-- Quick action chips -->
        <div
          v-if="showQuickChips"
          class="no-scrollbar -mx-1 flex items-center gap-2 overflow-x-auto px-1 py-1"
        >
          <button
            v-for="item in SUGGESTIONS"
            :key="item.text"
            type="button"
            class="press-spring flex h-8 shrink-0 items-center gap-1.5 rounded-full bg-[var(--warm-tint)] px-3.5 text-primary shadow-sm"
            @click="useSuggestion(item.text)"
          >
            <span class="material-symbols-outlined text-[15px] text-secondary">{{ item.icon }}</span>
            <span class="text-[12px] font-medium">{{ item.text }}</span>
          </button>
        </div>
      </div>

      <footer
        class="ai-panel__composer"
        :class="{
          'ai-panel__composer--raised': !hasMessages && !keyboardOpen,
          'ai-panel__composer--docked': hasMessages || keyboardOpen,
        }"
      >
        <div v-if="pendingImages.length" class="ai-panel__images">
          <div v-for="img in pendingImages" :key="img.id" class="ai-panel__image">
            <img v-if="img.isImage && img.previewUrl" :src="img.previewUrl" alt="待发送图片" />
            <span v-else class="ai-msg__file">{{ img.name }}</span>
            <span
              v-if="img.status === 'uploading'"
              class="ai-panel__image-badge"
            >上传中</span>
            <span v-else-if="img.status === 'error'" class="ai-panel__image-badge">
              上传失败
            </span>
            <button
              type="button"
              class="ai-panel__image-remove"
              aria-label="移除图片"
              @click="removeImage(img.id)"
            >
              <span class="material-symbols-outlined">close</span>
            </button>
          </div>
        </div>
        <p v-if="visionHint" class="ai-panel__hint">{{ visionHint }}</p>

        <div class="ai-composer-pill">
          <input
            ref="fileInputRef"
            type="file"
            accept="image/*,.txt,.md,.csv,.pdf,text/plain,text/markdown,text/csv,application/pdf"
            multiple
            class="hidden"
            @change="onFiles"
          />
          <div class="flex shrink-0 items-center gap-0.5 pl-0.5">
            <button
              type="button"
              class="press-spring flex h-9 w-9 items-center justify-center rounded-full text-[var(--text-muted)] transition-colors hover:text-primary"
              aria-label="添加图片附件"
              :disabled="pendingImages.length >= MAX_IMAGES"
              @click="fileInputRef?.click()"
            >
              <span class="material-symbols-outlined text-[20px]">add_photo_alternate</span>
            </button>
            <button
              type="button"
              class="flex h-9 w-9 items-center justify-center rounded-full text-[var(--text-muted)] opacity-45"
              aria-label="语音输入暂未开放"
              disabled
            >
              <span class="material-symbols-outlined text-[20px]">mic</span>
            </button>
          </div>
          <textarea
            ref="inputRef"
            v-model="draft"
            class="ai-panel__input"
            rows="1"
            placeholder="询问拾光助手或轻诉日常..."
            :disabled="!enabled"
            @input="autoGrow"
            @keydown="onKeydown"
          ></textarea>
          <button
            v-if="streaming"
            type="button"
            class="ai-panel__send"
            aria-label="停止生成"
            @click="stop"
          >
            <span class="material-symbols-outlined text-[19px]">stop_circle</span>
          </button>
          <button
            v-else
            type="button"
            class="ai-panel__send"
            aria-label="发送"
            :disabled="(!draft.trim() && !pendingImages.some((img) => img.status === 'ready')) || !canSend"
            @click="submit"
          >
            <span class="material-symbols-outlined text-[19px]">arrow_upward</span>
          </button>
        </div>
      </footer>
    </section>

    <ActionSheet v-model:open="historyOpen" aria-label="历史记录" fixed-height expandable>
      <div class="ai-history">
        <header class="ai-history__head">
          <div class="ai-history__head-titles">
            <h2 class="ai-history__headline">历史记录</h2>
            <span class="ai-history__badge">{{ conversations.length }} 场时光对话</span>
          </div>
          <div class="ai-history__head-actions">
            <button type="button" class="ai-history__new" @click="onNewConversation">
              <span class="material-symbols-outlined">add</span>
              <span>新对话</span>
            </button>
            <button
              type="button"
              class="ai-history__icon-btn"
              :class="{ 'ai-history__icon-btn--on': historyManaging }"
              :aria-pressed="historyManaging"
              aria-label="整理历史"
              @click="historyManaging = !historyManaging"
            >
              <span class="material-symbols-outlined">checklist</span>
            </button>
            <button
              type="button"
              class="ai-history__icon-btn"
              aria-label="关闭"
              @click="closeHistory"
            >
              <span class="material-symbols-outlined">close</span>
            </button>
          </div>
        </header>

        <div class="ai-history__toolbar">
          <div class="ai-history__search">
            <span class="material-symbols-outlined ai-history__search-icon">search</span>
            <input
              v-model="historySearch"
              type="search"
              class="ai-history__search-input"
              placeholder="搜索标题或摘要…"
              enterkeyhint="search"
            />
            <button
              type="button"
              class="ai-history__mic"
              disabled
              title="语音搜索即将上线"
              aria-label="语音搜索（暂未开放）"
            >
              <span class="material-symbols-outlined">mic</span>
            </button>
          </div>

          <div class="ai-history__chips" role="tablist" aria-label="历史筛选">
            <button
              v-for="chip in historyFilterChips"
              :key="chip.id"
              type="button"
              role="tab"
              class="ai-history__chip"
              :class="{ 'ai-history__chip--active': historyFilter === chip.id }"
              :disabled="!chip.enabled"
              :aria-selected="historyFilter === chip.id"
              :title="chip.enabled ? undefined : '即将上线'"
              @click="chip.enabled && (historyFilter = chip.id)"
            >
              {{ chip.label }}
            </button>
          </div>
        </div>

        <div class="ai-history__list">
          <p v-if="historyLoading && !conversations.length" class="ai-history__empty">加载中…</p>
          <p v-else-if="conversations.length === 0" class="ai-history__empty">
            还没有历史会话
          </p>
          <p v-else-if="historyGroups.length === 0" class="ai-history__empty">
            {{ historyFilter === 'starred' ? '还没有收藏的对话' : '没有匹配的对话' }}
          </p>
          <section v-for="group in historyGroups" :key="group.id" class="ai-history__group">
            <div class="ai-history__label-row">
              <h3 class="ai-history__label">{{ group.label }}</h3>
              <span class="ai-history__label-hint">{{ groupHint(group.id, group.items.length) }}</span>
            </div>
            <div class="ai-history__cards">
              <article
                v-for="conv in group.items"
                :key="conv.id"
                class="ai-history__card press-spring"
                :class="{
                  'ai-history__card--active': conv.id === conversationId,
                  'ai-history__card--pinned': isPinned(conv.id),
                }"
                role="button"
                tabindex="0"
                @click="onOpenConversation(conv.id)"
                @keydown.enter.prevent="onOpenConversation(conv.id)"
              >
                <div class="ai-history__card-top">
                  <div class="ai-history__card-title-row">
                    <span
                      v-if="conv.id === conversationId"
                      class="ai-history__live-dot"
                      aria-hidden="true"
                    />
                    <span
                      v-else-if="isPinned(conv.id)"
                      class="material-symbols-outlined ai-history__pin-mark"
                      aria-hidden="true"
                    >push_pin</span>
                    <h4 class="ai-history__card-title">{{ conv.title }}</h4>
                  </div>
                  <span
                    v-if="conv.id === conversationId"
                    class="ai-history__focus"
                  >当前聚焦</span>
                  <span v-else class="ai-history__card-time">{{ timeLabel(conv.updated_at) }}</span>
                </div>

                <div class="ai-history__card-meta">
                  <span>{{ conv.id === conversationId ? '进行中' : `共 ${conv.turns} 轮对话` }}</span>
                  <span v-if="isPinned(conv.id)" class="ai-history__meta-tag">已收藏</span>
                </div>

                <p v-if="conv.snippet" class="ai-history__card-snippet">{{ conv.snippet }}</p>
                <p v-else class="ai-history__card-snippet ai-history__card-snippet--muted">
                  暂无摘要
                </p>

                <div class="ai-history__card-actions">
                  <button
                    v-if="historyManaging"
                    type="button"
                    class="ai-history__danger"
                    aria-label="删除会话"
                    @click.stop="onDeleteConversation(conv.id)"
                  >
                    <span class="material-symbols-outlined">delete</span>
                    删除
                  </button>
                  <template v-else>
                    <button
                      type="button"
                      class="ai-history__pin"
                      :class="{ 'ai-history__pin--on': isPinned(conv.id) }"
                      :aria-pressed="isPinned(conv.id)"
                      :aria-label="isPinned(conv.id) ? '取消收藏' : '收藏'"
                      @click.stop="togglePin(conv.id)"
                    >
                      <span class="material-symbols-outlined">
                        {{ isPinned(conv.id) ? 'bookmark' : 'bookmark_border' }}
                      </span>
                    </button>
                    <span class="material-symbols-outlined ai-history__chevron">chevron_right</span>
                  </template>
                </div>
              </article>
            </div>
          </section>
        </div>

        <div class="ai-history__manage">
          <p class="ai-history__manage-hint">会话保存在云端约 30 天 · 本地加密归档即将上线</p>
          <div class="ai-history__manage-row">
            <button type="button" class="ai-history__manage-btn" disabled title="即将上线">
              <span class="material-symbols-outlined">markdown</span>
              导出 MD
            </button>
            <button type="button" class="ai-history__manage-btn" disabled title="即将上线">
              <span class="material-symbols-outlined">data_object</span>
              导出 JSON
            </button>
            <button type="button" class="ai-history__manage-btn" disabled title="即将上线">
              <span class="material-symbols-outlined">cleaning_services</span>
              清理闲聊
            </button>
          </div>
        </div>
      </div>
    </ActionSheet>
  </div>
</template>

<style scoped>
.ai-host {
  position: relative;
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  min-height: 0;
  width: 100%;
}

.ai-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  min-height: 0;
  overflow: hidden;
  background: #f5f5f7;
}

.ai-mini {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  z-index: 40;
  height: calc(72px + var(--safe-top));
  padding: calc(var(--safe-top) + 8px) 20px 0;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.22s var(--ease-spring);
}

.ai-mini.shown {
  opacity: 1;
}

.ai-mini__veil {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: linear-gradient(180deg, #f5f5f7 0%, rgba(245, 245, 247, 0.92) 52%, rgba(245, 245, 247, 0) 100%);
  backdrop-filter: blur(16px) saturate(160%);
  -webkit-backdrop-filter: blur(16px) saturate(160%);
  mask-image: linear-gradient(to bottom, #000 0%, #000 58%, transparent 100%);
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, #000 58%, transparent 100%);
}

.ai-mini__row {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 36px;
  pointer-events: auto;
}

.ai-mini__title {
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 600;
  line-height: 28px;
  letter-spacing: -0.3px;
  color: var(--color-on-surface);
}

.ai-panel__hero {
  padding: calc(var(--safe-top) + 4px) 4px 0;
}

.ai-panel--keyboard .ai-panel__hero {
  display: none;
}

.ai-panel--keyboard .ai-panel__scroll {
  padding-top: calc(52px + var(--safe-top));
}

.ai-panel__scroll {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
  padding: 0.5rem 1rem 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 1.15rem;
}

.ai-chat__notice {
  margin: auto;
  max-width: 20rem;
  text-align: center;
  color: var(--color-on-surface-variant);
  font-size: 0.875rem;
  line-height: 1.6;
}

.ai-chat__empty {
  margin: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.35rem;
  padding: 2rem 1rem 0.5rem;
  text-align: center;
}

.ai-msg {
  display: flex;
  flex-direction: column;
  max-width: 92%;
}

.ai-msg--user {
  align-self: flex-end;
  align-items: flex-end;
  max-width: 86%;
}

.ai-msg--assistant {
  align-self: flex-start;
  align-items: flex-start;
  max-width: min(94%, 44rem);
}

.ai-msg__bubble {
  border-radius: 20px;
  padding: 1rem 1.05rem;
  font-size: 0.9375rem;
  line-height: 1.72;
  box-shadow: 0 1px 2px rgba(28, 29, 27, 0.04);
}

.ai-msg--user .ai-msg__bubble {
  background: #435e4b;
  color: #ffffff;
  border-bottom-right-radius: 6px;
}

.ai-msg--assistant .ai-msg__bubble {
  background: #ffffff;
  color: var(--color-on-surface);
  border-bottom-left-radius: 6px;
  border: 1px solid rgba(67, 94, 75, 0.07);
  box-shadow:
    0 1px 2px rgba(28, 29, 27, 0.03),
    0 8px 24px rgba(28, 29, 27, 0.035);
}

.ai-msg__text {
  white-space: pre-wrap;
  word-break: break-word;
}

.ai-msg__md {
  white-space: normal;
}

.ai-msg__md :deep(> :first-child) {
  margin-top: 0;
}

.ai-msg__md :deep(> :last-child) {
  margin-bottom: 0;
}

.ai-msg__md :deep(p) {
  margin: 0 0 0.65rem;
}

.ai-msg__md :deep(h3),
.ai-msg__md :deep(h4),
.ai-msg__md :deep(h5),
.ai-msg__md :deep(h6) {
  margin: 1rem 0 0.4rem;
  font-size: 1rem;
  font-weight: 650;
  line-height: 1.4;
  letter-spacing: -0.01em;
}

.ai-msg__md :deep(ul),
.ai-msg__md :deep(ol) {
  margin: 0 0 0.7rem;
  padding-left: 1.3rem;
}

.ai-msg__md :deep(li) {
  margin: 0.25rem 0;
  padding-left: 0.1rem;
}

.ai-msg__md :deep(strong) {
  font-weight: 600;
  color: #435e4b;
}

.ai-msg--user .ai-msg__md :deep(strong) {
  color: #ffffff;
}

.ai-msg__md :deep(code) {
  padding: 0.1em 0.35em;
  border-radius: 0.25rem;
  background: var(--color-surface-variant);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.875em;
}

.ai-msg__md :deep(pre) {
  margin: 0 0 0.5rem;
  padding: 0.6rem 0.7rem;
  border-radius: 0.5rem;
  background: var(--color-surface-variant);
  overflow-x: auto;
}

.ai-msg__md :deep(pre code) {
  padding: 0;
  background: none;
}

.ai-msg__md :deep(blockquote) {
  margin: 0 0 0.5rem;
  padding-left: 0.7rem;
  border-left: 3px solid var(--color-outline-variant);
  color: var(--color-on-surface-variant);
}

.ai-msg__md :deep(hr) {
  margin: 0.6rem 0;
  border: none;
  border-top: 1px solid var(--color-outline-variant);
}

.ai-msg__md :deep(a) {
  color: #435e4b;
  font-weight: 600;
  text-decoration: underline;
  text-decoration-color: color-mix(in srgb, #435e4b 35%, transparent);
  text-decoration-thickness: 1px;
  text-underline-offset: 3px;
  overflow-wrap: anywhere;
}

.ai-msg__stream {
  white-space: pre-wrap;
}

.ai-msg__caret {
  display: inline-block;
  width: 0.45rem;
  height: 1em;
  margin-left: 1px;
  vertical-align: text-bottom;
  border-radius: 1px;
  background: #435e4b;
  animation: ai-caret 1s steps(1) infinite;
}

@keyframes ai-caret {
  50% { opacity: 0; }
}

.ai-trace {
  margin: 0 0 0.35rem 1.75rem;
  color: var(--color-on-surface-variant);
  font-size: 0.75rem;
}

.ai-trace__now,
.ai-trace__summary {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  color: var(--color-on-surface-variant);
  font-size: 0.75rem;
}

.ai-trace__now {
  width: fit-content;
  min-height: 28px;
  padding: 0.25rem 0.65rem;
  border: 1px solid rgba(67, 94, 75, 0.1);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.7);
  box-shadow: 0 2px 10px rgba(28, 29, 27, 0.035);
}

.ai-trace__summary {
  border: 0;
  background: none;
  padding: 0;
  cursor: pointer;
}

.ai-trace ol {
  margin: 0.25rem 0 0;
  padding: 0;
  list-style: none;
}

.ai-trace li {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  line-height: 1.5;
}

.ai-trace li::before {
  content: '';
  width: 0.4rem;
  height: 0.4rem;
  border-radius: 999px;
  background: #435e4b;
}

.ai-trace li[data-state='running']::before {
  animation: ai-caret 1s steps(1) infinite;
}

.ai-trace__pulse {
  width: 0.4rem;
  height: 0.4rem;
  border-radius: 999px;
  background: #435e4b;
  animation: ai-caret 1s steps(1) infinite;
}

.ai-msg__error {
  margin-top: 0.25rem;
  color: var(--color-error);
  font-size: 0.8125rem;
}

.ai-msg__sources {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  margin-top: 0.75rem;
  padding-top: 0.65rem;
  border-top: 1px solid rgba(67, 94, 75, 0.1);
  color: var(--text-muted);
  font-size: 0.6875rem;
  line-height: 1.4;
}

.ai-msg__sources .material-symbols-outlined {
  flex-shrink: 0;
  color: #435e4b;
  font-size: 0.9rem;
}

.ai-msg__tools {
  margin-top: 0.5rem;
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}

.ai-msg__tool {
  border-radius: 999px;
  background: color-mix(in srgb, #435e4b 12%, transparent);
  padding: 0.1rem 0.5rem;
  font-size: 0.6875rem;
  color: #435e4b;
}

.ai-action {
  margin-top: 0.65rem;
  border-radius: 0.875rem;
  background: var(--color-surface-container-low);
  padding: 0.85rem;
}

.ai-action__head {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-on-surface);
}

.ai-action__head .material-symbols-outlined {
  font-size: 1.125rem;
  color: #435e4b;
}

.ai-action__summary {
  margin-top: 0.3rem;
  font-size: 0.8125rem;
  color: var(--color-on-surface-variant);
}

.ai-action__buttons {
  margin-top: 0.7rem;
  display: flex;
  gap: 0.5rem;
}

.ai-action__cancel,
.ai-action__confirm {
  flex: 1;
  border-radius: 12px;
  padding: 0.5rem 0;
  font-size: 0.8125rem;
  font-weight: 600;
}

.ai-action__cancel {
  border: 0.5px solid #c8d1c0;
  background: rgba(255, 255, 255, 0.85);
  color: #435e4b;
}

.ai-action__confirm {
  background: #435e4b;
  color: #ffffff;
}

.ai-action__hint {
  margin-top: 0.5rem;
  font-size: 0.75rem;
  color: var(--color-on-surface-variant);
}

.ai-panel__composer {
  flex-shrink: 0;
  padding: 0.5rem 1rem calc(0.75rem + env(safe-area-inset-bottom, 0px));
  background: transparent;
  transition: padding 0.28s var(--ease-spring);
}

/* 空会话：输入条略抬高，贴近视觉中下部 */
.ai-panel__composer--raised {
  padding-bottom: calc(2.25rem + env(safe-area-inset-bottom, 0px));
}

/* 有对话或键盘弹起：贴底，聊天区向上让位 */
.ai-panel__composer--docked {
  padding-bottom: calc(0.35rem + env(safe-area-inset-bottom, 0px));
}

.ai-panel--keyboard .ai-panel__composer {
  padding-bottom: 0.5rem;
  transition: none;
}

.ai-composer-pill {
  display: flex;
  align-items: flex-end;
  gap: 0.35rem;
  min-height: 54px;
  padding: 0.35rem 0.45rem 0.35rem 0.35rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.78);
  backdrop-filter: blur(28px) saturate(190%);
  -webkit-backdrop-filter: blur(28px) saturate(190%);
  box-shadow:
    0 8px 32px rgba(28, 29, 27, 0.08),
    0 2px 8px rgba(28, 29, 27, 0.04);
  border: 0.5px solid rgba(255, 255, 255, 0.65);
}

.ai-panel__images {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 0.5rem;
}

.ai-panel__image {
  position: relative;
  height: 4rem;
  width: 4rem;
  border-radius: 0.75rem;
  overflow: hidden;
  background: var(--color-surface-container);
}

.ai-panel__image img,
.ai-msg__attach {
  height: 100%;
  width: 100%;
  object-fit: cover;
}

.ai-msg__attach {
  height: 4rem;
  width: 4rem;
  border-radius: 0.75rem;
}

.ai-msg__file {
  display: flex;
  align-items: center;
  height: 4rem;
  max-width: 12rem;
  padding: 0 0.75rem;
  border-radius: 0.75rem;
  background: var(--color-surface-container);
  color: inherit;
  font-size: 0.75rem;
  line-height: 1.3;
  overflow: hidden;
  text-decoration: none;
}

a.ai-msg__file {
  color: var(--color-primary);
}

.ai-panel__image-badge {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.6875rem;
  color: var(--color-on-surface);
  background: rgba(0, 0, 0, 0.45);
}

.ai-panel__image-remove {
  position: absolute;
  top: 0.15rem;
  right: 0.15rem;
  display: flex;
  height: 1.25rem;
  width: 1.25rem;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
}

.ai-panel__image-remove .material-symbols-outlined {
  font-size: 0.875rem;
}

.ai-panel__hint {
  margin-bottom: 0.4rem;
  font-size: 0.75rem;
  color: var(--color-on-surface-variant);
}

.ai-panel__input {
  flex: 1;
  resize: none;
  max-height: 120px;
  min-height: 2.25rem;
  border: none;
  outline: none;
  background: transparent;
  padding: 0.55rem 0.35rem;
  font-size: 16px;
  line-height: 1.5;
  color: var(--color-on-surface);
}

.ai-panel__input::placeholder {
  color: color-mix(in srgb, var(--text-muted) 60%, transparent);
}

.ai-panel__input:focus {
  box-shadow: none;
}

.ai-panel__send {
  display: flex;
  height: 2.5rem;
  width: 2.5rem;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: #2c4635;
  color: #ffffff;
  box-shadow: 0 2px 8px rgba(44, 70, 53, 0.25);
  transition: opacity 0.2s ease, transform var(--spring-response) var(--ease-spring);
}

.ai-panel__send:active {
  transform: scale(0.95);
}

.ai-panel__send:disabled {
  opacity: 0.4;
}

.ai-history {
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  min-height: 0;
  height: 100%;
}

.ai-history__head {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 2px 0 10px;
}

.ai-history__head-titles {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.ai-history__headline {
  margin: 0;
  font-family: 'Newsreader', Georgia, serif;
  font-size: 22px;
  font-weight: 600;
  letter-spacing: -0.02em;
  color: var(--color-on-surface);
  line-height: 1.15;
}

.ai-history__badge {
  flex-shrink: 0;
  border-radius: 999px;
  background: var(--color-surface-container-high, #e8e6e1);
  padding: 2px 8px;
  font-size: 10px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
}

.ai-history__head-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.ai-history__toolbar {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-history__new {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.25rem;
  border-radius: 999px;
  background: #435e4b;
  padding: 0.4rem 0.85rem;
  font-size: 0.75rem;
  font-weight: 600;
  color: #ffffff;
  box-shadow: 0 1px 4px rgba(44, 70, 53, 0.18);
}

.ai-history__new:active {
  opacity: 0.9;
  transform: scale(0.97);
}

.ai-history__new .material-symbols-outlined {
  font-size: 1rem;
}

.ai-history__icon-btn {
  display: flex;
  height: 32px;
  width: 32px;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: var(--color-surface-container-high, #e8e6e1);
  color: var(--color-on-surface-variant);
}

.ai-history__icon-btn:active {
  transform: scale(0.9);
}

.ai-history__icon-btn--on {
  background: color-mix(in srgb, #435e4b 18%, transparent);
  color: #435e4b;
}

.ai-history__icon-btn .material-symbols-outlined {
  font-size: 18px;
}

.ai-history__search {
  display: flex;
  align-items: center;
  gap: 8px;
  border-radius: 999px;
  background: var(--color-surface-container-low);
  padding: 8px 10px 8px 12px;
}

.ai-history__search-icon {
  font-size: 18px;
  color: var(--color-outline);
}

.ai-history__search-input {
  flex: 1;
  min-width: 0;
  background: transparent;
  border: none;
  outline: none;
  font-size: 13px;
  color: var(--color-on-surface);
}

.ai-history__mic {
  display: flex;
  height: 28px;
  width: 28px;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  color: var(--color-outline);
  opacity: 0.42;
}

.ai-history__chips {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  scrollbar-width: none;
  padding-bottom: 2px;
}

.ai-history__chips::-webkit-scrollbar {
  display: none;
}

.ai-history__chip {
  flex-shrink: 0;
  border-radius: 999px;
  background: var(--color-surface-container);
  padding: 6px 12px;
  font-size: 11px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
}

.ai-history__chip--active {
  background: #435e4b;
  color: #fff;
}

.ai-history__chip:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

.ai-history__list {
  margin-top: 12px;
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding-bottom: 0.5rem;
}

.ai-history__empty {
  padding: 1rem 0.25rem;
  font-size: 0.8125rem;
  color: var(--color-on-surface-variant);
  text-align: center;
}

.ai-history__label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin: 0 4px 8px;
}

.ai-history__label {
  margin: 0;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text-muted);
}

.ai-history__label-hint {
  font-size: 10px;
  font-weight: 500;
  color: var(--text-muted);
}

.ai-history__cards {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-history__card {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  border-radius: 16px;
  background: #fff;
  padding: 14px 14px 12px;
  text-align: left;
  box-shadow: 0 1px 4px rgba(28, 29, 27, 0.06);
  cursor: pointer;
}

.ai-history__card--active {
  box-shadow:
    0 0 0 1px color-mix(in srgb, #435e4b 28%, transparent),
    0 4px 14px rgba(28, 29, 27, 0.08);
}

.ai-history__card--pinned:not(.ai-history__card--active) {
  box-shadow: 0 2px 8px rgba(28, 29, 27, 0.07);
}

.ai-history__card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 4px;
}

.ai-history__card-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.ai-history__live-dot {
  flex-shrink: 0;
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #435e4b;
  box-shadow: 0 0 0 3px color-mix(in srgb, #435e4b 18%, transparent);
}

.ai-history__pin-mark {
  flex-shrink: 0;
  font-size: 16px;
  color: #435e4b;
  font-variation-settings: 'FILL' 1;
}

.ai-history__card-title {
  margin: 0;
  min-width: 0;
  font-family: 'Newsreader', Georgia, serif;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--color-on-surface);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-history__focus {
  flex-shrink: 0;
  border-radius: 999px;
  background: var(--color-secondary-container, #c5e8cc);
  padding: 2px 8px;
  font-size: 10px;
  font-weight: 600;
  color: #2f4d39;
}

.ai-history__card-time {
  flex-shrink: 0;
  font-size: 10px;
  font-weight: 500;
  color: var(--text-muted);
  padding-top: 2px;
}

.ai-history__card-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 500;
  color: var(--text-muted);
}

.ai-history__meta-tag {
  color: #435e4b;
  font-weight: 600;
}

.ai-history__card-snippet {
  margin: 0 0 8px;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  font-size: 13px;
  line-height: 1.45;
  color: var(--color-on-surface-variant);
}

.ai-history__card-snippet--muted {
  color: var(--text-muted);
  opacity: 0.7;
}

.ai-history__card-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
  margin-top: auto;
}

.ai-history__pin {
  display: flex;
  height: 32px;
  width: 32px;
  align-items: center;
  justify-content: center;
  color: var(--color-outline);
}

.ai-history__pin--on {
  color: #435e4b;
}

.ai-history__pin .material-symbols-outlined {
  font-size: 18px;
}

.ai-history__pin--on .material-symbols-outlined {
  font-variation-settings: 'FILL' 1;
}

.ai-history__chevron {
  font-size: 18px;
  color: var(--color-outline-variant);
}

.ai-history__danger {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border-radius: 10px;
  background: color-mix(in srgb, #ffdad6 70%, #fff);
  padding: 6px 10px;
  font-size: 11px;
  font-weight: 600;
  color: #93000a;
}

.ai-history__danger .material-symbols-outlined {
  font-size: 16px;
}

.ai-history__manage {
  flex-shrink: 0;
  margin-top: 8px;
  padding-top: 10px;
  border-top: 1px solid color-mix(in srgb, var(--color-outline-variant) 70%, transparent);
}

.ai-history__manage-hint {
  margin-bottom: 8px;
  font-size: 10px;
  font-weight: 500;
  color: var(--text-muted);
  text-align: center;
}

.ai-history__manage-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
}

.ai-history__manage-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  border-radius: 12px;
  background: var(--color-surface-container-low);
  padding: 8px 4px;
  font-size: 10px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
  opacity: 0.45;
  cursor: not-allowed;
}

.ai-history__manage-btn .material-symbols-outlined {
  font-size: 18px;
}

@media (prefers-reduced-motion: reduce) {
  .ai-mini {
    transition: opacity 0.2s ease;
  }
}

@media (prefers-reduced-transparency: reduce) {
  .ai-mini__veil {
    background: linear-gradient(180deg, #f5f5f7 0%, #f5f5f7 70%, rgba(245, 245, 247, 0) 100%);
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }

  .ai-composer-pill {
    background: #ffffff;
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }
}
</style>
