import { api } from './client'

export type LedgerDirection = 'expense' | 'income'
export type LedgerCategoryDirection = 'expense' | 'income' | 'both'
export type LedgerAccountType = 'cash' | 'bank' | 'ewallet' | 'other'

export interface ApiLedgerBook {
  id: string
  name: string
  currency: string
  is_default: boolean
}

export interface ApiLedgerAccount {
  id: string
  book_id: string
  name: string
  icon: string
  account_type: string
  opening_balance_cents: number
  sort_order: number
  is_default: boolean
}

export interface ApiLedgerCategory {
  id: string
  book_id: string
  name: string
  icon: string
  color: string
  direction: string
  parent_id: string | null
  sort_order: number
}

export interface ApiLedgerBookBundle {
  book: ApiLedgerBook
  accounts: ApiLedgerAccount[]
  categories: ApiLedgerCategory[]
}

export interface ApiLedgerTransaction {
  id: string
  book_id: string
  account_id: string
  category_id: string
  direction: string
  amount_cents: number
  occurred_at: string
  note: string
  created_at: string
  account_name?: string | null
  category_name?: string | null
  category_icon?: string | null
  category_color?: string | null
}

export interface ApiLedgerDay {
  date: string
  expense_cents: number
  income_cents: number
  items: ApiLedgerTransaction[]
}

export interface ApiLedgerMonthSummary {
  year: number
  month: number
  expense_cents: number
  income_cents: number
  balance_cents: number
}

export function getLedgerBook() {
  return api.get<ApiLedgerBookBundle>('/ledger/book')
}

export function updateLedgerBook(body: { name: string }) {
  return api.put<ApiLedgerBook>('/ledger/book', body)
}

export function createLedgerAccount(body: {
  name: string
  icon?: string
  account_type?: LedgerAccountType
  opening_balance_cents?: number
  is_default?: boolean
}) {
  return api.post<ApiLedgerAccount>('/ledger/accounts', body)
}

export function updateLedgerAccount(
  id: string,
  body: Partial<{
    name: string
    icon: string
    account_type: LedgerAccountType
    opening_balance_cents: number
    is_default: boolean
    sort_order: number
  }>,
) {
  return api.patch<ApiLedgerAccount>(`/ledger/accounts/${id}`, body)
}

export function removeLedgerAccount(id: string) {
  return api.delete(`/ledger/accounts/${id}`)
}

export function createLedgerCategory(body: {
  name: string
  icon?: string
  color?: string
  direction: LedgerCategoryDirection
  parent_id?: string | null
}) {
  return api.post<ApiLedgerCategory>('/ledger/categories', body)
}

export function updateLedgerCategory(
  id: string,
  body: Partial<{
    name: string
    icon: string
    color: string
    direction: LedgerCategoryDirection
    sort_order: number
  }>,
) {
  return api.patch<ApiLedgerCategory>(`/ledger/categories/${id}`, body)
}

export function removeLedgerCategory(id: string) {
  return api.delete(`/ledger/categories/${id}`)
}

export function createLedgerTransaction(body: {
  amount_cents: number
  direction: LedgerDirection
  account_id: string
  category_id: string
  occurred_at?: string | null
  note?: string
}) {
  return api.post<ApiLedgerTransaction>('/ledger/transactions', body)
}

export function removeLedgerTransaction(id: string) {
  return api.delete(`/ledger/transactions/${id}`)
}

export function getLedgerDay(day: string) {
  return api.get<ApiLedgerDay>(`/ledger/day/${day}`)
}

export function getLedgerSummary(year: number, month: number) {
  return api.get<ApiLedgerMonthSummary>(`/ledger/summary?year=${year}&month=${month}`)
}

export function formatCents(cents: number, withSign = false) {
  const yuan = (Math.abs(cents) / 100).toFixed(2)
  if (!withSign) return yuan
  if (cents > 0) return `+${yuan}`
  if (cents < 0) return `-${yuan}`
  return yuan
}

export function yuanToCents(yuan: number) {
  return Math.round(yuan * 100)
}
