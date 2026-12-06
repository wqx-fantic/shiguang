<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getCrochetProject, uploadCrochetImages, deleteCrochetImage, type ApiCrochetImage } from '../api/crochet'
import { useCrochet } from '../composables/useCrochet'
import ImageViewer from '../components/ImageViewer.vue'
import { vLongpress } from '../directives/longpress'
import { useSwipeBack } from '../composables/useSwipeBack'
import { relativeTime } from '../utils/date'
import { stripHashtags } from '../utils/text'
import type { CrochetStatus } from '../types'

defineOptions({ name: 'CrochetDetailView' })

const route = useRoute()
const router = useRouter()
const { getProject, updateProject, removeProject, loadProject, statusLabels } = useCrochet()

/** iOS 式左缘右滑返回（与返回按钮一致：回上一页，深链时回列表） */
function goBack() {
  if (window.history.length > 1) router.back()
  else router.push('/crochet')
}
const { style: swipeStyle, handlers: swipeHandlers } = useSwipeBack(goBack)

const project = computed(() => getProject(String(route.params.id)))
const fileInput = ref<HTMLInputElement | null>(null)
const uploadError = ref('')
const uploading = ref(false)
const loadingDetail = ref(false)

/** 带 id 的原始图片列表（删除/管理用） */
const detailImages = ref<ApiCrochetImage[]>([])

// ---- 图片查看 ----
const viewerOpen = ref(false)
const viewerIndex = ref(0)

// ---- 多选管理模式（长按图片进入）----
const manageMode = ref(false)
const selectedImages = ref<Set<string>>(new Set())
const deleting = ref(false)

const imageUrls = computed(() =>
  detailImages.value
    .map((img) => img.url || img.object_key)
    .filter(Boolean),
)

const selectedCount = computed(() => selectedImages.value.size)

const coverUrl = computed(
  () => detailImages.value[0]?.url || detailImages.value[0]?.object_key || project.value?.images[0] || '',
)

/** 无圈数模型：用状态映射视觉进度，不伪造圈数计数器 */
function statusProgress(status: CrochetStatus): number {
  switch (status) {
    case 'draft':
      return 15
    case 'in_progress':
      return 55
    case 'completed':
    case 'archived':
      return 100
    default:
      return 30
  }
}

const hasRowCounter = computed(() => {
  const p = project.value
  return Boolean(p && typeof p.totalRows === 'number' && p.totalRows > 0)
})

const doneRows = computed(() => {
  const p = project.value
  if (!p || !hasRowCounter.value) return 0
  const total = p.totalRows!
  const done = typeof p.doneRows === 'number' ? p.doneRows : 0
  return Math.min(Math.max(0, done), total)
})

const progressPercent = computed(() => {
  const p = project.value
  if (!p) return 0
  if (hasRowCounter.value && p.totalRows) {
    return Math.min(100, Math.round((doneRows.value / p.totalRows) * 100))
  }
  return statusProgress(p.status)
})

const RING = 2 * Math.PI * 50
const ringOffset = computed(() => RING - (RING * progressPercent.value) / 100)

const noteText = computed(() => {
  const p = project.value
  if (!p) return ''
  return stripHashtags(p.note || p.description || '')
})

const yarnLabel = computed(() => project.value?.yarnName?.trim() || '未填写')
const colorLabel = computed(() => project.value?.color?.trim() || project.value?.tags?.[0] || '—')

function setStatus(status: CrochetStatus) {
  if (!project.value) return
  updateProject(project.value.id, { status })
}

function markComplete() {
  setStatus('completed')
}

function adjustRows(delta: number) {
  const p = project.value
  if (!p || !hasRowCounter.value || !p.totalRows) return
  const next = Math.min(Math.max(0, doneRows.value + delta), p.totalRows)
  updateProject(p.id, { doneRows: next })
  if (navigator.vibrate) navigator.vibrate(delta > 0 ? 25 : 15)
}

