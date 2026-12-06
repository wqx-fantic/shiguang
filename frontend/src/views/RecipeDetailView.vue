<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getRecipe, removeRecipe, removeRecipeImage, updateRecipe, type ApiRecipe, type RecipePayload } from '../api/recipes'
import RecipeEditSheet from '../components/recipe/RecipeEditSheet.vue'
import ImageViewer from '../components/ImageViewer.vue'
import { vLongpress } from '../directives/longpress'
import { useSwipeBack } from '../composables/useSwipeBack'
import { stripHashtags } from '../utils/text'

defineOptions({ name: 'RecipeDetailView' })

const route = useRoute()
const router = useRouter()
const recipe = ref<ApiRecipe | null>(null)
const loading = ref(true)
const editOpen = ref(false)

/** iOS 式左缘右滑返回 */
const { style: swipeStyle, handlers: swipeHandlers } = useSwipeBack(() => router.back())

// ---- 图片查看 ----
const viewerOpen = ref(false)
const viewerIndex = ref(0)

// ---- 多选管理模式（长按图片进入）----
const manageMode = ref(false)
const selectedImages = ref<Set<number>>(new Set())
const deleting = ref(false)

const payload = computed<RecipePayload>(() => (recipe.value?.payload ?? {}) as RecipePayload)
const hasStructured = computed(
  () =>
    Boolean(payload.value.category) ||
    (payload.value.ingredients?.length ?? 0) > 0 ||
    (payload.value.steps?.length ?? 0) > 0,
)

const imageUrls = computed(() =>
  (recipe.value?.images ?? []).map((img) => img.url || img.source_url || '').filter(Boolean),
)

const selectedCount = computed(() => selectedImages.value.size)

const sourceLabel = computed(() => {
  if (recipe.value?.source?.author) return `@${recipe.value.source.author}`
  if (recipe.value?.source?.platform === 'xiaohongshu') return '来自小红书'
  return recipe.value?.source?.platform || ''
})

async function remove() {
  if (!recipe.value) return
  await removeRecipe(recipe.value.id)
  router.replace('/recipe')
}

async function onSave(input: { name: string; description: string; payload: RecipePayload }) {
  if (!recipe.value) return
  try {
    recipe.value = await updateRecipe(recipe.value.id, input)
    editOpen.value = false
  } catch (error) {
    console.error('[recipe] update failed', error)
  }
}

// ---- 图片交互 ----

function openViewer(index: number) {
  viewerIndex.value = index
  viewerOpen.value = true
}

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

function toggleSelect(index: number) {
  const next = new Set(selectedImages.value)
  if (next.has(index)) next.delete(index)
  else next.add(index)
  selectedImages.value = next
}

function selectAllImages() {
  selectedImages.value = new Set((recipe.value?.images ?? []).map((_, i) => i))
}

function exitManage() {
  manageMode.value = false
  selectedImages.value = new Set()
}

async function deleteSelected() {
  if (!recipe.value || !selectedImages.value.size || deleting.value) return
  deleting.value = true
  try {
    // 倒序删除，保证数组下标始终有效
    const indices = [...selectedImages.value].sort((a, b) => b - a)
    for (const index of indices) {
      await removeRecipeImage(recipe.value.id, index)
    }
    recipe.value = await getRecipe(recipe.value.id)
  } catch (error) {
    console.error('[recipe] delete images failed', error)
  } finally {
    deleting.value = false
    exitManage()
  }
}

