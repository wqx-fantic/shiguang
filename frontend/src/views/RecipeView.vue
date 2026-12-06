<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ActionSheet from '../components/ActionSheet.vue'
import EmptyState from '../components/EmptyState.vue'
import PageTitle from '../components/PageTitle.vue'
import { usePageAction } from '../composables/usePageChrome'
import { usePageRefresh } from '../composables/usePageRefresh'
import {
  RECIPE_CATEGORIES,
  createRecipe,
  listRecipes,
  type ApiRecipe,
  type RecipePayload,
} from '../api/recipes'
import { relativeTime } from '../utils/date'

defineOptions({ name: 'RecipeView' })

const router = useRouter()
const recipes = ref<ApiRecipe[]>([])
const loading = ref(true)
const open = ref(false)
const name = ref('')
const categoryFilter = ref<string>('all')
const saving = ref(false)

usePageAction(() => ({
  label: '录入菜谱',
  icon: 'restaurant_menu',
  onClick: () => {
    open.value = true
  },
}))

function recipePayload(recipe: ApiRecipe): RecipePayload {
  return (recipe.payload ?? {}) as RecipePayload
}

function recipeCategory(recipe: ApiRecipe): string {
  return recipePayload(recipe).category?.trim() || ''
}

const categoryChips = computed(() => {
  const counts = new Map<string, number>()
  for (const recipe of recipes.value) {
    const cat = recipeCategory(recipe)
    if (cat) counts.set(cat, (counts.get(cat) ?? 0) + 1)
  }
  const known = RECIPE_CATEGORIES.filter((c) => counts.has(c))
  const extras = [...counts.keys()].filter((c) => !RECIPE_CATEGORIES.includes(c as (typeof RECIPE_CATEGORIES)[number]))
  return [
    { id: 'all', label: `全部 · ${recipes.value.length}` },
    ...[...known, ...extras].map((c) => ({ id: c, label: c })),
  ]
})

const filteredRecipes = computed(() => {
  if (categoryFilter.value === 'all') return recipes.value
  return recipes.value.filter((r) => recipeCategory(r) === categoryFilter.value)
})

/** 灵感卡：优先有封面的第一道，否则列表第一道；无菜谱则不展示 */
const featured = computed(() => {
  if (!recipes.value.length) return null
  return recipes.value.find((r) => r.cover_url) ?? recipes.value[0] ?? null
})

const listRecipesOnly = computed(() => {
  const featId = featured.value?.id
  return filteredRecipes.value.filter((r) => r.id !== featId)
})

function openDetail(id: string) {
  router.push(`/recipe/${id}`)
}

function goSearch() {
  router.push({ path: '/search/recipe' })
}

function metaLine(recipe: ApiRecipe) {
  const p = recipePayload(recipe)
  const parts: string[] = []
  if (p.timeMinutes) parts.push(`${p.timeMinutes} 分钟`)
  if (p.difficulty) parts.push(p.difficulty)
  if (recipe.source?.platform === 'manual') parts.push('自建')
  else if (recipe.source?.author) parts.push(recipe.source.author)
  else parts.push(relativeTime(recipe.created_at))
  return parts.join(' · ')
}

function badgeLabel(recipe: ApiRecipe) {
  const cat = recipeCategory(recipe)
  if (cat) return cat
  return recipe.source?.platform === 'manual' ? '自建' : '小红书'
}

async function refresh() {
  loading.value = true
  try {
    recipes.value = await listRecipes()
  } catch (error) {
    console.error('[recipe] load failed', error)
  } finally {
    loading.value = false
  }
}

async function submit() {
  const trimmed = name.value.trim()
  if (!trimmed || saving.value) return
  saving.value = true
  try {
    const created = await createRecipe({ name: trimmed })
    recipes.value = [created, ...recipes.value]
    name.value = ''
    open.value = false
  } catch (error) {
    console.error('[recipe] create failed', error)
  } finally {
    saving.value = false
  }
}

let firstActivationDone = false

onMounted(refresh)

