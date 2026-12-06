<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ActionSheet from '../ActionSheet.vue'
import { customTypeColorOptions, customTypeIconOptions } from '../../config/journal'
import { useLedger } from '../../composables/useLedger'
import type { LedgerCategoryDirection } from '../../api/ledger'

const open = defineModel<boolean>('open', { default: false })

const {
  book,
  accounts,
  expenseCategories,
  incomeCategories,
  ensureBook,
  renameBook,
  addAccount,
  deleteAccount,
  addCategory,
  deleteCategory,
} = useLedger()

const tab = ref<'book' | 'accounts' | 'expense' | 'income'>('book')
const bookName = ref('')
const savingBook = ref(false)

const newAccountName = ref('')
const newCategoryName = ref('')

watch(open, async (isOpen) => {
  if (!isOpen) return
  tab.value = 'book'
  await ensureBook()
  bookName.value = book.value?.name ?? '日常账本'
})

const categoryList = computed(() =>
  tab.value === 'income' ? incomeCategories.value : expenseCategories.value,
)

async function saveBookName() {
  const name = bookName.value.trim()
  if (!name) return
  savingBook.value = true
  try {
    await renameBook(name)
  } finally {
    savingBook.value = false
  }
}

async function onAddAccount() {
  const name = newAccountName.value.trim()
  if (!name) return
  await addAccount({ name, icon: 'account_balance_wallet', account_type: 'cash' })
  newAccountName.value = ''
}

async function onAddCategory() {
  const name = newCategoryName.value.trim()
  if (!name) return
  const direction: LedgerCategoryDirection = tab.value === 'income' ? 'income' : 'expense'
  const icon = customTypeIconOptions[Math.floor(Math.random() * customTypeIconOptions.length)]
  const color = customTypeColorOptions[Math.floor(Math.random() * customTypeColorOptions.length)]
  await addCategory({ name, icon, color, direction })
  newCategoryName.value = ''
}
</script>

<template>
  <ActionSheet v-model:open="open" title="账本设置" fixed-height expandable>
    <div class="flex h-full min-h-0 flex-col gap-3">
      <div class="no-scrollbar flex gap-1.5 overflow-x-auto">
        <button
          v-for="item in [
            { id: 'book', label: '账本' },
            { id: 'accounts', label: '账户' },
            { id: 'expense', label: '支出分类' },
            { id: 'income', label: '收入分类' },
          ] as const"
          :key="item.id"
          type="button"
          class="press-spring shrink-0 rounded-full px-3 py-1.5 text-[12px] font-semibold"
          :class="
            tab === item.id
              ? 'bg-primary text-on-primary'
              : 'bg-surface-container text-on-surface-variant'
          "
          @click="tab = item.id"
        >
          {{ item.label }}
        </button>
      </div>

      <div v-if="tab === 'book'" class="space-y-3">
        <label class="block text-[12px] font-semibold text-on-surface-variant">账本名称</label>
        <div class="flex gap-2">
          <input
            v-model="bookName"
            type="text"
            maxlength="40"
            class="min-w-0 flex-1 rounded-xl bg-surface-container-low px-3 py-2.5 text-[15px] outline-none"
          />
          <button
            type="button"
            class="rounded-xl bg-primary px-4 text-[13px] font-semibold text-on-primary disabled:opacity-40"
            :disabled="savingBook || !bookName.trim()"
            @click="saveBookName"
          >
            保存
          </button>
        </div>
        <p class="text-[12px] text-[var(--text-muted)]">币种固定为 CNY（人民币）。多账本将在后续版本开放。</p>
      </div>

      <div v-else-if="tab === 'accounts'" class="min-h-0 flex-1 space-y-3 overflow-y-auto">
        <div class="flex gap-2">
          <input
            v-model="newAccountName"
            type="text"
            maxlength="32"
            class="min-w-0 flex-1 rounded-xl bg-surface-container-low px-3 py-2.5 text-[14px] outline-none"
            placeholder="新账户名称"
          />
          <button
            type="button"
            class="rounded-xl bg-primary px-3 text-[13px] font-semibold text-on-primary disabled:opacity-40"
            :disabled="!newAccountName.trim()"
            @click="onAddAccount"
          >
            添加
          </button>
        </div>
        <div
          v-for="acc in accounts"
          :key="acc.id"
          class="flex items-center gap-3 rounded-2xl bg-white px-3 py-3 shadow-sm"
        >
          <span
            class="flex h-9 w-9 items-center justify-center rounded-full bg-surface-container text-primary"
          >
            <span class="material-symbols-outlined text-[18px]">{{ acc.icon }}</span>
          </span>
          <div class="min-w-0 flex-1">
            <p class="truncate text-[14px] font-semibold text-on-surface">{{ acc.name }}</p>
            <p class="text-[11px] text-[var(--text-muted)]">
              {{ acc.account_type }}{{ acc.is_default ? ' · 默认' : '' }}
            </p>
          </div>
          <button
            type="button"
            class="text-error disabled:opacity-30"
            :disabled="accounts.length <= 1"
            aria-label="删除账户"
            @click="deleteAccount(acc.id)"
          >
            <span class="material-symbols-outlined text-[20px]">delete</span>
          </button>
        </div>
      </div>

      <div v-else class="min-h-0 flex-1 space-y-3 overflow-y-auto">
        <div class="flex gap-2">
          <input
            v-model="newCategoryName"
            type="text"
            maxlength="32"
            class="min-w-0 flex-1 rounded-xl bg-surface-container-low px-3 py-2.5 text-[14px] outline-none"
            :placeholder="tab === 'income' ? '新收入分类' : '新支出分类'"
          />
          <button
            type="button"
            class="rounded-xl bg-primary px-3 text-[13px] font-semibold text-on-primary disabled:opacity-40"
            :disabled="!newCategoryName.trim()"
            @click="onAddCategory"
          >
            添加
          </button>
        </div>
        <div
          v-for="cat in categoryList"
          :key="cat.id"
          class="flex items-center gap-3 rounded-2xl bg-white px-3 py-3 shadow-sm"
        >
          <span
            class="flex h-9 w-9 items-center justify-center rounded-full"
            :style="{ background: `${cat.color}22`, color: cat.color }"
          >
            <span class="material-symbols-outlined text-[18px]">{{ cat.icon }}</span>
          </span>
          <p class="min-w-0 flex-1 truncate text-[14px] font-semibold text-on-surface">{{ cat.name }}</p>
          <button
            type="button"
            class="text-error"
            aria-label="删除分类"
            @click="deleteCategory(cat.id)"
          >
            <span class="material-symbols-outlined text-[20px]">delete</span>
          </button>
        </div>
      </div>
    </div>
  </ActionSheet>
</template>