onMounted(async () => {
  try {
    recipe.value = await getRecipe(String(route.params.id))
  } catch (error) {
    console.error('[recipe] load detail failed', error)
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div
    v-if="recipe"
    class="relative mx-auto min-h-screen max-w-3xl bg-[var(--bg,#F5F5F7)] pb-[calc(5.5rem+env(safe-area-inset-bottom,0px))]"
    :style="swipeStyle"
    v-on="swipeHandlers"
  >
    <!-- Hero cover -->
    <div class="relative h-80 w-full overflow-hidden bg-surface-container-high">
      <button
        type="button"
        class="absolute inset-0 block h-full w-full"
        :disabled="!recipe.cover_url && !imageUrls.length"
        v-longpress="{ onLongPress: enterManage }"
        @click="onImageClick(0, $event)"
      >
        <img
          v-if="recipe.cover_url"
          :src="recipe.cover_url"
          :alt="recipe.name"
          class="h-full w-full object-cover"
          draggable="false"
        />
        <div
          v-else
          class="flex h-full w-full items-center justify-center bg-surface-container text-7xl"
        >
          🍲
        </div>
      </button>
      <div class="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/60 via-black/10 to-transparent"></div>

      <!-- Overlay chrome -->
      <div class="absolute left-4 right-4 top-[max(1rem,calc(var(--safe-top)+0.5rem))] z-10 flex items-center justify-between">
        <button
          type="button"
          aria-label="返回"
          class="press-spring flex h-10 w-10 items-center justify-center rounded-full bg-white/78 text-on-surface shadow-md backdrop-blur-xl"
          @click="router.back()"
        >
          <span class="material-symbols-outlined -ml-0.5 text-[20px]">arrow_back_ios_new</span>
        </button>
        <div class="flex items-center gap-2">
          <button
            type="button"
            aria-label="编辑菜谱"
            class="press-spring flex h-10 w-10 items-center justify-center rounded-full bg-white/78 text-error shadow-md backdrop-blur-xl"
            @click="editOpen = true"
          >
            <span class="material-symbols-outlined text-[20px]" style="font-variation-settings: 'FILL' 1">favorite</span>
          </button>
          <button
            type="button"
            aria-label="编辑分享信息"
            class="press-spring flex h-10 w-10 items-center justify-center rounded-full bg-white/78 text-on-surface shadow-md backdrop-blur-xl"
            @click="editOpen = true"
          >
            <span class="material-symbols-outlined text-[20px]">share</span>
          </button>
        </div>
      </div>

      <div class="absolute bottom-6 left-4 right-4 z-10 flex items-end justify-between gap-2 text-white">
        <span
          v-if="sourceLabel"
          class="max-w-[70%] truncate rounded-full bg-black/40 px-3 py-1 text-[12px] font-medium tracking-wide backdrop-blur-md"
        >
          {{ sourceLabel }}
        </span>
        <span
          v-if="imageUrls.length > 1"
          class="shrink-0 rounded-full bg-black/40 px-3 py-1 text-[12px] font-medium backdrop-blur-md"
        >
          {{ imageUrls.length }} 张
        </span>
      </div>
    </div>

    <!-- Title / meta card -->
    <div class="relative z-20 -mt-4 px-4">
      <div class="stitch-card flex flex-col rounded-2xl p-4 shadow-md">
        <div class="mb-1 flex items-center justify-between gap-2 text-[12px] font-medium text-[var(--text-muted,#6E716E)]">
          <a
            v-if="recipe.source?.note_url"
            :href="recipe.source.note_url"
            target="_blank"
            rel="noreferrer"
            class="text-primary underline-offset-2 hover:underline"
          >
            查看原笔记
          </a>
          <span v-else class="flex items-center gap-0.5 text-primary">
            <span class="material-symbols-outlined text-[16px]">restaurant_menu</span>
            菜谱详情
          </span>
          <button
            type="button"
            class="press-spring flex items-center gap-0.5 text-[13px] font-semibold text-primary"
            @click="editOpen = true"
          >
            <span class="material-symbols-outlined text-[16px]">history_edu</span>
            编辑
          </button>
        </div>

        <h1 class="mb-3 font-display text-[30px] font-semibold leading-[38px] tracking-[-0.3px] text-on-surface">
          {{ recipe.name }}
        </h1>

        <div v-if="hasStructured" class="mb-1 flex flex-wrap items-center gap-1.5">
          <span
            v-if="payload.timeMinutes"
            class="inline-flex items-center gap-1 rounded-full bg-[var(--warm-tint,#F8FAF1)] px-2.5 py-1 text-[12px] font-medium text-primary"
          >
            <span class="material-symbols-outlined text-[14px]">schedule</span>
            {{ payload.timeMinutes }}分钟
          </span>
          <span
            v-if="payload.category"
            class="rounded-full bg-[var(--warm-tint,#F8FAF1)] px-2.5 py-1 text-[12px] font-medium text-primary"
          >
            {{ payload.category }}
          </span>
          <span
            v-if="payload.difficulty"
            class="rounded-full bg-[var(--warm-tint,#F8FAF1)] px-2.5 py-1 text-[12px] font-medium text-primary"
          >
            {{ payload.difficulty }}
          </span>
          <span
            v-if="payload.servings"
            class="inline-flex items-center gap-1 rounded-full bg-[var(--warm-tint,#F8FAF1)] px-2.5 py-1 text-[12px] font-medium text-primary"
          >
            <span class="material-symbols-outlined text-[14px]">group</span>
            {{ payload.servings }}人份
          </span>
        </div>
      </div>
    </div>

    <div class="mt-6 flex flex-col gap-6 px-4">
      <!-- 多图 -->
      <section v-if="recipe.images.length > 1">
        <div class="mb-2 flex items-center justify-between">
          <p class="flex items-center gap-1.5 font-display text-[20px] font-medium text-on-surface">
            <span class="material-symbols-outlined text-[22px] text-primary">photo_library</span>
            全部图片
            <span
              v-if="manageMode"
              class="ml-1 rounded-full bg-secondary-container px-2 py-0.5 text-[11px] font-semibold text-on-secondary-container"
            >
              已选 {{ selectedCount }} 张
            </span>
          </p>
          <button
            v-if="!manageMode"
            type="button"
            class="press-spring flex items-center gap-1 rounded-full bg-secondary-container px-3 py-1.5 text-[13px] font-semibold text-on-secondary-container shadow-sm"
            @click="manageMode = true"
          >
            <span class="material-symbols-outlined text-[15px]">checklist</span>
            管理
          </button>
          <div v-else class="flex items-center gap-2">
            <button
              type="button"
              class="press-spring rounded-full bg-white px-3 py-1 text-xs font-medium text-on-surface-variant shadow-sm"
              @click="selectAllImages"
            >
              全选
            </button>
            <button
              type="button"
              class="press-spring rounded-full bg-white px-3 py-1 text-xs font-medium text-on-surface-variant shadow-sm"
              @click="exitManage"
            >
              取消
            </button>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-2 md:grid-cols-3">
          <button
            v-for="(image, i) in recipe.images"
            :key="image.index"
            type="button"
            class="relative aspect-square overflow-hidden rounded-xl bg-surface-container"
            v-longpress="{ onLongPress: enterManage }"
            @click="onImageClick(i, $event)"
          >
            <img
              v-if="image.url"
              :src="image.url"
              :alt="`菜谱图片 ${i + 1}`"
              class="h-full w-full object-cover"
              draggable="false"
            />
            <span
              v-if="manageMode"
              class="image-check"
              :class="{ 'image-check--on': selectedImages.has(i) }"
              @click.stop="toggleSelect(i)"
            >
              <span class="material-symbols-outlined" style="font-size: 15px">check</span>
            </span>
          </button>
        </div>
        <p class="mt-2 text-xs text-[var(--text-muted,#6E716E)]">点击图片可放大 · 长按图片可多选管理</p>
      </section>

      <!-- 食材 -->
      <section v-if="payload.ingredients?.length" class="flex flex-col">
        <div class="mb-3 flex items-center justify-between">
          <div class="flex items-center gap-1.5">
            <span class="material-symbols-outlined text-[22px] text-primary">restaurant_menu</span>
            <h2 class="font-display text-[20px] font-medium text-on-surface">食材清单</h2>
            <span
              v-if="payload.servings"
              class="text-[12px] font-medium text-[var(--text-muted,#6E716E)]"
            >（{{ payload.servings }}人份）</span>
          </div>
          <span class="text-[12px] font-medium text-[var(--text-muted,#6E716E)]">
            {{ payload.ingredients.length }} 项
          </span>
        </div>
        <div class="stitch-card flex flex-col gap-1 rounded-2xl p-4">
          <div
            v-for="(item, i) in payload.ingredients"
            :key="i"
            class="flex items-center justify-between gap-3 py-2"
          >
            <div class="flex min-w-0 items-center gap-2">
              <span
                class="material-symbols-outlined shrink-0 text-[18px] text-primary"
                style="font-variation-settings: 'FILL' 1"
              >check_circle</span>
              <span class="truncate text-[15px] text-on-surface">{{ item.name }}</span>
            </div>
            <span class="shrink-0 text-[13px] font-semibold text-[var(--text-muted,#6E716E)]">
              {{ item.amount }}
            </span>
          </div>
        </div>
      </section>

      <!-- 步骤 -->
      <section v-if="payload.steps?.length" class="flex flex-col">
        <div class="mb-3 flex items-center justify-between">
          <div class="flex items-center gap-1.5">
            <span class="material-symbols-outlined text-[22px] text-primary">format_list_numbered</span>
            <h2 class="font-display text-[20px] font-medium text-on-surface">烹饪步骤</h2>
          </div>
          <span class="text-[12px] font-medium text-[var(--text-muted,#6E716E)]">
            共 {{ payload.steps.length }} 步
          </span>
        </div>
        <div class="flex flex-col gap-3">
          <div
            v-for="(step, i) in payload.steps"
            :key="i"
            class="stitch-card flex flex-col rounded-2xl p-4"
          >
            <div class="mb-2 flex items-center gap-2">
              <span
                class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary text-[13px] font-semibold text-on-primary tabular-nums"
              >
                {{ i + 1 }}
              </span>
              <span class="text-[13px] font-semibold text-on-surface">步骤 {{ i + 1 }}</span>
            </div>
            <p class="text-[15px] leading-relaxed text-on-surface-variant">{{ step }}</p>
          </div>
        </div>
      </section>

      <!-- 图文内容 -->
      <section v-if="recipe.description" class="stitch-card rounded-2xl p-4">
        <h2 class="mb-3 flex items-center gap-2 font-display text-[20px] font-medium text-on-surface">
          <span class="material-symbols-outlined text-[20px] text-primary">article</span>
          图文内容
        </h2>
        <p class="whitespace-pre-wrap text-[15px] leading-relaxed text-on-surface-variant">
          {{ stripHashtags(recipe.description) }}
        </p>
      </section>

      <!-- 空结构占位 -->
      <section
        v-if="!hasStructured"
        class="rounded-2xl border border-dashed border-outline-variant/40 bg-white/60 p-5"
      >
        <h2 class="mb-2 flex items-center gap-2 font-display text-[20px] font-medium text-on-surface">
          <span class="material-symbols-outlined text-[20px] text-primary">kitchen</span>
          食材与做法
        </h2>
        <p class="text-sm leading-relaxed text-on-surface-variant">
          收藏的图文素材已保存。点击下方「编辑」补充食材、步骤、分类等信息。
        </p>
      </section>
    </div>

    <!-- Bottom sticky actions -->
    <div
      v-if="!manageMode"
      class="fixed bottom-6 left-4 right-4 z-40 mx-auto max-w-3xl"
    >
      <div
        class="flex items-center gap-2 rounded-full bg-white/78 p-2 shadow-[0_8px_32px_rgba(28,29,27,0.12)] backdrop-blur-2xl saturate-[190%]"
      >
        <button
          type="button"
          class="press-spring flex h-12 flex-1 items-center justify-center gap-1.5 rounded-full bg-white text-[13px] font-semibold text-error shadow-sm"
          @click="remove"
        >
          <span class="material-symbols-outlined text-[18px]">delete</span>
          删除
        </button>
        <button
          type="button"
          class="press-spring flex h-12 flex-[1.4] items-center justify-center gap-1.5 rounded-full bg-primary text-[13px] font-semibold text-on-primary shadow-md"
          @click="editOpen = true"
        >
          <span class="material-symbols-outlined text-[18px]">edit</span>
          编辑菜谱
        </button>
      </div>
    </div>

    <!-- 管理操作栏 -->
    <Transition name="manage-bar">
      <div v-if="manageMode" class="manage-bar">
        <button
          class="manage-bar__btn"
          :disabled="!selectedCount || deleting"
          @click="deleteSelected"
        >
          <span class="material-symbols-outlined text-[18px]">delete</span>
          删除{{ selectedCount ? ` ${selectedCount} 张` : '' }}
        </button>
      </div>
    </Transition>
  </div>

  <div v-else-if="loading" class="p-8 text-center text-on-surface-variant">加载中…</div>

  <div v-else class="p-8 text-center text-on-surface-variant">
    菜谱不存在或已删除。
    <button class="ml-1 font-medium text-primary underline" @click="router.push('/recipe')">
      返回菜谱
    </button>
  </div>

  <RecipeEditSheet v-model:open="editOpen" :recipe="recipe" @save="onSave" />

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
  background: var(--color-error);
  color: var(--color-on-error);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  transition:
    opacity 0.2s ease,
    transform 0.15s ease;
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
