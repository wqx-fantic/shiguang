<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ActionSheet from '../ActionSheet.vue'
import JournalCustomTypeSheet from './JournalCustomTypeSheet.vue'
import JournalBodyForm from './forms/JournalBodyForm.vue'
import JournalCustomNoteForm from './forms/JournalCustomNoteForm.vue'
import JournalDiaryForm from './forms/JournalDiaryForm.vue'
import JournalLedgerForm from './forms/JournalLedgerForm.vue'
import JournalTodoForm from './forms/JournalTodoForm.vue'
import JournalWaterForm from './forms/JournalWaterForm.vue'
import { journalAddCategories } from '../../config/journal'
import { useJournal } from '../../composables/useJournal'
import { useLedger } from '../../composables/useLedger'
import { useTodos } from '../../composables/useTodos'
import { useWater } from '../../composables/useWater'
import type { JournalAddCategory } from '../../types'
import type { LedgerDirection } from '../../api/ledger'

const props = defineProps<{
  open: boolean
  date: string
  /** 打开时预选分类（径向拨号点选后传入） */
  initialCategory?: JournalAddCategory
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'saved'): void
}>()

const category = ref<JournalAddCategory>('diary')
const createTypeOpen = ref(false)
const ledgerDirection = ref<LedgerDirection>('expense')
const diaryRef = ref<InstanceType<typeof JournalDiaryForm> | null>(null)
const waterRef = ref<InstanceType<typeof JournalWaterForm> | null>(null)
const todoRef = ref<InstanceType<typeof JournalTodoForm> | null>(null)
const bodyRef = ref<InstanceType<typeof JournalBodyForm> | null>(null)
const customRef = ref<InstanceType<typeof JournalCustomNoteForm> | null>(null)
const ledgerRef = ref<InstanceType<typeof JournalLedgerForm> | null>(null)

const {
  addDiary,
  addCustomNote,
  createCustomType,
  customTypes,
  syncBodyRecords,
  getBodyStateForDate,
  ensureDayRecords,
  intimacyEnabled,
} = useJournal()
const { addForDate } = useWater()
const { add: addTodo } = useTodos()
const {
  accounts,
  categories: ledgerCategories,
  defaultAccount,
  ensureBook,
  addTransaction,
} = useLedger()

const bodyInitial = computed(() => getBodyStateForDate(props.date))

const activeCustomType = computed(() => {
  if (!String(category.value).startsWith('custom:')) return null
  const id = String(category.value).slice('custom:'.length)
  return customTypes.value.find((t) => t.id === id) ?? null
})

const visibleCategories = computed(() => {
  const base = journalAddCategories.map((c) =>
    c.id === 'body' && intimacyEnabled.value
      ? { ...c, label: '身体', description: '记录经期或爱爱' }
      : c,
  )
  const customs = customTypes.value
    .filter((t) => t.enabled)
    .map((t) => ({
      id: `custom:${t.id}` as JournalAddCategory,
      label: t.label,
      icon: t.icon,
      description: `记录到「${t.label}」`,
      color: t.color,
    }))
  return [
    ...base,
    ...customs,
    {
      id: 'create-custom' as const,
      label: '新建',
      icon: 'add',
      description: '创建一个属于你的记录类型',
    },
  ]
})

const activeCategory = computed(
  () => visibleCategories.value.find((c) => c.id === category.value) ?? visibleCategories.value[0],
)

const activeFormRef = computed(() => {
  if (category.value === 'water') return waterRef
  if (category.value === 'todo') return todoRef
  if (category.value === 'body') return bodyRef
  if (category.value === 'ledger') return ledgerRef
  if (String(category.value).startsWith('custom:')) return customRef
  return diaryRef
})

const canSubmit = computed(() => {
  if (category.value === 'create-custom') return false
  return activeFormRef.value.value?.canSubmit ?? false
})

const showConfirm = computed(() => category.value !== 'create-custom')

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      category.value =
        props.initialCategory && props.initialCategory !== 'create-custom'
          ? props.initialCategory
          : 'diary'
      ledgerDirection.value = 'expense'
      ensureDayRecords(props.date)
      void ensureBook()
    }
  },
)

function selectCategory(id: JournalAddCategory) {
  if (id === 'create-custom') {
    createTypeOpen.value = true
    return
  }
  category.value = id
}

function tabIconStyle(cat: (typeof visibleCategories.value)[number]) {
  if (category.value !== cat.id) return undefined
  if ('color' in cat && typeof cat.color === 'string' && cat.color) {
    return { color: cat.color }
  }
  return undefined
}

async function onCustomTypeCreated(payload: { label: string; icon: string; color: string }) {
  const created = await createCustomType(payload)
  category.value = `custom:${created.id}`
}

function close() {
  emit('update:open', false)
}

function onFooterSubmit() {
  activeFormRef.value.value?.submit()
}

async function onDiarySubmit(payload: {
  title: string
  mood?: import('../../types').DiaryMood
  content?: string
}) {
  await addDiary({ date: props.date, ...payload })
  emit('saved')
  close()
}

async function onWaterSubmit(payload: { amount: number; note?: string }) {
  await addForDate(payload.amount, props.date, payload.note ?? '')
  emit('saved')
  close()
}

async function onTodoSubmit(payload: {
  title: string
  note?: string
  priority: 'high' | 'normal'
}) {
  await addTodo(payload.title, props.date, payload.note ?? '', payload.priority)
  emit('saved')
  close()
}