async function onPickImages(e: Event) {
  const input = e.target as HTMLInputElement
  if (!project.value || !input.files?.length) return
  const files = [...input.files].slice(0, 6)
  const currentProject = project.value
  uploadError.value = ''
  uploading.value = true
  try {
    await uploadCrochetImages(
      currentProject.id,
      files,
      currentProject.images.length,
    )
    // 重新拉取详情，拿到新图片 id
    const raw = await getCrochetProject(currentProject.id)
    detailImages.value = raw.images
    updateProject(currentProject.id, {
      images: raw.images.map((img) => img.url || img.object_key).filter(Boolean),
    })
  } catch {
    uploadError.value = '图片上传失败，请稍后重试'
  } finally {
    uploading.value = false
  }
  input.value = ''
}

async function remove() {
  if (!project.value) return
  await removeProject(project.value.id)
  router.push('/crochet')
}

// ---- 图片交互 ----

function openViewer(index: number) {
  viewerIndex.value = index
  viewerOpen.value = true
}

/** 长按进入管理模式；进入时轻微震动反馈（支持时） */
function enterManage() {
  manageMode.value = true
  if (navigator.vibrate) navigator.vibrate(12)
}

/** 点击图片放大；若刚由长按触发（data-longpressed 标记）则忽略本次点击 */
function onImageClick(index: number, event: MouseEvent) {
  const target = event.currentTarget as HTMLElement
  if (target.dataset.longpressed) return
  openViewer(index)
}

function toggleSelect(imageId: string) {
  const next = new Set(selectedImages.value)
  if (next.has(imageId)) next.delete(imageId)
  else next.add(imageId)
  selectedImages.value = next
}

function selectAllImages() {
  selectedImages.value = new Set(detailImages.value.map((img) => img.id))
}

function exitManage() {
  manageMode.value = false
  selectedImages.value = new Set()
}

async function deleteSelected() {
  if (!project.value || !selectedImages.value.size || deleting.value) return
  deleting.value = true
  try {
    for (const id of [...selectedImages.value]) {
      await deleteCrochetImage(project.value.id, id)
    }
    const raw = await getCrochetProject(project.value.id)
    detailImages.value = raw.images
    updateProject(project.value.id, {
      images: raw.images.map((img) => img.url || img.object_key).filter(Boolean),
    })
  } catch {
    uploadError.value = '删除图片失败，请稍后重试'
  } finally {
    deleting.value = false
    exitManage()
  }
}

onMounted(async () => {
  loadingDetail.value = true
  try {
    await loadProject(String(route.params.id))
    const raw = await getCrochetProject(String(route.params.id))
    detailImages.value = raw.images
  } finally {
    loadingDetail.value = false
  }
})
</script>

