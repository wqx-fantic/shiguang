import { api } from './client'

export interface ApiJournalTypeFilter {
  id: string
  label: string
  icon: string
  enabled: boolean
}

export interface ApiJournalCustomType {
  id: string
  label: string
  icon: string
  color: string
  enabled: boolean
  template: 'note'
}

export interface ApiPreferences {
  user_id: string
  bottom_tab_ids: string[]
  journal_type_filters: ApiJournalTypeFilter[]
  journal_custom_types?: ApiJournalCustomType[]
  water_goal_ml: number
  timezone: string
}

export function getPreferences() {
  return api.get<ApiPreferences>('/preferences')
}

export function updateJournalTypes(filters: ApiJournalTypeFilter[]) {
  return api.put<ApiPreferences>('/preferences/journal-types', { journal_type_filters: filters })
}

export function updateJournalCustomTypes(types: ApiJournalCustomType[]) {
  return api.put<ApiPreferences>('/preferences/journal-custom-types', {
    journal_custom_types: types,
  })
}

export function updateBottomTabs(bottom_tab_ids: string[]) {
  return api.put<ApiPreferences>('/preferences/tabs', { bottom_tab_ids })
}

export function updateWaterGoal(water_goal_ml: number) {
  return api.put<ApiPreferences>('/preferences/water-goal', { water_goal_ml })
}
