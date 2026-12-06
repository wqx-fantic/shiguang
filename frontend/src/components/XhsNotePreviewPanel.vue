<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ActionSheet from './ActionSheet.vue'
import type { FavoriteKind, XhsNotePreview } from '../api/xhs'
import { extractHashtags, stripHashtags } from '../utils/text'

const props = withDefaults(
  defineProps<{
    preview: XhsNotePreview
    module: FavoriteKind
    selectedImages: number[]
    busy?: boolean
    /** 用户已有标签（来自收藏库），用于快捷选择 */
    existingTags?: string[]
  }>(),
  { existingTags: () => [] },
)

const emit = defineEmits<{
  back: []
  favorite: [tags: string[]]
  'toggle-image': [index: number]
  'select-all': []
  'open-viewer': [index: number]
  'update:module': [kind: FavoriteKind]
}>()

const carouselIndex = ref(0)
const tagSheetOpen = ref(false)
const selectedTags = ref<string[]>([])
const customTagDraft = ref('')

const KIND_PRESETS: Record<FavoriteKind, string[]> = {
  crochet: ['钩织图解', '手作', '进阶作品', '初学者'],
  recipe: ['减脂私房', '快手菜', '高蛋白', '慢煮'],
  note: ['晨昏随笔', '慢调生活', '器物时光', '灵感碎片'],
}

function resetTagDraft() {
  selectedTags.value = extractHashtags(
    `${props.preview.title}\n${props.preview.desc}`,
    3,
  )
  customTagDraft.value = ''
}

watch(
  () => props.preview.note_id,
  () => {
    carouselIndex.value = 0
    tagSheetOpen.value = false
    resetTagDraft()
  },
  { immediate: true },
)

const images = computed(() => props.preview.images.filter(Boolean))
const noteTags = computed(() =>
  extractHashtags(`${props.preview.title}\n${props.preview.desc}`),
)
const cleanTitle = computed(() => stripHashtags(props.preview.title) || '未命名笔记')
const cleanDesc = computed(() => stripHashtags(props.preview.desc))
const categoryLabel = computed(() => {
  if (props.module === 'recipe') return '健康餐桌 · 灵感转存'
  if (props.module === 'crochet') return '生活美学 · 灵感转存'
  return '灵感收藏 · 待分类'
})

const kindOptions: { id: FavoriteKind; label: string }[] = [
  { id: 'crochet', label: '钩织' },
  { id: 'recipe', label: '菜谱' },
  { id: 'note', label: '其它' },
]

const suggestionTags = computed(() => {
  const seen = new Set<string>()
  const out: string[] = []
  const push = (t: string) => {
    const tag = t.trim()
    if (!tag || seen.has(tag)) return
    seen.add(tag)
    out.push(tag)
  }
  for (const t of KIND_PRESETS[props.module] || []) push(t)
  for (const t of noteTags.value) push(t)
  for (const t of props.existingTags) push(t)
  return out.slice(0, 16)
})

function isTagSelected(tag: string) {
  return selectedTags.value.includes(tag)
}

function toggleTag(tag: string) {
  const t = tag.trim()
  if (!t) return
  if (isTagSelected(t)) {
    selectedTags.value = selectedTags.value.filter((x) => x !== t)
  } else if (selectedTags.value.length < 8) {
    selectedTags.value = [...selectedTags.value, t]
  }
}