onActivated(() => {
  if (firstActivationDone) refresh()
  else firstActivationDone = true
})
usePageRefresh(refresh)
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-5 px-4 pb-12">
    <PageTitle
      title="菜谱"
      eyebrow="Culinary Chronicle"
      subtitle="健康私房与每日餐单"
    />

    <!-- 搜索入口 -->
    <button
      type="button"
      class="press-spring flex min-h-11 w-full items-center gap-2 rounded-full border border-[rgba(232,232,236,0.8)] bg-white px-4 py-3 text-left shadow-sm"
      @click="goSearch"
    >
      <span class="material-symbols-outlined text-[20px] text-[var(--text-muted,#6E716E)]">search</span>
      <span class="flex-1 truncate text-sm text-[var(--text-muted,#6E716E)]">搜索菜谱或小红书灵感</span>
    </button>

    <!-- 分类 chips：仅用真实分类，无数据时只显示全部 -->
    <div v-if="recipes.length" class="no-scrollbar -mx-4 overflow-x-auto px-4">
      <div class="flex min-w-max items-center gap-2 pr-2">
        <button
          v-for="chip in categoryChips"
          :key="chip.id"
          type="button"
          class="press-spring shrink-0 rounded-full px-4 py-2 text-[13px] font-semibold shadow-sm transition-all"
          :class="
            categoryFilter === chip.id
              ? 'bg-primary text-on-primary'
              : 'bg-white text-on-surface-variant'
          "
          @click="categoryFilter = chip.id"
        >
          {{ chip.label }}
        </button>
      </div>
    </div>

    <!-- 灵感 / 特色卡：真实第一道菜 -->
    <section v-if="featured" class="stitch-card overflow-hidden p-4">
      <div class="mb-3 flex items-center justify-between">
        <div
          class="flex items-center gap-1.5 rounded-full bg-[var(--warm-tint,#F8FAF1)] px-2.5 py-1 text-[10px] font-semibold text-primary"
        >
          <span class="material-symbols-outlined text-[14px]">local_fire_department</span>
          <span>今日备餐灵感</span>
        </div>
        <span
          v-if="badgeLabel(featured)"
          class="rounded-md bg-surface-container-low px-2 py-0.5 text-[10px] font-semibold text-on-surface-variant"
        >{{ badgeLabel(featured) }}</span>
      </div>

      <button type="button" class="block w-full text-left" @click="openDetail(featured.id)">
        <div class="relative mb-3.5 h-44 w-full overflow-hidden rounded-2xl bg-surface-container">
          <img
            v-if="featured.cover_url"
            :src="featured.cover_url"
            :alt="featured.name"
            class="h-full w-full object-cover"
          />
          <div
            v-else
            class="flex h-full w-full items-center justify-center text-5xl"
          >🍲</div>
          <div class="absolute inset-0 bg-gradient-to-t from-black/35 via-transparent to-transparent"></div>
        </div>

        <h3 class="mb-2 font-display text-xl font-medium leading-7 tracking-tight text-on-surface">
          {{ featured.name }}
        </h3>
        <p class="mb-3 text-xs font-medium text-[var(--text-muted,#6E716E)]">
          {{ metaLine(featured) }}
        </p>

        <div
          v-if="recipePayload(featured).ingredients?.length"
          class="mb-4 rounded-2xl bg-surface-container-low p-3"
        >
          <div class="mb-2 flex items-center justify-between">
            <span class="text-[13px] font-semibold text-on-surface-variant">主料预览</span>
            <span class="text-[10px] font-semibold text-[var(--text-muted,#6E716E)]">
              {{ recipePayload(featured).ingredients!.length }} 种
            </span>
          </div>
          <div class="flex flex-wrap gap-1.5">
            <span
              v-for="(ing, i) in recipePayload(featured).ingredients!.slice(0, 6)"
              :key="i"
              class="rounded-lg bg-white px-2.5 py-1 text-xs font-medium text-on-surface shadow-sm"
            >
              {{ ing.name }}<template v-if="ing.amount"> {{ ing.amount }}</template>
            </span>
          </div>
        </div>
        <p
          v-else-if="featured.description"
          class="mb-4 line-clamp-2 text-sm text-on-surface-variant"
        >{{ featured.description }}</p>
      </button>

      <div class="flex items-center gap-2">
        <button
          type="button"
          class="press-spring flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-primary py-2.5 text-[13px] font-semibold text-on-primary shadow-sm"
          @click="openDetail(featured.id)"
        >
          <span class="material-symbols-outlined text-[17px]">soup_kitchen</span>
          <span>查看菜谱</span>
        </button>
      </div>
    </section>

    <!-- 列表区 -->
    <div v-if="filteredRecipes.length" class="flex items-center justify-between px-0.5">
      <h4 class="text-[17px] font-semibold tracking-tight text-on-surface">私房餐单记录</h4>
      <span class="text-xs font-medium text-[var(--text-muted,#6E716E)]">
        {{ filteredRecipes.length }} 道
      </span>
    </div>

    <section
      v-if="(categoryFilter === 'all' ? listRecipesOnly : filteredRecipes).length"
      class="grid grid-cols-2 gap-3"
    >
      <article
        v-for="recipe in categoryFilter === 'all' ? listRecipesOnly : filteredRecipes"
        :key="recipe.id"
        class="stitch-card group flex cursor-pointer flex-col justify-between p-3"
        @click="openDetail(recipe.id)"
      >
        <div>
          <div class="relative mb-2.5 h-32 w-full overflow-hidden rounded-xl bg-surface-container">
            <img
              v-if="recipe.cover_url"
              :src="recipe.cover_url"
              :alt="recipe.name"
              loading="lazy"
              class="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
            />
            <span v-else class="flex h-full w-full items-center justify-center text-4xl">🍲</span>
            <div
              class="absolute bottom-1.5 left-1.5 rounded-md bg-black/45 px-2 py-0.5 text-[10px] font-semibold text-white backdrop-blur-sm"
            >
              {{ badgeLabel(recipe) }}
            </div>
          </div>
          <h5 class="mb-1 line-clamp-1 font-display text-xl font-medium text-on-surface">
            {{ recipe.name }}
          </h5>
          <p class="mb-2 text-[10px] font-medium text-[var(--text-muted,#6E716E)]">
            {{ metaLine(recipe) }}
          </p>
        </div>
        <div class="flex items-center justify-between pt-1">
          <span
            v-if="recipeCategory(recipe)"
            class="text-[10px] font-semibold text-secondary"
          >{{ recipeCategory(recipe) }}</span>
          <span v-else class="text-[10px] font-semibold text-secondary">
            {{ recipe.source?.platform === 'manual' ? '自建' : '收藏' }}
          </span>
          <span
            class="flex h-7 w-7 items-center justify-center rounded-full bg-surface-container text-on-surface-variant"
          >
            <span class="material-symbols-outlined text-[15px]">chevron_right</span>
          </span>
        </div>
      </article>
    </section>

    <div v-else-if="!loading" class="flex flex-col items-center">
      <EmptyState
        title="还没有菜谱"
        message="自己写一道，或去小红书把想做的菜收藏进来。"
      >
        <template #icon>
          <span class="material-symbols-outlined text-[26px]">restaurant_menu</span>
        </template>
      </EmptyState>
      <button
        type="button"
        class="press-spring -mt-6 rounded-full bg-primary px-4 py-2 text-sm font-medium text-on-primary"
        @click="open = true"
      >
        自己写一道
      </button>
    </div>
  </div>

  <ActionSheet
    v-model:open="open"
    title="新建菜谱"
    confirm-label="创建"
    :confirm-disabled="saving || !name.trim()"
    @confirm="submit"
  >
    <form class="flex flex-col gap-3" @submit.prevent="submit">
      <label class="text-sm font-semibold text-on-surface-variant" for="recipe-name">菜名</label>
      <input
        id="recipe-name"
        v-model="name"
        class="w-full rounded-xl border border-[rgba(232,232,236,0.8)] bg-white px-4 py-3 outline-none transition-shadow focus:shadow-[0_0_0_2px_rgba(67,94,75,0.25)]"
        placeholder="例如：番茄炒蛋"
        required
      />
      <p class="text-xs text-on-surface-variant">先起个名字，步骤和食材可以以后再补。</p>
    </form>
  </ActionSheet>
</template>
