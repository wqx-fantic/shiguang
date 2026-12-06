import { computed, ref } from 'vue'
import {
  createLedgerAccount,
  createLedgerCategory,
  createLedgerTransaction,
  getLedgerBook,
  getLedgerDay,
  getLedgerSummary,
  removeLedgerAccount,
  removeLedgerCategory,
  removeLedgerTransaction,
  updateLedgerAccount,
  updateLedgerBook,
  updateLedgerCategory,
  type ApiLedgerAccount,
  type ApiLedgerBook,
  type ApiLedgerCategory,
  type ApiLedgerMonthSummary,
  type ApiLedgerTransaction,
  type LedgerAccountType,
  type LedgerCategoryDirection,
  type LedgerDirection,
} from '../api/ledger'

const book = ref<ApiLedgerBook | null>(null)
const accounts = ref<ApiLedgerAccount[]>([])
const categories = ref<ApiLedgerCategory[]>([])
const dayItems = ref<ApiLedgerTransaction[]>([])
const dayExpense = ref(0)
const dayIncome = ref(0)
const monthSummary = ref<ApiLedgerMonthSummary | null>(null)
const loaded = ref(false)

export function useLedger() {
  const expenseCategories = computed(() =>
    categories.value.filter((c) => c.direction === 'expense' || c.direction === 'both'),
  )
  const incomeCategories = computed(() =>
    categories.value.filter((c) => c.direction === 'income' || c.direction === 'both'),
  )
  const defaultAccount = computed(
    () => accounts.value.find((a) => a.is_default) ?? accounts.value[0] ?? null,
  )

  async function ensureBook() {
    const bundle = await getLedgerBook()
    book.value = bundle.book
    accounts.value = bundle.accounts
    categories.value = bundle.categories
    loaded.value = true
    return bundle
  }

  async function renameBook(name: string) {
    book.value = await updateLedgerBook({ name })
    return book.value
  }

  async function addAccount(input: {
    name: string
    icon?: string
    account_type?: LedgerAccountType
    is_default?: boolean
  }) {
    const created = await createLedgerAccount(input)
    await ensureBook()
    return created
  }

  async function editAccount(
    id: string,
    body: Partial<{
      name: string
      icon: string
      account_type: LedgerAccountType
      is_default: boolean
    }>,
  ) {
    await updateLedgerAccount(id, body)
    await ensureBook()
  }

  async function deleteAccount(id: string) {
    await removeLedgerAccount(id)
    await ensureBook()
  }

  async function addCategory(input: {
    name: string
    icon?: string
    color?: string
    direction: LedgerCategoryDirection
  }) {
    const created = await createLedgerCategory(input)
    await ensureBook()
    return created
  }

  async function editCategory(
    id: string,
    body: Partial<{ name: string; icon: string; color: string; direction: LedgerCategoryDirection }>,
  ) {
    await updateLedgerCategory(id, body)
    await ensureBook()
  }

  async function deleteCategory(id: string) {
    await removeLedgerCategory(id)
    await ensureBook()
  }

  async function addTransaction(input: {
    amount_cents: number
    direction: LedgerDirection
    account_id: string
    category_id: string
    occurred_at?: string
    note?: string
  }) {
    const created = await createLedgerTransaction(input)
    return created
  }

  async function deleteTransaction(id: string) {
    await removeLedgerTransaction(id)
  }

  async function refreshDay(day: string) {
    try {
      const res = await getLedgerDay(day)
      dayItems.value = res.items
      dayExpense.value = res.expense_cents
      dayIncome.value = res.income_cents
    } catch (error) {
      console.error('[ledger] day refresh failed', error)
      dayItems.value = []
      dayExpense.value = 0
      dayIncome.value = 0
    }
  }

  async function refreshMonth(year: number, month: number) {
    try {
      monthSummary.value = await getLedgerSummary(year, month)
    } catch (error) {
      console.error('[ledger] summary refresh failed', error)
      monthSummary.value = null
    }
  }

  return {
    book,
    accounts,
    categories,
    expenseCategories,
    incomeCategories,
    defaultAccount,
    dayItems,
    dayExpense,
    dayIncome,
    monthSummary,
    loaded,
    ensureBook,
    renameBook,
    addAccount,
    editAccount,
    deleteAccount,
    addCategory,
    editCategory,
    deleteCategory,
    addTransaction,
    deleteTransaction,
    refreshDay,
    refreshMonth,
  }
}