function addCustomTag() {
  const raw = customTagDraft.value.trim().replace(/^#/, '')
  if (!raw) return
  if (!isTagSelected(raw) && selectedTags.value.length < 8) {
    selectedTags.value = [...selectedTags.value, raw]
  }
  customTagDraft.value = ''
}

function openFavoriteSheet() {
  if (props.busy) return
  resetTagDraft()
  tagSheetOpen.value = true
}

function confirmFavorite() {
  if (props.busy) return
  tagSheetOpen.value = false
  emit('favorite', [...selectedTags.value])
}

const publishLabel = computed(() => {
  const raw = props.preview.publish_time
  if (!raw) return ''
  const d = new Date(raw)
  if (Number.isNaN(d.getTime())) return raw
  const days = Math.floor((Date.now() - d.getTime()) / 86400000)
  if (days <= 0) return '今天发布'
  if (days === 1) return '昨天发布'
  if (days < 7) return `${days}天前发布`
  return `${d.getMonth() + 1}月${d.getDate()}日发布`
})

function formatCount(value: number | null | undefined): string {
  if (value == null) return ''
  if (value >= 10000) return `${(value / 10000).toFixed(1)}w`
  if (value >= 1000) return `${(value / 1000).toFixed(1)}k`
  return String(value)
}

function isSelected(i: number) {
  return props.selectedImages.includes(i)
}

function showSlide(i: number) {
  carouselIndex.value = i
}

function prevSlide() {
  if (!images.value.length) return
  carouselIndex.value = (carouselIndex.value - 1 + images.value.length) % images.value.length
}

function nextSlide() {
  if (!images.value.length) return
  carouselIndex.value = (carouselIndex.value + 1) % images.value.length
}
</script>

<template>
  <div class="xhs-detail pb-28">
    <button
      type="button"
      class="mb-3 flex items-center gap-1 px-1 text-sm font-medium text-primary"
      @click="emit('back')"
    >
      <span class="material-symbols-outlined text-[18px]">arrow_back_ios_new</span>
      返回结果
    </button>

    <!-- 来源与作者 -->
    <section class="mb-3">
      <div class="stitch-card flex flex-col gap-3 rounded-xl p-4 shadow-sm">
        <div class="flex items-center justify-between gap-2">
          <div class="flex min-w-0 items-center gap-2">
            <span
              class="inline-flex items-center gap-1 rounded-full bg-error-container px-2 py-0.5 text-[10px] font-semibold tracking-wide text-on-error-container"
            >
              <span class="h-1.5 w-1.5 rounded-full bg-error"></span>
              来源：小红书
            </span>
            <span class="truncate text-[10px] font-semibold text-[var(--text-muted)]">
              笔记 #{{ preview.note_id.slice(0, 8) }}
            </span>
          </div>
          <span
            v-if="publishLabel"
            class="shrink-0 text-[10px] font-semibold text-[var(--text-muted)]"
          >{{ publishLabel }}</span>
        </div>

        <div class="flex items-center justify-between gap-3 pt-0.5">
          <div class="flex min-w-0 items-center gap-3">
            <div
              class="relative h-11 w-11 shrink-0 overflow-hidden rounded-full bg-surface-container"
            >
              <img
                v-if="preview.author_avatar"
                :src="preview.author_avatar"
                alt=""
                class="h-full w-full object-cover"
              />
              <span
                v-else
                class="flex h-full w-full items-center justify-center text-sm font-bold text-primary"
              >{{ (preview.author_nickname || '小')[0] }}</span>
            </div>
            <div class="min-w-0">
              <p class="truncate text-[15px] font-semibold text-on-surface">
                {{ preview.author_nickname || '小红书博主' }}
              </p>
              <p class="text-[10px] font-semibold text-[var(--text-muted)]">
                <template v-if="preview.like_count != null">
                  {{ formatCount(preview.like_count) }} 赞
                </template>
                <template v-if="preview.follower_count != null">
                  · {{ formatCount(preview.follower_count) }} 粉丝
                </template>
                <template v-if="preview.like_count == null && preview.follower_count == null">
                  仅收藏时保存到本地
                </template>
              </p>
            </div>
          </div>
          <a
            v-if="preview.note_url"
            :href="preview.note_url"
            target="_blank"
            rel="noreferrer"
            class="press-spring flex h-8 shrink-0 items-center gap-1 rounded-full bg-surface-container-low px-3.5 text-[13px] font-semibold text-primary shadow-sm"
          >
            <span class="material-symbols-outlined text-[14px]">open_in_new</span>
            原帖
          </a>
        </div>
      </div>
    </section>

    <!-- 主图轮播 + 多选 -->
    <section v-if="images.length" class="mb-3">
      <div
        class="relative aspect-[4/5] w-full overflow-hidden rounded-2xl bg-surface-container shadow-md"
      >
        <button
          type="button"
          class="absolute inset-0 z-0"
          @click="emit('open-viewer', carouselIndex)"
        >
          <img
            :src="images[carouselIndex]"
            alt=""
            class="h-full w-full object-cover"
          />
        </button>
        <div
          class="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/40 via-transparent to-black/10"
        ></div>

        <div
          class="absolute left-3.5 top-3.5 z-10 flex items-center gap-1.5 rounded-full bg-[rgba(255,255,255,0.78)] px-2.5 py-1 text-on-surface shadow-sm backdrop-blur-[24px]"
        >
          <span
            class="material-symbols-outlined text-[14px] text-primary filled-icon"
          >temp_preferences_custom</span>
          <span class="text-[10px] font-semibold uppercase tracking-wider">{{
            categoryLabel
          }}</span>
        </div>

        <div
          class="absolute bottom-3.5 right-3.5 z-10 flex items-center gap-1 rounded-full bg-inverse-surface/75 px-2.5 py-1 text-[12px] font-semibold tracking-wider text-inverse-on-surface backdrop-blur-md"
        >
          <span class="material-symbols-outlined text-[12px]">photo_camera</span>
          {{ carouselIndex + 1 }}/{{ images.length }}
        </div>

        <div
          v-if="images.length > 1"
          class="absolute bottom-3.5 left-3.5 z-10 flex items-center gap-1.5 rounded-full bg-[rgba(255,255,255,0.8)] p-1 backdrop-blur-md"
        >
          <button
            v-for="(_, i) in images"
            :key="i"
            type="button"
            class="rounded-full transition-all duration-300"
            :class="i === carouselIndex ? 'h-2 w-2 bg-primary' : 'h-1.5 w-1.5 bg-outline-variant'"
            :aria-label="`第 ${i + 1} 张`"
            @click.stop="showSlide(i)"
          />
        </div>

        <button
          v-if="images.length > 1"
          type="button"
          class="absolute left-1 top-1/2 z-10 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full bg-black/25 text-white backdrop-blur-sm"
          aria-label="上一张"
          @click.stop="prevSlide"
        >
          <span class="material-symbols-outlined text-[20px]">chevron_left</span>
        </button>
        <button
          v-if="images.length > 1"
          type="button"
          class="absolute right-1 top-1/2 z-10 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full bg-black/25 text-white backdrop-blur-sm"
          aria-label="下一张"
          @click.stop="nextSlide"
        >
          <span class="material-symbols-outlined text-[20px]">chevron_right</span>
        </button>
      </div>

      <!-- 缩略图多选 -->
      <div class="mt-2.5">
        <div class="mb-2 flex items-center justify-between px-0.5">
          <p class="text-sm font-semibold text-on-surface-variant">
            选择转存图片（已选 {{ selectedImages.length }}/{{ images.length }}）
          </p>
          <button
            type="button"
            class="text-xs font-medium text-primary"
            :disabled="selectedImages.length === images.length"
            @click="emit('select-all')"
          >
            全选
          </button>
        </div>
        <div class="no-scrollbar flex gap-2 overflow-x-auto pb-1">
          <button
            v-for="(img, i) in images"
            :key="i"
            type="button"
            class="relative h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-surface-container"
            :class="
              isSelected(i)
                ? 'ring-2 ring-primary ring-offset-2'
                : 'ring-1 ring-outline-variant/30'
            "
            @click="emit('toggle-image', i)"
          >
            <img :src="img" alt="" class="h-full w-full object-cover" />
            <span
              class="absolute right-1 top-1 flex h-5 w-5 items-center justify-center rounded-full"
              :class="
                isSelected(i)
                  ? 'bg-primary text-on-primary'
                  : 'bg-white/80 text-on-surface-variant'
              "
            >
              <span class="material-symbols-outlined text-[12px]">check</span>
            </span>
          </button>
        </div>
      </div>
    </section>

    <!-- 转存引导（不造假 AI 解析数据） -->
    <section class="mb-3">
      <div
        class="relative overflow-hidden rounded-2xl bg-gradient-to-br from-[var(--warm-tint)] via-white to-surface-container-low p-4 shadow-sm"
      >
        <div
          class="pointer-events-none absolute -right-8 -top-8 h-28 w-28 rounded-full bg-secondary-fixed/40 blur-2xl"
        ></div>
        <div class="relative z-10 flex items-center gap-2">
          <div
            class="flex h-7 w-7 items-center justify-center rounded-lg bg-primary text-on-primary shadow-sm"
          >
            <span class="material-symbols-outlined text-[18px]">auto_awesome</span>
          </div>
          <div>
            <h3 class="flex items-center gap-1.5 text-[15px] font-semibold text-on-surface">
              转存到拾光
              <span
                class="rounded bg-secondary-fixed px-1.5 py-0.5 text-[9px] font-semibold text-on-secondary-fixed"
              >本地私有</span>
            </h3>
            <p class="text-[10px] font-semibold text-[var(--text-muted)]">
              点击底部「转存至我的拾光」后选择分类与标签
            </p>
          </div>
        </div>
      </div>
    </section>

    <!-- 标题与正文 -->
    <section class="mb-3">
      <div class="stitch-card flex flex-col gap-3 rounded-2xl p-4 shadow-sm">
        <h2 class="font-display text-[20px] font-medium leading-7 text-on-surface">
          {{ cleanTitle }}
        </h2>
        <div v-if="noteTags.length" class="flex flex-wrap gap-1.5">
          <span
            v-for="tag in noteTags"
            :key="tag"
            class="rounded-full bg-[var(--warm-tint)] px-2.5 py-0.5 text-[10px] font-semibold text-primary"
          >#{{ tag }}</span>
        </div>
        <p
          v-if="cleanDesc"
          class="whitespace-pre-wrap text-[15px] leading-relaxed text-on-surface-variant"
        >{{ cleanDesc }}</p>
      </div>
    </section>

    <!-- 底部玻璃操作条 -->
    <aside class="pointer-events-none fixed inset-x-0 bottom-0 z-40 px-4 pb-[max(16px,env(safe-area-inset-bottom))]">
      <div
        class="pointer-events-auto mx-auto flex h-[62px] max-w-lg items-center justify-between gap-2 rounded-full bg-[rgba(255,255,255,0.82)] px-4 shadow-[0_8px_32px_rgba(28,29,27,0.12),0_2px_8px_rgba(28,29,27,0.06)] backdrop-blur-[28px] backdrop-saturate-[190%]"
      >
        <div class="flex items-center gap-1">
          <span
            v-if="preview.like_count != null"
            class="flex h-11 items-center gap-1 px-2 text-on-surface"
          >
            <span class="material-symbols-outlined filled-icon text-[22px] text-error"
              >favorite</span
            >
            <span class="text-[12px] font-semibold">{{ formatCount(preview.like_count) }}</span>
          </span>
          <span
            v-if="preview.collect_count != null"
            class="flex h-11 w-11 items-center justify-center text-primary"
          >
            <span class="material-symbols-outlined filled-icon text-[22px]">bookmark</span>
          </span>
        </div>
        <button
          type="button"
          class="press-spring flex h-11 flex-1 items-center justify-center gap-2 rounded-full bg-primary text-[15px] font-semibold text-on-primary shadow-md"
          :disabled="busy"
          @click="openFavoriteSheet"
        >
          <span class="material-symbols-outlined text-[20px]">download_for_offline</span>
          转存至我的拾光
        </button>
      </div>
    </aside>

    <!-- 转存确认：分类 + 标签 -->
    <ActionSheet
      v-model:open="tagSheetOpen"
      title="转存至我的拾光"
      confirm-label="确认转存"
      :confirm-disabled="busy"
      @confirm="confirmFavorite"
    >
      <div class="flex flex-col gap-4 px-1 pb-2">
        <div>
          <p class="mb-2 text-[12px] font-semibold text-on-surface-variant">存为</p>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="opt in kindOptions"
              :key="opt.id"
              type="button"
              class="rounded-full px-3.5 py-1.5 text-[13px] font-semibold"
              :class="
                module === opt.id
                  ? 'bg-primary text-on-primary'
                  : 'bg-surface-container text-on-surface-variant'
              "
              @click="emit('update:module', opt.id)"
            >
              {{ opt.label }}
            </button>
          </div>
        </div>

        <div>
          <div class="mb-2 flex items-center justify-between">
            <p class="text-[12px] font-semibold text-on-surface-variant">
              标签
              <span class="font-normal text-[var(--text-muted)]">（可选）</span>
            </p>
            <span class="text-[10px] text-[var(--text-muted)]"
            >已选 {{ selectedTags.length }}/8</span>
          </div>
          <div class="mb-3 flex flex-wrap gap-1.5">
            <button
              v-for="tag in suggestionTags"
              :key="tag"
              type="button"
              class="rounded-full px-2.5 py-1 text-[12px] font-semibold transition-colors active:scale-95"
              :class="
                isTagSelected(tag)
                  ? 'bg-primary text-on-primary'
                  : 'bg-surface-container text-on-surface-variant'
              "
              @click="toggleTag(tag)"
            >
              #{{ tag }}
            </button>
          </div>
          <form class="flex items-center gap-2" @submit.prevent="addCustomTag">
            <input
              v-model="customTagDraft"
              type="text"
              maxlength="20"
              class="h-10 flex-1 rounded-full bg-surface-container px-3.5 text-[13px] text-on-surface outline-none placeholder:text-[var(--text-muted)]"
              placeholder="输入自定义标签后回车"
            />
            <button
              type="submit"
              class="h-10 shrink-0 rounded-full bg-secondary-container px-3.5 text-[13px] font-semibold text-on-secondary-container"
            >
              添加
            </button>
          </form>
        </div>

        <p v-if="selectedImages.length" class="text-[11px] text-[var(--text-muted)]">
          将转存 {{ selectedImages.length }} 张图片
        </p>
      </div>
    </ActionSheet>
  </div>
</template>
