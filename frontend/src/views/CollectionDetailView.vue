<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ActionSheet from '../components/ActionSheet.vue'
import ImageViewer from '../components/ImageViewer.vue'
import { useSwipeBack } from '../composables/useSwipeBack'
import {
  KIND_LABELS,
  RECIPE_CATEGORIES,
  RECIPE_DIFFICULTIES,
  deleteCollection,
  getCollection,
  updateCollection,
  uploadCollectionImage,
  type ApiCollection,
  type CollectionKind,
  type CollectionStatus,
} from '../api/collections'
import { createTodo } from '../api/todos'
import { relativeTime } from '../utils/date'
import { stripHashtags } from '../utils/text'

defineOptions({ name: 'CollectionDetailView' })

interface RecipeIngredient {
  name: string
  amount?: string
  group?: string
}

const route = useRoute()
const router = useRouter()

function goBack() {
  if (window.history.length > 1) router.back()
  else router.push('/collection')
}
const { style: swipeStyle, handlers: swipeHandlers } = useSwipeBack(goBack)

const item = ref<ApiCollection | null>(null)
const loading = ref(true)
const saving = ref(false)
const editOpen = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const viewerOpen = ref(false)
const viewerIndex = ref(0)
const toast = ref('')
const importing = ref(false)
const checkedIngredients = ref<Set<number>>(new Set())

const editName = ref('')
const editDesc = ref('')
const editKind = ref<CollectionKind>('note')
const editStatus = ref<CollectionStatus>('saved')
const editTags = ref('')
const editYarn = ref('')
const editColor = ref('')
const editNote = ref('')
const editCategory = ref('家常菜')
const editTime = ref(30)
const editDifficulty = ref('简单')
const editServings = ref(1)
const editIngredients = ref<RecipeIngredient[]>([{ name: '', amount: '' }])
const editSteps = ref<string[]>([''])

const imageUrls = computed(() =>
  (item.value?.images || [])
    .map((img) => img.url || '')
    .filter(Boolean),
)

const coverUrl = computed(
  () => item.value?.cover_url || imageUrls.value[0] || '',
)

const isRecipe = computed(() => item.value?.kind === 'recipe')

const recipePayload = computed(() => {
  const p = item.value?.payload || {}
  return {
    category: String(p.category || ''),
    timeMinutes: typeof p.timeMinutes === 'number' ? p.timeMinutes : null,
    difficulty: String(p.difficulty || ''),
    servings: typeof p.servings === 'number' ? p.servings : null,
    calories: typeof p.calories === 'number' ? p.calories : null,
    protein: typeof p.protein === 'number' ? p.protein : null,
    carbs: typeof p.carbs === 'number' ? p.carbs : null,
    fat: typeof p.fat === 'number' ? p.fat : null,
    ingredients: Array.isArray(p.ingredients)
      ? (p.ingredients as RecipeIngredient[]).filter((i) => i?.name)
      : [],
    steps: Array.isArray(p.steps)
      ? (p.steps as unknown[]).map((s) => String(s)).filter(Boolean)
      : [],
  }
})

const hasNutrition = computed(() => {
  const p = recipePayload.value
  return p.calories != null || p.protein != null || p.carbs != null || p.fat != null
})

const nutritionBars = computed(() => {
  const p = recipePayload.value
  const protein = p.protein ?? 0
  const carbs = p.carbs ?? 0
  const fat = p.fat ?? 0
  const total = protein * 4 + carbs * 4 + fat * 9
  if (total <= 0) return null
  return {
    proteinPct: Math.round(((protein * 4) / total) * 100),
    carbsPct: Math.round(((carbs * 4) / total) * 100),
    fatPct: Math.round(((fat * 9) / total) * 100),
    protein,
    carbs,
    fat,
  }
})

const mainIngredients = computed(() =>
  recipePayload.value.ingredients.filter(
    (i) => !i.group || i.group === '主料' || i.group === 'main',
  ),
)

const sideIngredients = computed(() =>
  recipePayload.value.ingredients.filter(
    (i) => i.group === '辅料' || i.group === '调味' || i.group === 'side' || i.group === 'seasoning',
  ),
)

const ungroupedIngredients = computed(() => {
  if (sideIngredients.value.length || mainIngredients.value.length !== recipePayload.value.ingredients.length) {
    return recipePayload.value.ingredients.filter(
      (i) =>
        i.group &&
        i.group !== '主料' &&
        i.group !== 'main' &&
        i.group !== '辅料' &&
        i.group !== '调味' &&
        i.group !== 'side' &&
        i.group !== 'seasoning',
    )
  }
  return recipePayload.value.ingredients
})