<template>
  <div
    v-if="project"
    class="relative mx-auto min-h-screen max-w-3xl bg-[var(--bg,#F5F5F7)] px-4 pb-[calc(5.5rem+env(safe-area-inset-bottom,0px))] pt-[max(12px,calc(var(--safe-top)+8px))]"
    :style="swipeStyle"
    v-on="swipeHandlers"
  >
    <div class="mb-3 flex items-center justify-between">
      <button
        type="button"
        class="press-spring flex h-11 w-11 items-center justify-center rounded-full bg-white/70 text-on-surface shadow-[0_2px_8px_rgba(28,29,27,0.06)] backdrop-blur-md"
        aria-label="返回"
        @click="goBack"
      >
        <span class="material-symbols-outlined -ml-0.5 text-[20px]">arrow_back_ios_new</span>
      </button>
      <h1 class="pointer-events-none max-w-[58%] truncate text-center text-[17px] font-semibold tracking-tight text-on-surface">
        作品详情
      </h1>
      <button
        type="button"
        class="press-spring flex h-11 w-11 items-center justify-center rounded-full bg-white/50 text-on-surface-variant backdrop-blur-md"
        aria-label="标记完工"
        @click="markComplete"
      >
        <span class="material-symbols-outlined text-[20px]">check_circle</span>
      </button>
    </div>

    <div class="flex flex-col gap-4">
      <!-- 1. 作品主信息卡 -->
      <section class="stitch-card relative flex flex-col gap-4 overflow-hidden rounded-[22px] p-4">
        <div class="pointer-events-none absolute -right-8 -top-8 h-48 w-48 rounded-full bg-primary/5 blur-3xl"></div>
        <div class="relative flex items-center gap-4">
          <div class="relative h-24 w-24 shrink-0 overflow-hidden rounded-2xl bg-surface-container shadow-inner">
            <img
              v-if="coverUrl"
              :src="coverUrl"
              :alt="project.name"
              class="h-full w-full object-cover"
            />
            <div
              v-else
              class="flex h-full w-full items-center justify-center font-display text-2xl font-semibold text-on-surface-variant"
              :style="{ background: project.color || '#c5e8cc' }"
            >
              {{ project.name.slice(0, 1) }}
            </div>
            <div
              v-if="project.source?.platform === 'xiaohongshu'"
              class="absolute bottom-1.5 left-1.5 flex items-center gap-0.5 rounded-full bg-white/78 px-1.5 py-0.5 shadow-sm backdrop-blur-md"
            >
              <span class="material-symbols-outlined text-[10px] text-primary" style="font-variation-settings: 'FILL' 1">eco</span>
              <span class="text-[10px] font-bold text-primary">收藏</span>
            </div>
          </div>
          <div class="flex min-w-0 flex-1 flex-col justify-between">
            <div>
              <div
                class="mb-1.5 inline-flex items-center gap-1.5 rounded-full bg-secondary-container px-2.5 py-1 text-on-secondary-container shadow-sm"
              >
                <span
                  class="h-1.5 w-1.5 rounded-full"
                  :class="project.status === 'in_progress' ? 'animate-pulse bg-secondary' : 'bg-primary'"
                ></span>
                <span class="text-[12px] font-semibold">{{ statusLabels[project.status] }}</span>
              </div>
              <h2 class="truncate font-display text-[20px] font-medium tracking-tight text-on-surface">
                {{ project.name }}
              </h2>
            </div>
            <p class="mt-1 flex items-center gap-1 text-[12px] font-medium text-[var(--text-muted,#6E716E)]">
              <span class="material-symbols-outlined text-[14px]">calendar_today</span>
              更新于 {{ relativeTime(project.updatedAt) || '—' }}
            </p>
          </div>
        </div>

        <div class="grid grid-cols-3 gap-2 pt-1">
          <div class="flex flex-col items-center justify-center rounded-xl bg-surface-container-low p-2.5 text-center">
            <span class="mb-0.5 text-[10px] font-semibold text-[var(--text-muted,#6E716E)]">线材</span>
            <span class="w-full truncate text-[13px] font-semibold text-on-surface">{{ yarnLabel }}</span>
          </div>
          <div class="flex flex-col items-center justify-center rounded-xl bg-surface-container-low p-2.5 text-center">
            <span class="mb-0.5 text-[10px] font-semibold text-[var(--text-muted,#6E716E)]">配色</span>
            <span class="w-full truncate text-[13px] font-semibold text-primary">{{ colorLabel }}</span>
          </div>
          <div class="flex flex-col items-center justify-center rounded-xl bg-surface-container-low p-2.5 text-center">
            <span class="mb-0.5 text-[10px] font-semibold text-[var(--text-muted,#6E716E)]">进度</span>
            <span class="w-full truncate text-[13px] font-bold tabular-nums text-on-surface">{{ progressPercent }}%</span>
          </div>
        </div>

        <!-- 状态切换 chips -->
        <div class="flex flex-wrap gap-1.5">
          <button
            v-for="st in (['draft', 'in_progress', 'completed', 'archived'] as CrochetStatus[])"
            :key="st"
            type="button"
            class="press-spring rounded-full px-2.5 py-1 text-[12px] font-medium transition-colors"
            :class="
              project.status === st
                ? 'bg-primary text-on-primary'
                : 'bg-surface-container-low text-on-surface-variant'
            "
            @click="setStatus(st)"
          >
            {{ statusLabels[st] }}
          </button>
        </div>
      </section>

      <!-- 2. 进度区：有圈数用计圈台，否则状态进度环 -->
      <section class="stitch-card relative flex flex-col gap-4 overflow-hidden rounded-[24px] p-4">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2">
            <div class="flex h-8 w-8 items-center justify-center rounded-full bg-[var(--warm-tint,#F8FAF1)] text-primary">
              <span class="material-symbols-outlined text-[18px]">adjust</span>
            </div>
            <div>
              <h3 class="text-[17px] font-semibold leading-tight text-on-surface">
                {{ hasRowCounter ? '计圈台' : '状态进度' }}
              </h3>
              <p class="text-[12px] font-medium text-[var(--text-muted,#6E716E)]">
                {{ hasRowCounter ? '记录完成圈数' : '按作品状态估算进度' }}
              </p>
            </div>
          </div>
          <div class="flex items-center gap-1.5 rounded-full bg-surface-container-high px-3 py-1 text-on-surface">
            <span class="text-[12px] font-semibold">进度</span>
            <span class="text-[13px] font-bold tabular-nums text-primary">{{ progressPercent }}%</span>
          </div>
        </div>

        <div class="relative flex flex-col items-center justify-center py-2">
          <div class="relative flex h-44 w-44 items-center justify-center">
            <svg class="h-full w-full -rotate-90" viewBox="0 0 120 120">
              <circle cx="60" cy="60" fill="none" r="50" stroke="#EFEEEA" stroke-linecap="round" stroke-width="8" />
              <circle
                class="transition-all duration-300 ease-out"
                cx="60"
                cy="60"
                fill="none"
                r="50"
                stroke="#2C4635"
                stroke-linecap="round"
                stroke-width="8"
                :stroke-dasharray="RING"
                :stroke-dashoffset="ringOffset"
              />
            </svg>
            <div class="absolute flex flex-col items-center justify-center text-center">
              <template v-if="hasRowCounter">
                <span class="text-[10px] font-semibold uppercase tracking-widest text-[var(--text-muted,#6E716E)]">
                  CURRENT ROUND
                </span>
                <span class="my-0.5 font-display text-[40px] font-semibold leading-[48px] tracking-tighter text-primary tabular-nums">
                  {{ doneRows }}
                </span>
                <span class="text-[12px] font-medium text-[var(--text-muted,#6E716E)]">
                  总计 {{ project.totalRows }} 圈
                </span>
              </template>
              <template v-else>
                <span class="text-[10px] font-semibold uppercase tracking-widest text-[var(--text-muted,#6E716E)]">
                  STATUS
                </span>
                <span class="my-0.5 font-display text-[40px] font-semibold leading-[48px] tracking-tighter text-primary tabular-nums">
                  {{ progressPercent }}
                </span>
                <span class="text-[12px] font-medium text-[var(--text-muted,#6E716E)]">
                  {{ statusLabels[project.status] }}
                </span>
              </template>
            </div>
          </div>
        </div>

        <div v-if="hasRowCounter" class="flex items-center gap-3">
          <button
            type="button"
            aria-label="减少一圈"
            class="press-spring flex h-14 w-14 items-center justify-center rounded-2xl bg-surface-container-low text-on-surface"
            :disabled="doneRows <= 0"
            @click="adjustRows(-1)"
          >
            <span class="material-symbols-outlined text-[24px]">remove</span>
          </button>
          <button
            type="button"
            aria-label="增加一圈"
            class="press-spring flex h-14 flex-1 items-center justify-center gap-2 rounded-2xl bg-primary text-[13px] font-semibold text-on-primary shadow-md shadow-primary/25"
            :disabled="doneRows >= (project.totalRows ?? 0)"
            @click="adjustRows(1)"
          >
            <span class="material-symbols-outlined text-[22px]">add</span>
            计一圈
          </button>
        </div>
      </section>

      <!-- 3. 笔记 -->
      <section class="stitch-card flex flex-col gap-3 rounded-[22px] p-4">
        <div class="flex items-center gap-2">
          <span class="material-symbols-outlined text-[20px] text-primary">sticky_note_2</span>
          <h3 class="font-display text-[20px] font-medium text-on-surface">编织手札</h3>
        </div>
        <div class="rounded-xl bg-surface-container-low p-3.5 text-on-surface-variant">
          <p class="whitespace-pre-wrap text-[15px] leading-relaxed text-on-surface">
            {{ noteText || '暂无描述' }}
          </p>
          <div
            v-if="project.updatedAt"
            class="mt-2 flex items-center gap-2 pt-2 text-[10px] font-medium text-[var(--text-muted,#6E716E)]"
          >
            <span class="material-symbols-outlined text-[14px]">schedule</span>
            <span>更新于 {{ relativeTime(project.updatedAt) }}</span>
          </div>
        </div>
        <div v-if="project.tags.length" class="flex flex-wrap gap-2">
          <span
            v-for="tag in project.tags"
            :key="tag"
            class="rounded-full bg-secondary-container px-3 py-1 text-xs font-medium text-on-secondary-container"
          >{{ tag }}</span>
        </div>
      </section>

      <!-- 4. 图解图片 -->
      <section class="stitch-card flex flex-col gap-3 rounded-[22px] p-4">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-[20px] text-primary">photo_library</span>
            <h3 class="font-display text-[20px] font-medium text-on-surface">过程图片</h3>
            <span
              v-if="manageMode"
              class="rounded-full bg-secondary-container px-2 py-0.5 text-[11px] font-semibold text-on-secondary-container"
            >
              已选 {{ selectedCount }} 张
            </span>
          </div>
          <button
            v-if="detailImages.length && !manageMode"
            type="button"
            class="press-spring flex items-center gap-1 rounded-full bg-secondary-container px-3 py-1 text-[12px] font-semibold text-on-secondary-container"
            @click="manageMode = true"
          >
            <span class="material-symbols-outlined text-[15px]">checklist</span>
            管理
          </button>
          <div v-else-if="manageMode" class="flex items-center gap-2">
            <button
              type="button"
              class="press-spring rounded-full bg-surface-container px-3 py-1 text-xs font-medium text-on-surface-variant"
              @click="selectAllImages"
            >
              全选
            </button>
            <button
              type="button"
              class="press-spring rounded-full bg-surface-container px-3 py-1 text-xs font-medium text-on-surface-variant"
              @click="exitManage"
            >
              取消
            </button>
          </div>
        </div>

        <div v-if="detailImages.length" class="grid grid-cols-2 gap-2 sm:grid-cols-3">
          <button
            v-for="(img, idx) in detailImages"
            :key="img.id"
            type="button"
            class="group relative aspect-square overflow-hidden rounded-xl bg-surface-container"
            v-longpress="{ onLongPress: enterManage }"
            @click="onImageClick(idx, $event)"
          >
            <img
              :src="img.url || img.object_key"
              :alt="`图解图片 ${idx + 1}`"
              class="h-full w-full object-cover"
              draggable="false"
            />
            <span
              v-if="manageMode"
              class="image-check"
              :class="{ 'image-check--on': selectedImages.has(img.id) }"
              @click.stop="toggleSelect(img.id)"
            >
              <span class="material-symbols-outlined" style="font-size: 15px">check</span>
            </span>
          </button>
        </div>
        <p v-if="detailImages.length" class="text-xs text-[var(--text-muted,#6E716E)]">
          点击图片可放大 · 长按图片可多选管理
        </p>

        <button
          type="button"
          class="press-spring flex w-full items-center justify-center gap-2 rounded-xl border border-dashed border-outline-variant py-6 text-sm text-on-surface-variant hover:bg-surface-container-low"
          :disabled="uploading"
          @click="fileInput?.click()"
        >
          <span class="material-symbols-outlined">add_photo_alternate</span>
          {{ uploading ? '上传中…' : '添加图解图片' }}
        </button>
        <p v-if="uploadError" class="text-center text-xs text-error">{{ uploadError }}</p>
        <input ref="fileInput" type="file" accept="image/*" multiple class="hidden" @change="onPickImages" />
      </section>
    </div>

    <!-- 底部悬浮快捷栏 -->
    <aside
      v-if="!manageMode"
      class="fixed bottom-6 inset-x-4 z-40 mx-auto max-w-md"
    >
      <div
        class="flex h-[62px] items-center justify-between rounded-full bg-white/78 px-3 shadow-2xl backdrop-blur-[28px] saturate-[190%]"
      >
        <button
          type="button"
          class="press-spring flex flex-1 flex-col items-center justify-center text-on-surface-variant"
          @click="setStatus(project.status === 'completed' ? 'in_progress' : 'completed')"
        >
          <span class="material-symbols-outlined text-[20px]">
            {{ project.status === 'completed' ? 'restart_alt' : 'check_circle' }}
          </span>
          <span class="mt-0.5 text-[10px] font-semibold">
            {{ project.status === 'completed' ? '恢复进行' : '标记完工' }}
          </span>
        </button>
        <button
          type="button"
          class="press-spring -my-1 flex h-12 w-12 items-center justify-center rounded-full bg-primary text-on-primary shadow-lg shadow-primary/30"
          aria-label="添加图片"
          :disabled="uploading"
          @click="fileInput?.click()"
        >
          <span class="material-symbols-outlined text-[24px]">add_photo_alternate</span>
        </button>
        <button
          type="button"
          class="press-spring flex flex-1 flex-col items-center justify-center text-error"
          @click="remove"
        >
          <span class="material-symbols-outlined text-[20px]">delete</span>
          <span class="mt-0.5 text-[10px] font-semibold">删除作品</span>
        </button>
      </div>
    </aside>

    <!-- 管理操作栏 -->
    <Transition name="manage-bar">
      <div
        v-if="manageMode"
        class="manage-bar"
      >
        <button
          class="manage-bar__btn manage-bar__btn--danger"
          :disabled="!selectedCount || deleting"
          @click="deleteSelected"
        >
          <span class="material-symbols-outlined text-[18px]">delete</span>
          删除{{ selectedCount ? ` ${selectedCount} 张` : '' }}
        </button>
      </div>
    </Transition>
  </div>

  <div v-else-if="loadingDetail" class="p-8 text-center text-on-surface-variant">加载中…</div>

  <div v-else class="p-8 text-center text-on-surface-variant">作品不存在。</div>

  <ImageViewer
    :open="viewerOpen"
    :images="imageUrls"
    :start-index="viewerIndex"
    @update:open="viewerOpen = $event"
  />
