import { api } from './client'

export interface ApiWaterEntry {
  id: string
  amount_ml: number
  recorded_at: string
  note: string
}

export interface ApiWaterDay {
  date: string
  total_ml: number
  entries: ApiWaterEntry[]
}

export interface ApiWaterWeekItem {
  date: string
  total_ml: number
}

export interface ApiWaterWeek {
  end_date: string
  items: ApiWaterWeekItem[]
}

export interface ApiWaterEntryCreated {
  id: string
  amount_ml: number
  recorded_at: string
  total_day_ml: number
}

export interface ApiWaterCreate {
  amount_ml: number
  recorded_at?: string
  note?: string
}

export function getWaterDay(date: string) {
  return api.get<ApiWaterDay>(`/water/day/${date}`)
}

export function getWaterWeek(end?: string) {
  return api.get<ApiWaterWeek>(`/water/week${end ? `?end=${end}` : ''}`)
}

export function createWaterEntry(body: ApiWaterCreate) {
  return api.post<ApiWaterEntryCreated>('/water/entries', body)
}

export function removeWaterEntry(id: string) {
  return api.delete(`/water/entries/${id}`)
}
