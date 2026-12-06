<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import ActionSheet from '../ActionSheet.vue'
import {
  RECIPE_CATEGORIES,
  RECIPE_DIFFICULTIES,
  type ApiRecipe,
  type RecipePayload,
} from '../../api/recipes'

const props = defineProps<{
  open: boolean
  recipe: ApiRecipe | null
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'save', payload: { name: string; description: string; payload: RecipePayload }): void
}>()

const form = reactive({
  name: '',
  description: '',
  category: '家常菜',
  timeMinutes: 30,
  difficulty: '简单' as string,
  servings: 2,
  ingredients: [{ name: '', amount: '' }],
  steps: [''],
})

watch(
  () => props.open,
  (isOpen) => {
    if (!isOpen || !props.recipe) return
    const r = props.recipe
    const p = (r.payload ?? {}) as RecipePayload
    form.name = r.name
    form.description = r.description
    form.category = (RECIPE_CATEGORIES as readonly string[]).includes(p.category ?? '')
      ? (p.category as string)
      : '家常菜'
    form.timeMinutes = typeof p.timeMinutes === 'number' ? p.timeMinutes : 30
    form.difficulty = (RECIPE_DIFFICULTIES as readonly string[]).includes(p.difficulty ?? '')
      ? (p.difficulty as string)
      : '简单'
    form.servings = typeof p.servings === 'number' ? p.servings : 2
    form.ingredients =
      Array.isArray(p.ingredients) && p.ingredients.length
        ? p.ingredients.map((i) => ({ name: i.name ?? '', amount: i.amount ?? '' }))
        : [{ name: '', amount: '' }]
    form.steps = Array.isArray(p.steps) && p.steps.length ? [...p.steps] : ['']
  },
)

const canSave = computed(() => Boolean(form.name.trim()))

function addIngredient() {
  form.ingredients.push({ name: '', amount: '' })
}

function removeIngredient(index: number) {
  if (form.ingredients.length <= 1) return
  form.ingredients.splice(index, 1)
}

function addStep() {
  form.steps.push('')
}

function removeStep(index: number) {
  if (form.steps.length <= 1) return
  form.steps.splice(index, 1)
}

function submit() {
  if (!canSave.value) return
  emit('save', {
    name: form.name.trim(),
    description: form.description.trim(),
    payload: {
      category: form.category,
      timeMinutes: Math.max(1, Math.min(600, form.timeMinutes)),
      difficulty: form.difficulty,
      servings: Math.max(1, Math.min(99, form.servings)),
      ingredients: form.ingredients
        .filter((i) => i.name.trim())
        .map((i) => ({ name: i.name.trim(), amount: i.amount.trim() })),
      steps: form.steps.map((s) => s.trim()).filter(Boolean),
    },
  })
}
</script>