</template>

<style scoped>
.image-check {
  position: absolute;
  top: 8px;
  right: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 999px;
  border: 2px solid rgba(255, 255, 255, 0.9);
  background: rgba(0, 0, 0, 0.35);
  color: transparent;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.3);
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.image-check--on {
  background: var(--color-primary);
  color: #fff;
}

.manage-bar {
  position: fixed;
  left: 50%;
  bottom: max(16px, env(safe-area-inset-bottom));
  transform: translateX(-50%);
  z-index: 60;
  display: flex;
  gap: 10px;
  width: calc(100% - 32px);
  max-width: 560px;
}

.manage-bar__btn {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border-radius: 14px;
  padding: 13px 16px;
  font-size: 14px;
  font-weight: 600;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  transition:
    opacity 0.2s ease,
    transform 0.15s ease;
}

.manage-bar__btn--danger {
  background: var(--color-error);
  color: var(--color-on-error);
}

.manage-bar__btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.manage-bar__btn:not(:disabled):active {
  transform: scale(0.99);
}

.manage-bar-enter-active,
.manage-bar-leave-active {
  transition:
    opacity 0.25s ease,
    transform 0.25s cubic-bezier(0.32, 0.72, 0, 1);
}

.manage-bar-enter-from,
.manage-bar-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(16px);
}

@media (prefers-reduced-motion: reduce) {
  .manage-bar-enter-active,
  .manage-bar-leave-active {
    transition: none;
  }
}
</style>