async function onBodySubmit(payload: import('../../composables/useJournal').BodyRecordInput) {
  await syncBodyRecords(props.date, payload)
  emit('saved')
  close()
}

async function onCustomSubmit(payload: { title: string; content: string }) {
  if (!activeCustomType.value) return
  await addCustomNote({
    date: props.date,
    typeId: activeCustomType.value.id,
    title: payload.title,
    content: payload.content,
  })
  emit('saved')
  close()
}

async function onLedgerSubmit(payload: {
  amount_cents: number
  direction: LedgerDirection
  account_id: string
  category_id: string
  note: string
}) {
  const occurred = new Date(`${props.date}T12:00:00`)
  await addTransaction({
    ...payload,
    occurred_at: occurred.toISOString(),
  })
  emit('saved')
  close()
}

function formatDateLabel(date: string) {
  const d = new Date(`${date}T12:00:00`)
  const week = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  return `${d.getMonth() + 1}月${d.getDate()}日 ${week[d.getDay()]}`
}
</script>

<template>
  <ActionSheet
    :open="open"
    title="添加记录"
    fixed-height
    expandable
    :confirm-label="showConfirm ? '保存' : undefined"
    :confirm-disabled="!canSubmit"
    @confirm="onFooterSubmit"
    @update:open="emit('update:open', $event)"
  >
    <div class="journal-add">
      <div class="journal-add__meta">
        <span class="date-chip">
          <span class="material-symbols-outlined text-[16px]">calendar_today</span>
          {{ formatDateLabel(date) }}
        </span>
        <p class="journal-add__hint">{{ activeCategory.description }}</p>
      </div>

      <div class="journal-tabs" role="tablist">
        <button
          v-for="cat in visibleCategories"
          :key="cat.id"
          type="button"
          role="tab"
          class="journal-tab"
          :class="{
            'journal-tab--active': category === cat.id,
            'journal-tab--create': cat.id === 'create-custom',
          }"
          :aria-selected="category === cat.id"
          @click="selectCategory(cat.id)"
        >
          <span
            class="material-symbols-outlined text-[18px]"
            :style="tabIconStyle(cat)"
          >{{ cat.icon }}</span>
          <span class="journal-tab__label">{{ cat.label }}</span>
        </button>
      </div>

      <div class="journal-panel">
        <Transition name="panel-fade" mode="out-in">
          <JournalDiaryForm
            v-if="category === 'diary'"
            ref="diaryRef"
            key="diary"
            @submit="onDiarySubmit"
          />
          <JournalWaterForm
            v-else-if="category === 'water'"
            ref="waterRef"
            key="water"
            @submit="onWaterSubmit"
          />
          <JournalTodoForm
            v-else-if="category === 'todo'"
            ref="todoRef"
            key="todo"
            @submit="onTodoSubmit"
          />
          <JournalBodyForm
            v-else-if="category === 'body'"
            ref="bodyRef"
            key="body"
            :initial="bodyInitial"
            :allow-intimacy="intimacyEnabled"
            @submit="onBodySubmit"
          />
          <JournalLedgerForm
            v-else-if="category === 'ledger'"
            ref="ledgerRef"
            key="ledger"
            :direction="ledgerDirection"
            :accounts="accounts"
            :categories="ledgerCategories"
            :default-account-id="defaultAccount?.id"
            @update:direction="ledgerDirection = $event"
            @submit="onLedgerSubmit"
          />
          <JournalCustomNoteForm
            v-else-if="activeCustomType"
            ref="customRef"
            :key="activeCustomType.id"
            :type-label="activeCustomType.label"
            @submit="onCustomSubmit"
          />
        </Transition>
      </div>
    </div>
  </ActionSheet>

  <JournalCustomTypeSheet v-model:open="createTypeOpen" @created="onCustomTypeCreated" />
</template>

<style scoped>
.journal-add {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.journal-add__meta {
  flex-shrink: 0;
  margin-bottom: 12px;
}

.date-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border-radius: 999px;
  background: var(--color-surface-container);
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
}

.journal-add__hint {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--color-outline);
}

.journal-tabs {
  flex-shrink: 0;
  display: flex;
  gap: 4px;
  padding: 4px;
  margin-bottom: 12px;
  border-radius: 14px;
  background: var(--color-surface-container-low);
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: none;
}

.journal-tabs::-webkit-scrollbar {
  display: none;
}

.journal-tab {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-width: 64px;
  padding: 8px 10px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
  transition:
    background 0.2s ease,
    color 0.2s ease,
    transform 0.15s ease;
}

.journal-tab:active {
  transform: scale(0.97);
}

.journal-tab--active {
  background: var(--color-surface-container-lowest);
  color: var(--color-primary);
  box-shadow: 0 1px 4px rgba(56, 90, 48, 0.1);
}

.journal-tab--create {
  border: 1px dashed color-mix(in srgb, var(--color-outline) 45%, transparent);
  background: transparent;
}

.journal-tab__label {
  line-height: 1.2;
  max-width: 4.5em;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.journal-panel {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  position: relative;
}

.journal-panel :deep(.journal-form) {
  height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding-right: 2px;
  padding-bottom: 4px;
}

.panel-fade-enter-active,
.panel-fade-leave-active {
  transition: opacity 0.18s ease;
}

.panel-fade-enter-from,
.panel-fade-leave-to {
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .panel-fade-enter-active,
  .panel-fade-leave-active {
    transition: none;
  }
}
</style>