const displayMainIngredients = computed(() => {
  if (mainIngredients.value.length) return mainIngredients.value
  if (!sideIngredients.value.length) return recipePayload.value.ingredients
  return []
})

async function load() {
  loading.value = true
  try {
    item.value = await getCollection(String(route.params.id))
    checkedIngredients.value = new Set()
  } catch (error) {
    console.error('[collection detail] load failed', error)
    item.value = null
  } finally {
    loading.value = false
  }
}

watch(
  () => route.params.id,
  () => {
    void load()
  },
)

function showToast(message: string) {
  toast.value = message
  window.setTimeout(() => {
    if (toast.value === message) toast.value = ''
  }, 2200)
}

function openEdit() {
  const cur = item.value
  if (!cur) return
  editName.value = cur.name
  editDesc.value = cur.description
  editKind.value = cur.kind
  editStatus.value = (cur.status as CollectionStatus) || 'saved'
  editTags.value = (cur.tags || []).join(', ')
  editYarn.value = String(cur.payload?.yarn_name || '')
  editColor.value = String(cur.payload?.color || '')
  editNote.value = String(cur.payload?.note || '')
  editCategory.value = String(cur.payload?.category || '家常菜')
  editTime.value = Number(cur.payload?.timeMinutes || 30)
  editDifficulty.value = String(cur.payload?.difficulty || '简单')
  editServings.value = Number(cur.payload?.servings || 1)
  const ings = Array.isArray(cur.payload?.ingredients)
    ? (cur.payload.ingredients as RecipeIngredient[])
    : []
  editIngredients.value = ings.length
    ? ings.map((i) => ({ name: i.name || '', amount: i.amount || '', group: i.group }))
    : [{ name: '', amount: '' }]
  const steps = Array.isArray(cur.payload?.steps) ? (cur.payload.steps as unknown[]) : []
  editSteps.value = steps.length ? steps.map((s) => String(s)) : ['']
  editOpen.value = true
}

async function saveEdit() {
  if (!item.value || saving.value) return
  saving.value = true
  try {
    const tags = editTags.value
      .split(/[,，\s]+/)
      .map((t) => t.trim())
      .filter(Boolean)
      .slice(0, 20)
    const payload: Record<string, unknown> = { ...(item.value.payload || {}) }
    if (editKind.value === 'crochet') {
      payload.yarn_name = editYarn.value.trim() || undefined
      payload.color = editColor.value.trim() || undefined
      payload.note = editNote.value.trim() || undefined
    }
    if (editKind.value === 'recipe') {
      payload.category = editCategory.value
      payload.timeMinutes = editTime.value
      payload.difficulty = editDifficulty.value
      payload.servings = editServings.value
      payload.ingredients = editIngredients.value
        .map((i) => ({
          name: i.name.trim(),
          amount: i.amount?.trim() || '',
          ...(i.group ? { group: i.group } : {}),
        }))
        .filter((i) => i.name)
      payload.steps = editSteps.value.map((s) => s.trim()).filter(Boolean)
    }
    item.value = await updateCollection(item.value.id, {
      name: editName.value.trim(),
      description: editDesc.value.trim(),
      kind: editKind.value,
      status: editKind.value === 'crochet' ? editStatus.value : 'saved',
      tags,
      payload,
    })
    editOpen.value = false
  } catch (error) {
    console.error('[collection detail] save failed', error)
    showToast('保存失败')
  } finally {
    saving.value = false
  }
}

async function onUpload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !item.value) return
  try {
    item.value = await uploadCollectionImage(item.value.id, file)
  } catch (error) {
    console.error('[collection detail] upload failed', error)
    showToast('上传失败')
  } finally {
    input.value = ''
  }
}

async function onDelete() {
  if (!item.value) return
  if (!confirm('确定删除这条收藏？')) return
  await deleteCollection(item.value.id)
  router.replace('/collection')
}

function openCover() {
  if (!imageUrls.value.length) return
  viewerIndex.value = 0
  viewerOpen.value = true
}

function toggleIngredient(index: number) {
  const next = new Set(checkedIngredients.value)
  if (next.has(index)) next.delete(index)
  else next.add(index)
  checkedIngredients.value = next
}

function todayIso() {
  const d = new Date()
  const m = `${d.getMonth() + 1}`.padStart(2, '0')
  const day = `${d.getDate()}`.padStart(2, '0')
  return `${d.getFullYear()}-${m}-${day}`
}

