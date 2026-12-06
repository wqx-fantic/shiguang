<script setup lang="ts">
import { computed } from 'vue'
import { stripHashtags } from '../utils/text'

const props = defineProps<{
  coverUrl?: string | null
  title: string
  author?: string | null
  /** 右下角时间文本（收藏列表用） */
  timeText?: string
  /** 右下角点赞数（搜索结果用，优先于 timeText） */
  likes?: number | null
  /** 右上角角标（状态 / 来源） */
  badge?: string | null
  /** 无封面时的占位内容（emoji 或首字） */
  fallback: string
  /** 无封面时的背景色 */
  fallbackBg?: string
  /** 已预览过（置灰 + 「已看」角标） */
  viewed?: boolean
  /** 多选模式 */
  selectMode?: boolean
  /** 多选是否已选中 */
  selected?: boolean
}>()

const emit = defineEmits<{
  (e: 'open'): void
  (e: 'select'): void
}>()

const metaText = computed(() => {
  if (props.likes != null) return `♥ ${formatCount(props.likes)}`
  return props.timeText ?? ''
})

/** 标题过滤 #话题 标签（小红书标题常见尾缀，影响观感） */
const displayTitle = computed(() => stripHashtags(props.title))

function formatCount(value: number): string {
  if (value >= 10000) return `${(value / 10000).toFixed(1)}w`
  if (value >= 1000) return `${(value / 1000).toFixed(1)}k`
  return String(value)
}

function onClick() {
  if (props.selectMode) emit('select')
  else emit('open')
}
</script>

<template>
  <article
    class="group cursor-pointer overflow-hidden rounded-2xl border border-outline-variant/20 bg-surface-container-lowest shadow-ambient transition-all hover:-translate-y-0.5 hover:shadow-lift active:scale-[0.98]"
    :class="{ 'opacity-70': viewed && !selectMode }"
    @click="onClick"
  >
    <!-- 竖版大图（小红书风格 3:4） -->
    <div
      class="relative aspect-[3/4] w-full overflow-hidden bg-surface-container"
      :style="fallbackBg ? { background: fallbackBg } : undefined"
    >
      <img
        v-if="coverUrl"
        :src="coverUrl"
        :alt="title"
        loading="lazy"
        class="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
        :class="{ 'saturate-50': viewed }"
      />
      <span v-else class="flex h-full w-full items-center justify-center text-5xl drop-shadow-sm">
        {{ fallback }}
      </span>

      <!-- 已看角标 -->
      <span
        v-if="viewed"
        class="absolute bottom-1.5 right-1.5 rounded-sm bg-black/45 px-1 py-px text-[9px] font-medium text-white backdrop-blur-sm"
      >
        已看
      </span>

      <!-- 右上角角标 -->
      <span
        v-if="badge"
        class="absolute right-2 top-2 rounded-full bg-black/30 px-2 py-0.5 text-[10px] font-medium text-white backdrop-blur-sm"
      >
        {{ badge }}
      </span>

      <!-- 多选勾选 -->
      <span
        v-if="selectMode"
        class="absolute left-2 top-2 flex h-6 w-6 items-center justify-center rounded-full border-2 backdrop-blur-sm"
        :class="selected ? 'border-primary bg-primary text-on-primary' : 'border-white/80 bg-black/20 text-transparent'"
      >
        <span class="material-symbols-outlined text-[14px]">check</span>
      </span>
    </div>

    <!-- 底部：标题 + 作者 / 点赞或时间 -->
    <div class="space-y-1.5 p-3">
      <h3
        class="line-clamp-2 font-body text-[15px] font-semibold leading-snug transition-colors"
        :class="viewed ? 'text-on-surface-variant' : 'text-on-surface'"
      >
        {{ displayTitle }}
      </h3>
      <div class="flex items-center justify-between gap-2 text-[11px] text-on-surface-variant">
        <span class="truncate">{{ author || '我创建的' }}</span>
        <span v-if="metaText" class="shrink-0 tabular-nums">{{ metaText }}</span>
      </div>
    </div>
  </article>
</template>
