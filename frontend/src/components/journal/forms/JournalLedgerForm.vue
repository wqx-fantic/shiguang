<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { LedgerDirection } from '../../../api/ledger'
import { yuanToCents } from '../../../api/ledger'
import type { ApiLedgerAccount, ApiLedgerCategory } from '../../../api/ledger'

const props = defineProps<{
  direction: LedgerDirection
  accounts: ApiLedgerAccount[]
  categories: ApiLedgerCategory[]
  defaultAccountId?: string | null
}>()

const emit = defineEmits<{
  (e: 'submit', payload: {
    amount_cents: number
    direction: LedgerDirection
    account_id: string
    category_id: string
    note: string
  }): void
  (e: 'update:direction', value: LedgerDirection): void
}>()

const amountText = ref('')
const note = ref('')
const accountId = ref('')
const categoryId = ref('')

const filteredCategories = computed(() =>
  props.categories.filter(
    (c) => c.direction === props.direction || c.direction === 'both',
  ),
)

const amountCents = computed(() => {
  const n = Number(amountText.value)
  if (!Number.isFinite(n) || n <= 0) return 0
  return yuanToCents(n)
})

const canSubmit = computed(
  () => amountCents.value > 0 && Boolean(accountId.value) && Boolean(categoryId.value),
)

watch(
  () => [props.accounts, props.defaultAccountId, props.direction, props.categories] as const,
  () => {
    if (!accountId.value) {
      accountId.value =
        props.defaultAccountId ||
        props.accounts.find((a) => a.is_default)?.id ||
        props.accounts[0]?.id ||
        ''
    }
    const cats = filteredCategories.value
    if (!cats.some((c) => c.id === categoryId.value)) {
      categoryId.value = cats[0]?.id || ''
    }
  },
  { immediate: true, deep: true },
)

function submit() {
  if (!canSubmit.value) return
  emit('submit', {
    amount_cents: amountCents.value,
    direction: props.direction,
    account_id: accountId.value,
    category_id: categoryId.value,
    note: note.value.trim(),
  })
}

function appendDigit(d: string) {
  if (d === '.' && amountText.value.includes('.')) return
  if (amountText.value.includes('.')) {
    const dec = amountText.value.split('.')[1] || ''
    if (dec.length >= 2 && d !== '.') return
  }
  if (amountText.value === '0' && d !== '.') {
    amountText.value = d
    return
  }
  amountText.value = `${amountText.value}${d}`
}

function backspace() {
  amountText.value = amountText.value.slice(0, -1)
}

defineExpose({ canSubmit, submit })
</script>

<template>
  <div class="journal-form flex h-full flex-col gap-3">
    <div class="flex gap-2">
      <button
        type="button"
        class="flex-1 rounded-xl py-2 text-[13px] font-semibold"
        :class="
          direction === 'expense'
            ? 'bg-error text-on-error'
            : 'bg-surface-container text-on-surface-variant'
        "
        @click="emit('update:direction', 'expense')"
      >
        支出
      </button>
      <button
        type="button"
        class="flex-1 rounded-xl py-2 text-[13px] font-semibold"
        :class="
          direction === 'income'
            ? 'bg-primary text-on-primary'
            : 'bg-surface-container text-on-surface-variant'
        "
        @click="emit('update:direction', 'income')"
      >
        收入
      </button>
    </div>

    <div class="rounded-2xl bg-surface-container-low px-4 py-3 text-center">
      <p class="text-[11px] font-semibold text-[var(--text-muted)]">金额（元）</p>
      <p class="mt-1 font-display text-[36px] font-semibold tabular-nums text-on-surface">
        {{ amountText || '0' }}
      </p>
    </div>

    <div class="grid grid-cols-3 gap-1.5">
      <button
        v-for="key in ['1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '0', '⌫']"
        :key="key"
        type="button"
        class="press-spring rounded-xl bg-surface-container py-2.5 text-[16px] font-semibold text-on-surface"
        @click="key === '⌫' ? backspace() : appendDigit(key)"
      >
        {{ key }}
      </button>
    </div>

    <div>
      <p class="mb-1.5 text-[11px] font-semibold text-on-surface-variant">分类</p>
      <div class="no-scrollbar flex gap-1.5 overflow-x-auto pb-0.5">
        <button
          v-for="cat in filteredCategories"
          :key="cat.id"
          type="button"
          class="press-spring flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1.5 text-[12px] font-semibold"
          :class="
            categoryId === cat.id
              ? 'bg-primary text-on-primary'
              : 'bg-surface-container text-on-surface-variant'
          "
          @click="categoryId = cat.id"
        >
          <span class="material-symbols-outlined text-[14px]">{{ cat.icon }}</span>
          {{ cat.name }}
        </button>
      </div>
    </div>

    <div>
      <p class="mb-1.5 text-[11px] font-semibold text-on-surface-variant">账户</p>
      <div class="no-scrollbar flex gap-1.5 overflow-x-auto pb-0.5">
        <button
          v-for="acc in accounts"
          :key="acc.id"
          type="button"
          class="press-spring flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1.5 text-[12px] font-semibold"
          :class="
            accountId === acc.id
              ? 'bg-primary text-on-primary'
              : 'bg-surface-container text-on-surface-variant'
          "
          @click="accountId = acc.id"
        >
          <span class="material-symbols-outlined text-[14px]">{{ acc.icon }}</span>
          {{ acc.name }}
        </button>
      </div>
    </div>

    <input
      v-model="note"
      type="text"
      maxlength="200"
      class="w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-[14px] outline-none"
      placeholder="备注（可选）"
    />
  </div>
</template>
