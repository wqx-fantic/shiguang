import { computed, ref } from 'vue'
import { createWaterEntry, getWaterDay, getWaterWeek, removeWaterEntry } from '../api/water'
import { getPreferences, updateWaterGoal } from '../api/preferences'
import { mapWaterEntry } from '../api/mappers'
import type { WaterEntry } from '../types'
import { dateKey, weekdayLabel } from '../utils/date'

export const WATER_GOAL = 2000

/** 模块级单例：多个页面共享同一份状态，避免 KeepAlive 下状态分叉 */
const apiEntries = ref<WaterEntry[]>([])
const apiDays = ref<Record<string, number>>({})
const apiWeek = ref<{ key: string; label: string; total: number }[]>([])
const apiGoal = ref(WATER_GOAL)
const loaded = ref(false)
const loading = ref(false)

export function useWater() {
  const todayKey = dateKey()

  const goal = computed(() => apiGoal.value)

  const todayEntries = computed(() =>
    apiEntries.value.filter((e) => dateKey(new Date(e.time)) === todayKey),
  )
  const todayTotal = computed(() => todayEntries.value.reduce((sum, e) => sum + e.amount, 0))

  function weekly() {
    return apiWeek.value
  }

  async function refreshGoal() {
    try {
      const prefs = await getPreferences()
      apiGoal.value = prefs.water_goal_ml > 0 ? prefs.water_goal_ml : WATER_GOAL
    } catch (error) {
      console.error('[water] refresh goal failed', error)
    }
  }

  async function refresh(day = todayKey) {
    loading.value = true
    try {
      const [dayRes, weekRes] = await Promise.all([
        getWaterDay(day),
        getWaterWeek(),
        refreshGoal(),
      ])
      apiEntries.value = dayRes.entries.map(mapWaterEntry)
      apiDays.value[day] = dayRes.total_ml
      apiWeek.value = weekRes.items.map((item, index) => ({
        key: item.date,
        label: index === weekRes.items.length - 1 ? '今天' : weekdayLabel(item.date),
        total: item.total_ml,
      }))
      loaded.value = true
    } catch (error) {
      console.error('[water] refresh failed', error)
    } finally {
      loading.value = false
    }
  }

  async function refreshWeek() {
    try {
      const weekRes = await getWaterWeek()
      apiWeek.value = weekRes.items.map((item, index) => ({
        key: item.date,
        label: index === weekRes.items.length - 1 ? '今天' : weekdayLabel(item.date),
        total: item.total_ml,
      }))
    } catch (error) {
      console.error('[water] week refresh failed', error)
    }
  }

  async function add(amount: number, note = '') {
    const optimistic: WaterEntry = {
      id: `tmp-${Date.now()}`,
      amount,
      time: new Date().toISOString(),
      note,
    }
    apiEntries.value.push(optimistic)
    try {
      const created = await createWaterEntry({ amount_ml: amount, note })
      const mapped = mapWaterEntry({
        id: created.id,
        amount_ml: created.amount_ml,
        recorded_at: created.recorded_at,
        note,
      })
      const idx = apiEntries.value.findIndex((e) => e.id === optimistic.id)
      if (idx >= 0) apiEntries.value[idx] = mapped
      else apiEntries.value.push(mapped)
      await refreshWeek()
    } catch (error) {
      apiEntries.value = apiEntries.value.filter((e) => e.id !== optimistic.id)
      console.error('[water] create failed', error)
    }
  }

  async function addForDate(amount: number, date: string, note = '') {
    const now = new Date()
    const timePart = now.toTimeString().slice(0, 8)
    const recordedAt = new Date(`${date}T${timePart}`).toISOString()
    try {
      const created = await createWaterEntry({ amount_ml: amount, recorded_at: recordedAt, note })
      if (date === todayKey) {
        apiEntries.value.push(
          mapWaterEntry({
            id: created.id,
            amount_ml: created.amount_ml,
            recorded_at: created.recorded_at,
            note,
          }),
        )
        await refreshWeek()
      }
    } catch (error) {
      console.error('[water] create for date failed', error)
    }
  }

  async function remove(id: string) {
    const removed = apiEntries.value.find((e) => e.id === id)
    apiEntries.value = apiEntries.value.filter((e) => e.id !== id)
    try {
      await removeWaterEntry(id)
      await refreshWeek()
    } catch (error) {
      if (removed) apiEntries.value.push(removed)
      console.error('[water] remove failed', error)
    }
  }

  async function setGoal(ml: number) {
    const next = Math.min(8000, Math.max(500, Math.round(ml)))
    const previous = apiGoal.value
    apiGoal.value = next
    try {
      const prefs = await updateWaterGoal(next)
      apiGoal.value = prefs.water_goal_ml > 0 ? prefs.water_goal_ml : next
    } catch (error) {
      apiGoal.value = previous
      console.error('[water] set goal failed', error)
      throw error
    }
  }

  return {
    days: apiDays,
    entries: apiEntries,
    todayEntries,
    todayTotal,
    todayKey,
    goal,
    add,
    addForDate,
    remove,
    setGoal,
    weekly,
    refresh,
    refreshWeek,
    refreshGoal,
    loading,
  }
}
