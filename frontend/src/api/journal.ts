import { api } from './client'

export interface ApiJournalListItem {
  id: string
  kind: string
  date: string
  title: string
  summary: string
  time_label: string
  source_id: string
  route?: string | null
  display_group: string
}

export interface ApiJournalGroup {
  kind: string
  label: string
  icon: string
  items: ApiJournalListItem[]
}

export interface ApiJournalDay {
  date: string
  groups: ApiJournalGroup[]
}

export interface ApiJournalCalendarDay {
  date: string
  kinds: string[]
}

export interface ApiJournalCalendar {
  year: number
  month: number
  marked_dates: string[]
  /** 每种记录类型在哪些日期出现（iOS 风格彩色类型条） */
  kind_dates: ApiJournalCalendarDay[]
}

export interface ApiJournalRecordRead {
  id: string
  kind: string
  record_date: string
  title: string
  summary: string
  payload: Record<string, unknown>
  recorded_at: string | null
  created_at: string
}

export interface ApiJournalDiaryCreate {
  record_date: string
  title: string
  mood?: string | null
  content?: string | null
  recorded_at?: string | null
}

export interface ApiJournalBodyUpsert {
  period?: boolean
  period_start?: boolean
  intimacy?: boolean
  flow?: string | null
  pain?: string | null
  symptoms?: string[]
  protection?: boolean | null
  intimacy_note?: string | null
}

export interface ApiJournalBodyUpsertResponse {
  records: ApiJournalRecordRead[]
}

export function getJournalCalendar(year: number, month: number) {
  return api.get<ApiJournalCalendar>(`/journal/calendar?year=${year}&month=${month}`)
}

export function getJournalDay(day: string) {
  return api.get<ApiJournalDay>(`/journal/day/${day}`)
}

export function createJournalDiary(body: ApiJournalDiaryCreate) {
  return api.post<ApiJournalRecordRead>('/journal/diary', body)
}

export interface ApiJournalCustomCreate {
  record_date: string
  type_id: string
  title?: string
  content?: string | null
  recorded_at?: string | null
}

export function createJournalCustom(body: ApiJournalCustomCreate) {
  return api.post<ApiJournalRecordRead>('/journal/custom', body)
}

export function upsertJournalBody(day: string, body: ApiJournalBodyUpsert) {
  return api.put<ApiJournalBodyUpsertResponse>(`/journal/body/${day}`, body)
}

export function getJournalRecord(id: string) {
  return api.get<ApiJournalRecordRead>(`/journal/records/${id}`)
}

export function removeJournalRecord(id: string) {
  return api.delete(`/journal/records/${id}`)
}
