<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  diaryMoodOptions,
  periodFlowOptions,
  periodPainOptions,
} from '../config/journal'
import { formatRecordSummary, formatRecordTitle, metaForKind, useJournal } from '../composables/useJournal'
import { useSwipeBack } from '../composables/useSwipeBack'
import { looksLikeHtml, sanitizeHtml, stripHtmlTags } from '../utils/text'
import type { DiaryPayload, IntimacyPayload, PeriodPayload } from '../types'

defineOptions({ name: 'JournalEntryDetailView' })

const route = useRoute()
const router = useRouter()
const { getRecord, removeRecord, loadRecord } = useJournal()

/** iOS 式左缘右滑返回 */
const { style: swipeStyle, handlers: swipeHandlers } = useSwipeBack(() => router.back())

const record = computed(() => getRecord(String(route.params.id)))
const loadingDetail = ref(false)

const displayTitle = computed(() => (record.value ? formatRecordTitle(record.value) : ''))
const displaySummary = computed(() => (record.value ? formatRecordSummary(record.value) : ''))

const diaryPayload = computed(() => record.value?.payload as DiaryPayload | undefined)
const periodPayload = computed(() => record.value?.payload as PeriodPayload | undefined)
const intimacyPayload = computed(() => record.value?.payload as IntimacyPayload | undefined)

/** 富文本正文（保存前已清洗，展示时再兜底一次） */
const diaryContent = computed(() => {
  const raw = diaryPayload.value?.content || ''
  return looksLikeHtml(raw) ? sanitizeHtml(raw) : raw
})

const moodLabel = computed(() => {
  const mood = diaryPayload.value?.mood
  return diaryMoodOptions.find((m) => m.id === mood)
})

const flowLabel = computed(() =>
  periodFlowOptions.find((f) => f.id === periodPayload.value?.flow)?.label,
)
const painLabel = computed(() =>
  periodPainOptions.find((p) => p.id === periodPayload.value?.pain)?.label,
)

/** 类型芯片文案：日记用「随记 · 日记」，其余用 metaForKind */
const kindChipLabel = computed(() => {
  if (!record.value) return ''
  const meta = metaForKind(record.value.kind)
  return record.value.kind === 'diary' ? `随记 · ${meta.label}` : meta.label
})

const isCustomNote = computed(() => String(record.value?.kind ?? '').startsWith('ct_'))

const customContent = computed(() => {
  const payload = record.value?.payload as { content?: string } | undefined
  return payload?.content || displaySummary.value || ''
})

const wordCount = computed(() => {
  if (record.value?.kind === 'diary') {
    return stripHtmlTags(diaryContent.value || '').replace(/\s/g, '').length
  }
  if (isCustomNote.value) {
    return stripHtmlTags(customContent.value || '').replace(/\s/g, '').length
  }
  return 0
})

/** 主卡片标题：日记包书名号 */
const cardTitle = computed(() => {
  if (!record.value) return ''
  if (record.value.kind === 'diary') {
    const raw = record.value.title?.trim()
    if (raw) return `《${raw}》`
  }
  return displayTitle.value
})