<template>
  <ActionSheet
    :open="open"
    title="编辑菜谱"
    fixed-height
    expandable
    @update:open="emit('update:open', $event)"
  >
    <form class="recipe-edit space-y-4" @submit.prevent="submit">
      <section class="form-section">
        <label class="form-label" for="recipe-edit-name">名称</label>
        <input
          id="recipe-edit-name"
          v-model="form.name"
          class="form-input"
          placeholder="这道菜叫什么？"
        />
      </section>

      <section class="form-section">
        <label class="form-label" for="recipe-edit-desc">简介</label>
        <textarea
          id="recipe-edit-desc"
          v-model="form.description"
          rows="2"
          class="form-input form-textarea"
          placeholder="一句话描述这道菜"
        ></textarea>
      </section>

      <section class="form-section">
        <p class="form-label">分类</p>
        <div class="chip-row">
          <button
            v-for="cat in RECIPE_CATEGORIES"
            :key="cat"
            type="button"
            class="chip"
            :class="{ 'chip--active': form.category === cat }"
            @click="form.category = cat"
          >
            {{ cat }}
          </button>
        </div>
      </section>

      <section class="form-section">
        <p class="form-label">时长 / 难度 / 份量</p>
        <div class="grid grid-cols-3 gap-2">
          <label class="sub-field">
            <span class="sub-field__label">分钟</span>
            <input v-model.number="form.timeMinutes" type="number" min="1" max="600" class="form-input form-input--center" />
          </label>
          <label class="sub-field">
            <span class="sub-field__label">难度</span>
            <select v-model="form.difficulty" class="form-input">
              <option v-for="d in RECIPE_DIFFICULTIES" :key="d">{{ d }}</option>
            </select>
          </label>
          <label class="sub-field">
            <span class="sub-field__label">份量（人）</span>
            <input v-model.number="form.servings" type="number" min="1" max="99" class="form-input form-input--center" />
          </label>
        </div>
      </section>

      <section class="form-section">
        <div class="form-section__head">
          <p class="form-label">食材</p>
          <button type="button" class="add-btn" @click="addIngredient">
            <span class="material-symbols-outlined text-[16px]">add</span> 添加
          </button>
        </div>
        <div class="space-y-2">
          <div v-for="(item, i) in form.ingredients" :key="i" class="flex items-center gap-2">
            <input
              v-model="item.name"
              class="form-input flex-1"
              placeholder="食材名，如：番茄"
            />
            <input
              v-model="item.amount"
              class="form-input w-20"
              placeholder="用量"
            />
            <button
              type="button"
              class="remove-btn"
              :disabled="form.ingredients.length <= 1"
              aria-label="删除食材"
              @click="removeIngredient(i)"
            >
              <span class="material-symbols-outlined text-[18px]">close</span>
            </button>
          </div>
        </div>
      </section>

      <section class="form-section">
        <div class="form-section__head">
          <p class="form-label">做法步骤</p>
          <button type="button" class="add-btn" @click="addStep">
            <span class="material-symbols-outlined text-[16px]">add</span> 添加
          </button>
        </div>
        <div class="space-y-2">
          <div v-for="(_, i) in form.steps" :key="i" class="flex items-center gap-2">
            <span
              class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary-container text-xs font-bold text-on-primary-container"
            >
              {{ i + 1 }}
            </span>
            <input
              v-model="form.steps[i]"
              class="form-input flex-1"
              :placeholder="`第 ${i + 1} 步…`"
            />
            <button
              type="button"
              class="remove-btn"
              :disabled="form.steps.length <= 1"
              aria-label="删除步骤"
              @click="removeStep(i)"
            >
              <span class="material-symbols-outlined text-[18px]">close</span>
            </button>
          </div>
        </div>
      </section>

      <button type="submit" class="save-btn" :disabled="!canSave">保存修改</button>
    </form>
  </ActionSheet>
</template>

<style scoped>
.recipe-edit {
  max-height: 100%;
  overflow-y: auto;
  padding-right: 2px;
}

.form-section {
  border-radius: 14px;
  background: var(--color-surface-container-low);
  padding: 14px;
}

.form-section__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.form-label {
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
}

.form-input {
  width: 100%;
  border-radius: 12px;
  border: 1px solid var(--color-surface-container-highest);
  background: var(--color-surface);
  padding: 10px 12px;
  font-size: 14px;
  outline: none;
}

.form-input:focus {
  border-color: var(--color-primary);
}

.form-input--center {
  text-align: center;
}

.form-textarea {
  resize: none;
  line-height: 1.6;
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chip {
  border-radius: 999px;
  padding: 7px 12px;
  font-size: 13px;
  background: var(--color-surface-container);
  color: var(--color-on-surface-variant);
  transition: background 0.15s ease, color 0.15s ease;
}

.chip--active {
  background: var(--color-primary-container);
  color: var(--color-on-primary-container);
}

.sub-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.sub-field__label {
  font-size: 11px;
  font-weight: 600;
  color: var(--color-outline);
}

.add-btn {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-primary);
}

.remove-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-outline);
}

.remove-btn:disabled {
  opacity: 0.3;
}

.save-btn {
  width: 100%;
  border-radius: 14px;
  background: var(--color-primary);
  padding: 13px 16px;
  font-size: 15px;
  font-weight: 600;
  color: var(--color-on-primary);
  transition: opacity 0.2s ease, transform 0.15s ease;
}

.save-btn:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

.save-btn:not(:disabled):active {
  transform: scale(0.99);
}
</style>
