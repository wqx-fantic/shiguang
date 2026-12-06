import { computed, ref } from 'vue'
import { getPreferences, updateBottomTabs } from '../api/preferences'
import {
  DEFAULT_BOTTOM_TAB_IDS,
  LEGACY_SHIPPED_BOTTOM_TAB_KEYS,
  defaultContentPath,
  getTabById,
  MAX_BOTTOM_TABS,
  MIN_BOTTOM_TABS,
  TAB_REGISTRY,
  remapLegacyTabId,
} from '../config/tabs'
import type { TabId } from '../types'

/** 模块级单例，确保 TabBar / 抽屉 / 配置面板共享同一份状态 */
const bottomTabIds = ref<TabId[]>([...DEFAULT_BOTTOM_TAB_IDS])
const loaded = ref(false)
const loading = ref(false)
let inflight: Promise<void> | null = null

function normalizeTabIds(ids: TabId[]): TabId[] {
  const remapped = ids
    .map((id) => remapLegacyTabId(id))
    .filter((id): id is TabId => Boolean(id))
  const valid = remapped.filter((id) => TAB_REGISTRY.some((t) => t.id === id))
  const unique = [...new Set(valid)]
  if (unique.length < MIN_BOTTOM_TABS) return [...DEFAULT_BOTTOM_TAB_IDS]
  return unique.slice(0, MAX_BOTTOM_TABS)
}

export function useTabConfig() {
  async function refresh() {
    loading.value = true
    try {
      const prefs = await getPreferences()
      const stored = prefs.bottom_tab_ids as TabId[]
      if (stored.length) {
        const key = stored.join(',')
        const isShippedDefault = LEGACY_SHIPPED_BOTTOM_TAB_KEYS.includes(key)
        const next = isShippedDefault
          ? [...DEFAULT_BOTTOM_TAB_IDS]
          : normalizeTabIds(stored)
        bottomTabIds.value = next
        const remappedChanged = stored.join(',') !== next.join(',')
        if (isShippedDefault || remappedChanged) {
          updateBottomTabs(next).catch((error) => {
            console.error('[tabs] migrate default tabs failed', error)
          })
        }
      }
      loaded.value = true
    } catch (error) {
      console.error('[tabs] refresh failed', error)
    } finally {
      loading.value = false
    }
  }

  async function ensureLoaded() {
    if (loaded.value) return
    if (!inflight) {
      inflight = refresh().finally(() => {
        inflight = null
      })
    }
    await inflight
  }

  function firstContentPath() {
    return bottomTabs.value[0]?.to ?? defaultContentPath()
  }

  function setBottomTabs(ids: TabId[]) {
    const previous = bottomTabIds.value
    const next = normalizeTabIds(ids)
    if (previous.join(',') === next.join(',')) return
    bottomTabIds.value = next
    updateBottomTabs(next)
      .then((prefs) => {
        if (prefs.bottom_tab_ids.length) {
          bottomTabIds.value = normalizeTabIds(prefs.bottom_tab_ids as TabId[])
        }
      })
      .catch((error) => {
        // 乐观更新失败回滚
        bottomTabIds.value = previous
        console.error('[tabs] update failed', error)
      })
  }

  function toggleBottomTab(id: TabId): { ok: boolean; reason?: string } {
    const current = normalizeTabIds(bottomTabIds.value)
    if (current.includes(id)) {
      if (current.length <= MIN_BOTTOM_TABS) {
        return { ok: false, reason: `至少保留 ${MIN_BOTTOM_TABS} 个菜单` }
      }
      setBottomTabs(current.filter((x) => x !== id))
      return { ok: true }
    }
    if (current.length >= MAX_BOTTOM_TABS) {
      return { ok: false, reason: `最多显示 ${MAX_BOTTOM_TABS} 个菜单` }
    }
    setBottomTabs([...current, id])
    return { ok: true }
  }

  function moveBottomTab(id: TabId, direction: -1 | 1) {
    const current = [...normalizeTabIds(bottomTabIds.value)]
    const idx = current.indexOf(id)
    if (idx < 0) return
    const next = idx + direction
    if (next < 0 || next >= current.length) return
    ;[current[idx], current[next]] = [current[next], current[idx]]
    setBottomTabs(current)
  }

  function isBottomTab(id: TabId) {
    return normalizeTabIds(bottomTabIds.value).includes(id)
  }

  const bottomTabs = computed(() =>
    normalizeTabIds(bottomTabIds.value)
      .map((id) => getTabById(id))
      .filter(Boolean)
      .map((t) => t!),
  )

  const overflowTabs = computed(() =>
    TAB_REGISTRY.filter((t) => !normalizeTabIds(bottomTabIds.value).includes(t.id)),
  )

  const activeBottomIds = computed(() => normalizeTabIds(bottomTabIds.value))

  return {
    bottomTabIds,
    activeBottomIds,
    bottomTabs,
    overflowTabs,
    setBottomTabs,
    toggleBottomTab,
    moveBottomTab,
    isBottomTab,
    refresh,
    ensureLoaded,
    firstContentPath,
    loading,
    minTabs: MIN_BOTTOM_TABS,
    maxTabs: MAX_BOTTOM_TABS,
    allTabs: TAB_REGISTRY,
  }
}
