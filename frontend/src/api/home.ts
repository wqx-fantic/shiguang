import { api } from './client'

export interface ApiHomeWaterSummary {
  goal_ml: number
  total_ml: number
  percent: number
}

export interface ApiHomeTodoItem {
  id: string
  title: string
  priority: string
  due: string
}

export interface ApiHomeTodoSummary {
  pending_count: number
  today_items: ApiHomeTodoItem[]
}

export interface ApiHomeActiveProject {
  id: string
  name: string
  status: string
  cover_url: string | null
}

export interface ApiHomeSummary {
  date: string
  water: ApiHomeWaterSummary
  todos: ApiHomeTodoSummary
  crochet: ApiHomeActiveProject | null
}

export function getHomeSummary(date?: string) {
  return api.get<ApiHomeSummary>(`/home/summary${date ? `?date=${date}` : ''}`)
}