async function importIngredientsToTodo() {
  if (!item.value || importing.value) return
  const list = recipePayload.value.ingredients
  if (!list.length) {
    showToast('还没有食材，先编辑补充')
    return
  }
  importing.value = true
  try {
    const due = todayIso()
    const pending = list.filter((_, i) => !checkedIngredients.value.has(i))
    const targets = pending.length ? pending : list
    await Promise.all(
      targets.slice(0, 12).map((ing) =>
        createTodo({
          title: `买：${ing.name}${ing.amount ? ` ${ing.amount}` : ''}`,
          due_date: due,
          note: `来自菜谱「${item.value!.name}」`,
          tag: '菜谱',
          priority: 'normal',
        }),
      ),
    )
    showToast(`已导入 ${Math.min(targets.length, 12)} 项待办`)
  } catch (error) {
    console.error('[collection detail] import todos failed', error)
    showToast('导入待办失败')
  } finally {
    importing.value = false
  }
}

async function shareRecipe() {
  if (!item.value) return
  const text = `${item.value.name}\n${stripHashtags(item.value.description || '')}`.trim()
  try {
    if (navigator.share) {
      await navigator.share({ title: item.value.name, text })
      return
    }
  } catch {
    /* user cancel */
    return
  }
  try {
    await navigator.clipboard.writeText(text)
    showToast('已复制到剪贴板')
  } catch {
    showToast('分享暂不可用')
  }
}

function addEditIngredient() {
  editIngredients.value.push({ name: '', amount: '' })
}

function removeEditIngredient(i: number) {
  if (editIngredients.value.length <= 1) return
  editIngredients.value.splice(i, 1)
}

function addEditStep() {
  editSteps.value.push('')
}