const dateRowLabel = computed(() => {
  const key = record.value?.date
  if (!key) return ''
  const d = new Date(`${key}T12:00:00`)
  if (Number.isNaN(d.getTime())) return key
  const week = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 ${week[d.getDay()]}`
})

const timeLabel = computed(() => record.value?.time?.trim() || '')

async function remove() {
  if (!record.value) return
  await removeRecord(record.value.id)
  router.back()
}

onMounted(async () => {
  loadingDetail.value = true
  try {
    await loadRecord(String(route.params.id))
  } finally {
    loadingDetail.value = false
  }
})
</script>

<template>
  <div
    v-if="record"
    class="relative mx-auto min-h-screen max-w-3xl bg-surface px-4 pb-[calc(5.5rem+env(safe-area-inset-bottom,0px))] pt-[max(12px,calc(var(--safe-top)+8px))]"
    :style="swipeStyle"
    v-on="swipeHandlers"
  >
    <!-- 顶栏：返回 + 标题 -->
    <div class="mb-3 flex items-center justify-between">
      <button
        type="button"
        class="press-spring flex h-11 w-11 items-center justify-center rounded-full bg-white/70 text-on-surface shadow-[0_2px_8px_rgba(28,29,27,0.06)] backdrop-blur-md"
        aria-label="返回"
        @click="router.back()"
      >
        <span class="material-symbols-outlined -ml-0.5 text-[20px]">arrow_back_ios_new</span>
      </button>
      <h1 class="pointer-events-none max-w-[58%] truncate text-center text-[17px] font-semibold tracking-tight text-on-surface">
        记忆详情
      </h1>
      <div class="h-11 w-11" aria-hidden="true"></div>
    </div>

    <div class="flex flex-col gap-4">
      <!-- 类型 / 心情 chip + 日期行 -->
      <div class="flex flex-col gap-2 pt-0.5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div
            class="inline-flex items-center gap-1.5 rounded-full bg-secondary-container px-3 py-1 text-on-secondary-container"
          >
            <span class="h-1.5 w-1.5 animate-pulse rounded-full bg-primary"></span>
            <span class="text-[12px] font-semibold">{{ kindChipLabel }}</span>
          </div>
          <div
            v-if="record.kind === 'diary' && moodLabel"
            class="inline-flex items-center gap-1 rounded-full bg-surface-container px-2.5 py-1 text-on-surface-variant"
          >
            <span class="text-[13px]">{{ moodLabel.emoji }}</span>
            <span class="text-[12px] font-medium">{{ moodLabel.label }}</span>
          </div>
        </div>

        <div
          class="flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px] font-medium text-[var(--text-muted,#6E716E)]"
        >
          <span class="font-medium text-on-surface">{{ dateRowLabel }}</span>
          <template v-if="timeLabel">
            <span aria-hidden="true">•</span>
            <span class="inline-flex items-center gap-0.5">
              <span class="material-symbols-outlined text-[14px]">schedule</span>
              {{ timeLabel }}
            </span>
          </template>
          <template v-if="wordCount > 0">
            <span aria-hidden="true">•</span>
            <span>{{ wordCount }} 字</span>
          </template>
        </div>
      </div>

      <!-- 日记主内容卡 -->
      <article
        v-if="record.kind === 'diary'"
        class="stitch-card relative flex flex-col gap-4 overflow-hidden rounded-[22px] p-6"
      >
        <div
          class="pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-full bg-[var(--warm-tint,#F8FAF1)] opacity-80"
        ></div>
        <h2 class="relative z-10 font-display text-[24px] font-medium leading-8 tracking-tight text-on-surface">
          {{ cardTitle }}
        </h2>
        <div
          v-if="looksLikeHtml(diaryContent)"
          class="rich-content relative z-10 text-[16px] leading-7 tracking-tight text-on-surface-variant"
          v-html="diaryContent"
        ></div>
        <p
          v-else
          class="relative z-10 whitespace-pre-wrap text-[16px] leading-7 tracking-tight text-on-surface-variant"
        >
          {{ diaryContent || '暂无正文' }}
        </p>
        <div
          class="relative z-10 flex items-center justify-between pt-1 text-[10px] font-semibold tracking-wide text-[var(--text-muted,#6E716E)]"
        >
          <span class="font-display text-[13px] italic font-normal text-outline">Le temps retrouvé</span>
          <span class="inline-flex items-center gap-1 text-primary">
            <span class="material-symbols-outlined text-[13px]">auto_stories</span>
            记万物
          </span>
        </div>
      </article>

      <!-- 经期 -->
      <article
        v-else-if="record.kind === 'period'"
        class="stitch-card relative flex flex-col gap-4 overflow-hidden rounded-[22px] p-6"
      >
        <div
          class="pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-full bg-error-container/40 opacity-80"
        ></div>
        <h2 class="relative z-10 font-display text-[24px] font-medium leading-8 tracking-tight text-on-surface">
          {{ cardTitle }}
        </h2>
        <dl class="relative z-10 space-y-3 text-[15px]">
          <div v-if="periodPayload?.periodStart" class="flex justify-between gap-4">
            <dt class="text-[var(--text-muted,#6E716E)]">标记</dt>
            <dd class="font-semibold text-error">经期第一天</dd>
          </div>
          <div v-if="flowLabel" class="flex justify-between gap-4">
            <dt class="text-[var(--text-muted,#6E716E)]">流量</dt>
            <dd class="font-semibold text-on-surface">{{ flowLabel }}</dd>
          </div>
          <div v-if="painLabel" class="flex justify-between gap-4">
            <dt class="text-[var(--text-muted,#6E716E)]">不适程度</dt>
            <dd class="font-semibold text-on-surface">{{ painLabel }}</dd>
          </div>
          <div v-if="periodPayload?.symptoms?.length" class="flex justify-between gap-4">
            <dt class="shrink-0 text-[var(--text-muted,#6E716E)]">症状</dt>
            <dd class="text-right font-semibold text-on-surface">{{ periodPayload.symptoms.join('、') }}</dd>
          </div>
        </dl>
      </article>

      <!-- 爱爱 -->
      <article
        v-else-if="record.kind === 'intimacy'"
        class="stitch-card relative flex flex-col gap-4 overflow-hidden rounded-[22px] p-6"
      >
        <div
          class="pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-full bg-tertiary-container/50 opacity-80"
        ></div>
        <h2 class="relative z-10 font-display text-[24px] font-medium leading-8 tracking-tight text-on-surface">
          {{ cardTitle }}
        </h2>
        <dl class="relative z-10 space-y-3 text-[15px]">
          <div v-if="intimacyPayload?.protection !== undefined" class="flex justify-between gap-4">
            <dt class="text-[var(--text-muted,#6E716E)]">保护措施</dt>
            <dd class="font-semibold text-on-surface">{{
              intimacyPayload.protection ? '有保护' : '无保护'
            }}</dd>
          </div>
          <div v-if="intimacyPayload?.note" class="flex justify-between gap-4">
            <dt class="text-[var(--text-muted,#6E716E)]">备注</dt>
            <dd class="font-semibold text-on-surface">{{ intimacyPayload.note }}</dd>
          </div>
          <p
            v-if="!intimacyPayload?.note && intimacyPayload?.protection === undefined"
            class="text-[var(--text-muted,#6E716E)]"
          >
            已记录亲密行为
          </p>
        </dl>
      </article>

      <!-- 自定义笔记 -->
      <article
        v-else-if="isCustomNote"
        class="stitch-card relative flex flex-col gap-4 overflow-hidden rounded-[22px] p-6"
      >
        <div
          class="pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-full bg-primary-container/50 opacity-80"
        ></div>
        <h2 class="relative z-10 font-display text-[24px] font-medium leading-8 tracking-tight text-on-surface">
          {{ cardTitle }}
        </h2>
        <p class="relative z-10 whitespace-pre-wrap text-[16px] leading-7 tracking-tight text-on-surface-variant">
          {{ customContent || '暂无正文' }}
        </p>
      </article>

      <!-- 其他类型（喝水 / 待办等） -->
      <article
        v-else
        class="stitch-card relative flex flex-col gap-4 overflow-hidden rounded-[22px] p-6"
      >
        <div
          class="pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-full bg-[var(--warm-tint,#F8FAF1)] opacity-80"
        ></div>
        <h2 class="relative z-10 font-display text-[24px] font-medium leading-8 tracking-tight text-on-surface">
          {{ cardTitle }}
        </h2>
        <p class="relative z-10 whitespace-pre-wrap text-[16px] leading-7 text-on-surface-variant">
          {{ displaySummary || '暂无详细内容' }}
        </p>
      </article>
    </div>

    <!-- 底部悬浮栏：删除 + 返回（无编辑路由） -->
    <aside class="fixed bottom-4 inset-x-4 z-40 mx-auto max-w-md">
      <div
        class="flex h-[62px] items-center justify-between rounded-full bg-white/78 px-3 shadow-[0_8px_32px_rgba(28,29,27,0.08),0_2px_8px_rgba(28,29,27,0.04)] backdrop-blur-[28px] saturate-[190%]"
      >
        <button
          type="button"
          class="press-spring flex h-10 items-center gap-1.5 rounded-full px-3 text-error active:scale-[0.96]"
          @click="remove"
        >
          <span class="material-symbols-outlined text-[20px]">delete</span>
          <span class="text-[13px] font-semibold">删除</span>
        </button>
        <button
          type="button"
          class="press-spring flex h-11 items-center gap-1.5 rounded-full bg-primary px-4 text-on-primary shadow-sm active:scale-[0.97]"
          @click="router.back()"
        >
          <span class="material-symbols-outlined text-[18px]">arrow_back</span>
          <span class="text-[13px] font-semibold">返回</span>
        </button>
      </div>
    </aside>
  </div>

  <div v-else-if="loadingDetail" class="p-8 text-center text-on-surface-variant">加载中…</div>

  <div v-else class="p-8 text-center text-on-surface-variant">记录不存在或已被删除。</div>
</template>

<style scoped>
.rich-content {
  -webkit-user-select: text;
  user-select: text;
}

.rich-content :deep(p) {
  margin: 0 0 0.75em;
  text-indent: 1.5em;
}

.rich-content :deep(p:last-child) {
  margin-bottom: 0;
}

.rich-content :deep(ul) {
  padding-left: 1.4em;
  list-style: disc;
}

.rich-content :deep(ol) {
  padding-left: 1.4em;
  list-style: decimal;
}

.rich-content :deep(blockquote) {
  margin: 6px 0;
  padding: 4px 12px;
  border-left: 3px solid var(--color-primary);
  color: var(--color-on-surface-variant);
  text-indent: 0;
}
</style>