function removeEditStep(i: number) {
  if (editSteps.value.length <= 1) return
  editSteps.value.splice(i, 1)
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="collection-detail" :style="swipeStyle" v-on="swipeHandlers">
    <div v-if="loading" class="px-4 py-20 text-center text-sm text-[var(--text-muted)]">加载中…</div>
    <div v-else-if="!item" class="px-4 py-20 text-center text-sm text-[var(--text-muted)]">
      收藏不存在或已删除
      <button type="button" class="mt-3 block w-full text-primary" @click="goBack">返回</button>
    </div>

    <!-- ========== 菜谱详情（Stitch 布局） ========== -->
    <template v-else-if="isRecipe">
      <div class="relative h-80 overflow-hidden bg-surface-container-high">
        <button
          type="button"
          class="h-full w-full"
          :aria-label="coverUrl ? '查看封面' : '暂无封面'"
          @click="openCover"
        >
          <img
            v-if="coverUrl"
            :src="coverUrl"
            :alt="item.name"
            class="h-full w-full object-cover"
          />
          <div
            v-else
            class="flex h-full w-full items-center justify-center bg-secondary-container/30 text-primary/35"
          >
            <span class="material-symbols-outlined text-[64px]">restaurant_menu</span>
          </div>
        </button>
        <div
          class="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/60 via-black/10 to-transparent"
        ></div>

        <div class="absolute left-4 right-4 top-4 z-10 flex items-center justify-between">
          <button
            type="button"
            class="flex h-10 w-10 items-center justify-center rounded-full bg-white/80 text-on-surface shadow-md backdrop-blur-xl active:scale-95"
            aria-label="返回"
            @click="goBack"
          >
            <span class="material-symbols-outlined text-[20px] -ml-0.5">arrow_back_ios_new</span>
          </button>
          <div class="flex items-center gap-2">
            <button
              type="button"
              class="flex h-10 w-10 items-center justify-center rounded-full bg-white/80 text-on-surface shadow-md backdrop-blur-xl active:scale-95"
              aria-label="编辑"
              @click="openEdit"
            >
              <span class="material-symbols-outlined text-[20px]">edit</span>
            </button>
            <button
              type="button"
              class="flex h-10 w-10 items-center justify-center rounded-full bg-white/80 text-on-surface shadow-md backdrop-blur-xl active:scale-95"
              aria-label="分享"
              @click="shareRecipe"
            >
              <span class="material-symbols-outlined text-[20px]">share</span>
            </button>
          </div>
        </div>

        <div
          class="absolute bottom-6 left-4 right-4 flex items-center justify-between text-white"
        >
          <span
            class="rounded-full bg-black/40 px-3 py-1 text-[12px] font-medium tracking-wide backdrop-blur-md"
          >
            {{ recipePayload.category || '拾光私房' }}
          </span>
          <span
            v-if="item.source?.author"
            class="rounded-full bg-black/40 px-3 py-1 text-[12px] backdrop-blur-md"
          >
            @{{ item.source.author }}
          </span>
        </div>
      </div>

      <div class="relative z-20 -mt-4 px-4 pb-32">
        <!-- 信息卡 -->
        <div class="flex flex-col rounded-2xl bg-surface-card p-4 shadow-md">
          <div
            class="mb-1 flex items-center justify-between text-[12px] text-[var(--text-muted)]"
          >
            <span>更新于 {{ relativeTime(item.updated_at) }}</span>
            <button
              type="button"
              class="flex items-center gap-0.5 text-[13px] font-semibold text-primary"
              @click="openEdit"
            >
              <span class="material-symbols-outlined text-[16px]">history_edu</span>
              编辑补充
            </button>
          </div>
          <h1
            class="mb-3 font-display text-[30px] font-semibold leading-[38px] tracking-tight text-on-surface"
          >
            {{ item.name }}
          </h1>

          <div class="mb-4 flex flex-wrap items-center gap-1.5">
            <span
              v-if="recipePayload.timeMinutes"
              class="flex items-center gap-1 rounded-full bg-[var(--warm-tint)] px-2.5 py-1 text-[12px] font-medium text-primary"
            >
              <span class="material-symbols-outlined text-[14px]">schedule</span>
              {{ recipePayload.timeMinutes }}分钟
            </span>
            <span
              v-if="recipePayload.calories != null"
              class="flex items-center gap-1 rounded-full bg-[var(--warm-tint)] px-2.5 py-1 text-[12px] font-medium text-primary"
            >
              <span class="material-symbols-outlined text-[14px]">local_fire_department</span>
              {{ recipePayload.calories }} kcal
            </span>
            <span
              v-if="recipePayload.difficulty"
              class="rounded-full bg-[var(--warm-tint)] px-2.5 py-1 text-[12px] font-medium text-primary"
            >
              {{ recipePayload.difficulty }}
            </span>
            <span
              v-if="recipePayload.servings"
              class="rounded-full bg-[var(--warm-tint)] px-2.5 py-1 text-[12px] font-medium text-primary"
            >
              {{ recipePayload.servings }}人份
            </span>
            <span
              v-for="tag in (item.tags || []).slice(0, 4)"
              :key="tag"
              class="rounded-full bg-[var(--warm-tint)] px-2.5 py-1 text-[12px] font-medium text-primary"
            >
              {{ tag }}
            </span>
          </div>

          <!-- 营养：有数据才显示 -->
          <div
            v-if="hasNutrition && nutritionBars"
            class="flex flex-col rounded-xl bg-surface-container-low p-3"
          >
            <div class="mb-2 flex items-center justify-between text-[13px] font-semibold text-on-surface">
              <span>宏量营养结构</span>
              <span
                v-if="recipePayload.calories != null"
                class="text-[12px] font-medium text-[var(--text-muted)]"
              >总热量 {{ recipePayload.calories }} kcal</span>
            </div>
            <div class="mb-2 flex h-2.5 overflow-hidden rounded-full bg-surface-variant">
              <div class="h-full bg-primary" :style="{ width: `${nutritionBars.proteinPct}%` }"></div>
              <div
                class="h-full bg-secondary-container"
                :style="{ width: `${nutritionBars.carbsPct}%` }"
              ></div>
              <div
                class="h-full bg-tertiary-fixed-dim"
                :style="{ width: `${nutritionBars.fatPct}%` }"
              ></div>
            </div>
            <div
              class="flex flex-wrap items-center justify-between gap-2 text-[12px] text-on-surface-variant"
            >
              <span class="flex items-center gap-1">
                <span class="h-2 w-2 rounded-full bg-primary"></span>
                蛋白质 {{ nutritionBars.protein }}g
              </span>
              <span class="flex items-center gap-1">
                <span class="h-2 w-2 rounded-full bg-secondary-container"></span>
                碳水 {{ nutritionBars.carbs }}g
              </span>
              <span class="flex items-center gap-1">
                <span class="h-2 w-2 rounded-full bg-tertiary-fixed-dim"></span>
                脂肪 {{ nutritionBars.fat }}g
              </span>
            </div>
          </div>

          <p
            v-if="item.description"
            class="mt-3 whitespace-pre-wrap text-[14px] leading-relaxed text-on-surface-variant"
          >
            {{ stripHashtags(item.description) }}
          </p>
        </div>

        <!-- 食材 -->
        <section class="mt-6 flex flex-col">
          <div class="mb-3 flex items-center justify-between">
            <div class="flex items-center gap-1.5">
              <span class="material-symbols-outlined text-[22px] text-primary">restaurant_menu</span>
              <h2 class="font-display text-[20px] font-medium text-on-surface">食材清单</h2>
              <span
                v-if="recipePayload.servings"
                class="text-[12px] text-[var(--text-muted)]"
              >（{{ recipePayload.servings }}人份）</span>
            </div>
            <button
              type="button"
              class="flex items-center gap-1 rounded-full bg-secondary-container px-3 py-1.5 text-[13px] font-semibold text-on-secondary-container shadow-sm active:scale-95 disabled:opacity-50"
              :disabled="importing || !recipePayload.ingredients.length"
              @click="importIngredientsToTodo"
            >
              <span class="material-symbols-outlined text-[16px]">add_shopping_cart</span>
              <span>{{ importing ? '导入中…' : '一键导入待办' }}</span>
            </button>
          </div>

          <div
            v-if="recipePayload.ingredients.length"
            class="flex flex-col gap-4 rounded-2xl bg-surface-card p-4 shadow-sm"
          >
            <div v-if="displayMainIngredients.length">
              <div
                class="mb-2 flex items-center justify-between text-[13px] font-semibold text-primary"
              >
                <span>{{ sideIngredients.length ? '主料' : '食材' }}</span>
                <span class="text-[12px] font-medium text-[var(--text-muted)]">
                  {{ checkedIngredients.size }} 已勾 / {{ recipePayload.ingredients.length }} 项
                </span>
              </div>
              <div class="flex flex-col gap-1">
                <button
                  v-for="(ing, i) in displayMainIngredients"
                  :key="`m-${i}-${ing.name}`"
                  type="button"
                  class="flex items-center justify-between py-1.5 text-left"
                  @click="toggleIngredient(recipePayload.ingredients.indexOf(ing))"
                >
                  <span class="flex min-w-0 items-center gap-2">
                    <span
                      class="material-symbols-outlined text-[18px]"
                      :class="
                        checkedIngredients.has(recipePayload.ingredients.indexOf(ing))
                          ? 'filled-icon text-primary'
                          : 'text-[var(--text-muted)]'
                      "
                    >{{
                      checkedIngredients.has(recipePayload.ingredients.indexOf(ing))
                        ? 'check_circle'
                        : 'radio_button_unchecked'
                    }}</span>
                    <span class="truncate text-[15px] text-on-surface">{{ ing.name }}</span>
                  </span>
                  <span
                    v-if="ing.amount"
                    class="shrink-0 text-[13px] font-semibold text-[var(--text-muted)]"
                  >{{ ing.amount }}</span>
                </button>
              </div>
            </div>

            <template v-if="sideIngredients.length">
              <div class="h-px w-full bg-surface-variant"></div>
              <div>
                <div class="mb-2 text-[13px] font-semibold text-primary">调味及辅料</div>
                <div class="grid grid-cols-2 gap-2">
                  <div
                    v-for="(ing, i) in sideIngredients"
                    :key="`s-${i}-${ing.name}`"
                    class="flex items-center justify-between rounded-lg bg-surface-container-low px-2.5 py-1.5"
                  >
                    <span class="truncate text-[14px] text-on-surface">{{ ing.name }}</span>
                    <span
                      v-if="ing.amount"
                      class="shrink-0 text-[12px] font-semibold text-[var(--text-muted)]"
                    >{{ ing.amount }}</span>
                  </div>
                </div>
              </div>
            </template>

            <div v-if="ungroupedIngredients.length && sideIngredients.length" class="flex flex-col gap-1">
              <button
                v-for="(ing, i) in ungroupedIngredients"
                :key="`u-${i}-${ing.name}`"
                type="button"
                class="flex items-center justify-between py-1.5 text-left"
                @click="toggleIngredient(recipePayload.ingredients.indexOf(ing))"
              >
                <span class="flex min-w-0 items-center gap-2">
                  <span class="material-symbols-outlined text-[18px] text-[var(--text-muted)]"
                  >radio_button_unchecked</span>
                  <span class="truncate text-[15px]">{{ ing.name }}</span>
                </span>
                <span v-if="ing.amount" class="text-[13px] text-[var(--text-muted)]">{{
                  ing.amount
                }}</span>
              </button>
            </div>
          </div>

          <div
            v-else
            class="rounded-2xl bg-surface-card px-4 py-6 text-center shadow-sm"
          >
            <p class="text-[14px] text-[var(--text-muted)]">还没有食材清单</p>
            <button
              type="button"
              class="mt-3 rounded-full bg-primary px-4 py-2 text-[13px] font-semibold text-on-primary"
              @click="openEdit"
            >
              编辑补充
            </button>
          </div>
        </section>

        <!-- 步骤 -->
        <section class="mt-6 flex flex-col">
          <div class="mb-3 flex items-center justify-between">
            <div class="flex items-center gap-1.5">
              <span class="material-symbols-outlined text-[22px] text-primary"
              >format_list_numbered</span>
              <h2 class="font-display text-[20px] font-medium text-on-surface">烹饪步骤</h2>
            </div>
            <span
              v-if="recipePayload.steps.length"
              class="text-[12px] text-[var(--text-muted)]"
            >共 {{ recipePayload.steps.length }} 步</span>
          </div>

          <div v-if="recipePayload.steps.length" class="flex flex-col gap-3">
            <div
              v-for="(step, i) in recipePayload.steps"
              :key="i"
              class="flex flex-col rounded-2xl bg-surface-card p-4 shadow-sm"
            >
              <div class="mb-2 flex items-center gap-2">
                <span
                  class="flex h-6 w-6 items-center justify-center rounded-full bg-primary text-[13px] font-semibold text-on-primary"
                >{{ i + 1 }}</span>
                <span class="text-[13px] font-semibold text-on-surface">第 {{ i + 1 }} 步</span>
              </div>
              <p class="text-[15px] leading-relaxed text-on-surface-variant">{{ step }}</p>
            </div>
          </div>

          <div
            v-else
            class="rounded-2xl bg-surface-card px-4 py-6 text-center shadow-sm"
          >
            <p class="text-[14px] text-[var(--text-muted)]">还没有烹饪步骤</p>
            <button
              type="button"
              class="mt-3 rounded-full bg-primary px-4 py-2 text-[13px] font-semibold text-on-primary"
              @click="openEdit"
            >
              编辑补充
            </button>
          </div>
        </section>

        <!-- 多图 -->
        <section v-if="imageUrls.length > 1" class="mt-6">
          <h2 class="mb-3 font-display text-[20px] font-medium text-on-surface">全部图片</h2>
          <div class="grid grid-cols-3 gap-2">
            <button
              v-for="(url, idx) in imageUrls"
              :key="url + idx"
              type="button"
              class="aspect-square overflow-hidden rounded-xl"
              @click="viewerIndex = idx; viewerOpen = true"
            >
              <img :src="url" alt="" class="h-full w-full object-cover" />
            </button>
          </div>
        </section>

        <div class="mt-8 flex justify-center gap-3 pb-4">
          <button
            type="button"
            class="rounded-full bg-surface-container px-4 py-2 text-[12px] text-on-surface-variant"
            @click="fileInput?.click()"
          >
            添加图片
          </button>
          <button
            type="button"
            class="rounded-full bg-error-container px-4 py-2 text-[12px] text-on-error-container"
            @click="onDelete"
          >
            删除菜谱
          </button>
        </div>
      </div>

      <!-- 底栏操作 -->
      <div
        class="pointer-events-none fixed inset-x-0 bottom-6 z-40 px-4"
      >
        <div
          class="pointer-events-auto mx-auto flex max-w-3xl items-center gap-2 rounded-full bg-white/85 p-2 shadow-[0_8px_32px_rgba(28,29,27,0.12)] backdrop-blur-2xl"
        >
          <button
            type="button"
            disabled
            class="flex h-12 flex-1 cursor-not-allowed items-center justify-center gap-1.5 rounded-full bg-surface-card text-[13px] font-semibold text-outline opacity-55 shadow-sm"
            title="筹备中"
          >
            <span class="material-symbols-outlined text-[18px]">add_task</span>
            <span>记入今日饮食</span>
          </button>
          <button
            type="button"
            disabled
            class="flex h-12 flex-[1.4] cursor-not-allowed items-center justify-center gap-1.5 rounded-full bg-primary/50 text-[13px] font-semibold text-on-primary opacity-70 shadow-md"
            title="筹备中"
          >
            <span class="material-symbols-outlined text-[18px]">timer</span>
            <span>烹饪计时 · 筹备中</span>
          </button>
        </div>
      </div>
    </template>

    <!-- ========== 钩织 / 其它通用详情 ========== -->
    <template v-else-if="item">
      <header
        class="sticky top-0 z-20 flex items-center justify-between bg-canvas-bg/90 px-3 py-2 backdrop-blur-xl"
      >
        <button
          type="button"
          class="flex h-10 w-10 items-center justify-center rounded-full"
          aria-label="返回"
          @click="goBack"
        >
          <span class="material-symbols-outlined">arrow_back</span>
        </button>
        <div class="flex items-center gap-1">
          <button
            type="button"
            class="flex h-10 w-10 items-center justify-center rounded-full"
            aria-label="上传图片"
            @click="fileInput?.click()"
          >
            <span class="material-symbols-outlined">add_photo_alternate</span>
          </button>
          <button
            type="button"
            class="flex h-10 w-10 items-center justify-center rounded-full"
            aria-label="编辑"
            @click="openEdit"
          >
            <span class="material-symbols-outlined">edit</span>
          </button>
          <button
            type="button"
            class="flex h-10 w-10 items-center justify-center rounded-full text-error"
            aria-label="删除"
            @click="onDelete"
          >
            <span class="material-symbols-outlined">delete</span>
          </button>
        </div>
      </header>

      <div class="mx-auto max-w-3xl space-y-4 px-4 pb-16">
        <div
          class="relative h-52 overflow-hidden rounded-2xl bg-surface-container"
          @click="openCover"
        >
          <img
            v-if="coverUrl"
            :src="coverUrl"
            :alt="item.name"
            class="h-full w-full object-cover"
          />
          <div v-else class="flex h-full items-center justify-center text-primary/30">
            <span class="material-symbols-outlined text-[48px]">bookmarks</span>
          </div>
          <span
            class="absolute left-3 top-3 rounded-full bg-black/45 px-2.5 py-1 text-[11px] font-semibold text-white backdrop-blur"
          >{{ KIND_LABELS[item.kind] }}</span>
        </div>

        <div>
          <h1 class="font-display text-[28px] font-semibold leading-tight text-on-surface">
            {{ item.name }}
          </h1>
          <p class="mt-1 text-[12px] text-[var(--text-muted)]">
            更新于 {{ relativeTime(item.updated_at) }}
            <span v-if="item.source?.author"> · @{{ item.source.author }}</span>
          </p>
        </div>

        <div v-if="item.tags?.length" class="flex flex-wrap gap-1.5">
          <span
            v-for="tag in item.tags"
            :key="tag"
            class="rounded-full bg-secondary-container/70 px-2.5 py-0.5 text-[11px] font-semibold text-on-secondary-container"
          >#{{ tag }}</span>
        </div>

        <section v-if="item.kind === 'crochet'" class="stitch-card rounded-2xl p-4 shadow-sm">
          <h2 class="text-[14px] font-semibold text-on-surface">钩织进度</h2>
          <p class="mt-2 text-[13px] text-on-surface-variant">
            状态：{{ item.status || '—' }}
            <span v-if="item.payload?.yarn_name"> · {{ item.payload.yarn_name }}</span>
            <span v-if="item.payload?.color"> · {{ item.payload.color }}</span>
          </p>
          <p v-if="item.payload?.note" class="mt-2 text-[13px] leading-relaxed text-on-surface">
            {{ stripHashtags(String(item.payload.note)) }}
          </p>
        </section>

        <section class="stitch-card rounded-2xl p-4 shadow-sm">
          <h2 class="text-[14px] font-semibold text-on-surface">描述</h2>
          <p class="mt-2 whitespace-pre-wrap text-[14px] leading-relaxed text-on-surface-variant">
            {{ stripHashtags(item.description) || '暂无描述' }}
          </p>
        </section>

        <div v-if="imageUrls.length > 1" class="grid grid-cols-3 gap-2">
          <button
            v-for="(url, idx) in imageUrls"
            :key="url + idx"
            type="button"
            class="aspect-square overflow-hidden rounded-xl"
            @click="viewerIndex = idx; viewerOpen = true"
          >
            <img :src="url" alt="" class="h-full w-full object-cover" />
          </button>
        </div>
      </div>
    </template>

    <input ref="fileInput" type="file" accept="image/*" class="hidden" @change="onUpload" />

    <Transition name="fade">
      <div
        v-if="toast"
        class="fixed left-1/2 top-20 z-[120] -translate-x-1/2 rounded-full bg-on-surface px-4 py-2 text-[13px] font-medium text-white shadow-lg"
      >
        {{ toast }}
      </div>
    </Transition>

    <ImageViewer v-model:open="viewerOpen" :images="imageUrls" :start-index="viewerIndex" />

    <ActionSheet
      v-model:open="editOpen"
      title="编辑收藏"
      confirm-label="保存"
      :confirm-disabled="!editName.trim() || saving"
      @confirm="saveEdit"
    >
      <div class="max-h-[60vh] space-y-3 overflow-y-auto px-1 pb-2">
        <input
          v-model="editName"
          class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm outline-none ring-1 ring-black/5"
          placeholder="名称"
        />
        <textarea
          v-model="editDesc"
          rows="3"
          class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm outline-none ring-1 ring-black/5"
          placeholder="描述"
        />
        <div class="flex flex-wrap gap-2">
          <button
            v-for="(label, kind) in KIND_LABELS"
            :key="kind"
            type="button"
            class="rounded-full px-3 py-1 text-[12px] font-semibold"
            :class="
              editKind === kind
                ? 'bg-primary text-on-primary'
                : 'bg-surface-container text-on-surface-variant'
            "
            @click="editKind = kind as CollectionKind"
          >
            {{ label }}
          </button>
        </div>
        <template v-if="editKind === 'crochet'">
          <select
            v-model="editStatus"
            class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
          >
            <option value="draft">草稿</option>
            <option value="in_progress">进行中</option>
            <option value="completed">已完结</option>
            <option value="archived">归档</option>
          </select>
          <input
            v-model="editYarn"
            class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
            placeholder="纱线"
          />
          <input
            v-model="editColor"
            class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
            placeholder="颜色"
          />
          <textarea
            v-model="editNote"
            rows="2"
            class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
            placeholder="笔记"
          />
        </template>
        <template v-if="editKind === 'recipe'">
          <select
            v-model="editCategory"
            class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
          >
            <option v-for="c in RECIPE_CATEGORIES" :key="c" :value="c">{{ c }}</option>
          </select>
          <div class="grid grid-cols-3 gap-2">
            <input
              v-model.number="editTime"
              type="number"
              class="rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
              placeholder="分钟"
            />
            <select
              v-model="editDifficulty"
              class="rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
            >
              <option v-for="d in RECIPE_DIFFICULTIES" :key="d" :value="d">{{ d }}</option>
            </select>
            <input
              v-model.number="editServings"
              type="number"
              min="1"
              class="rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
              placeholder="人份"
            />
          </div>

          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-[13px] font-semibold text-on-surface">食材</span>
              <button
                type="button"
                class="text-[12px] font-semibold text-primary"
                @click="addEditIngredient"
              >
                + 添加
              </button>
            </div>
            <div
              v-for="(ing, i) in editIngredients"
              :key="i"
              class="flex items-center gap-2"
            >
              <input
                v-model="ing.name"
                class="min-w-0 flex-1 rounded-xl bg-surface-container-low px-3 py-2 text-sm"
                placeholder="名称"
              />
              <input
                v-model="ing.amount"
                class="w-20 rounded-xl bg-surface-container-low px-2 py-2 text-sm"
                placeholder="用量"
              />
              <button
                type="button"
                class="text-outline"
                :disabled="editIngredients.length <= 1"
                @click="removeEditIngredient(i)"
              >
                <span class="material-symbols-outlined text-[18px]">close</span>
              </button>
            </div>
          </div>

          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-[13px] font-semibold text-on-surface">步骤</span>
              <button
                type="button"
                class="text-[12px] font-semibold text-primary"
                @click="addEditStep"
              >
                + 添加
              </button>
            </div>
            <div v-for="(_, i) in editSteps" :key="i" class="flex items-start gap-2">
              <span
                class="mt-2 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary text-[11px] text-on-primary"
              >{{ i + 1 }}</span>
              <textarea
                v-model="editSteps[i]"
                rows="2"
                class="min-w-0 flex-1 rounded-xl bg-surface-container-low px-3 py-2 text-sm"
                placeholder="步骤说明"
              />
              <button
                type="button"
                class="mt-1 text-outline"
                :disabled="editSteps.length <= 1"
                @click="removeEditStep(i)"
              >
                <span class="material-symbols-outlined text-[18px]">close</span>
              </button>
            </div>
          </div>
        </template>
        <input
          v-model="editTags"
          class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-sm"
          placeholder="标签，逗号分隔"
        />
      </div>
    </ActionSheet>
  </div>
</template>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
