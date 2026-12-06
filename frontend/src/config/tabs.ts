import type { TabId } from '../types'

export interface TabRegistryItem {
  id: TabId
  label: string
  to: string
  icon: string
  view: string
}

export const TAB_REGISTRY: TabRegistryItem[] = [
  { id: 'home', label: '今日', to: '/today', icon: 'calendar_today', view: 'HomeView' },
  { id: 'journal', label: '记万物', to: '/journal', icon: 'edit_calendar', view: 'JournalView' },
  {
    id: 'inspiration',
    label: '灵感',
    to: '/inspiration',
    icon: 'lightbulb',
    view: 'InspirationView',
  },
  {
    id: 'collection',
    label: '收藏',
    to: '/collection',
    icon: 'bookmarks',
    view: 'CollectionView',
  },
  { id: 'water', label: '喝水', to: '/water', icon: 'water_drop', view: 'WaterView' },
  { id: 'todo', label: '待办', to: '/todo', icon: 'check_circle', view: 'TodoView' },
]

/** 固定末位：溢出模块 + 账号。不进 bottom_tab_ids */
export const MORE_TAB = {
  id: 'more' as const,
  label: '更多',
  to: '/more',
  icon: 'grid_view',
  view: 'MoreView',
}

/** 固定正中：和其他底栏一样是独立页面 */
export const AI_TAB = {
  id: 'ai' as const,
  label: '助手',
  to: '/ai',
  icon: 'auto_awesome',
  view: 'AiChatView',
}

export type TabBarChromeItem = TabRegistryItem | typeof MORE_TAB | typeof AI_TAB

/** 旧底栏指纹 → 迁移到新默认 */
export const LEGACY_FIVE_TAB_IDS: TabId[] = ['crochet', 'water', 'home', 'journal', 'todo'] as unknown as TabId[]
export const LEGACY_DEFAULT_BOTTOM_TAB_IDS: TabId[] = [
  'crochet',
  'water',
  'home',
  'journal',
] as unknown as TabId[]
export const LEGACY_DOMAIN_BOTTOM_TAB_IDS: TabId[] = [
  'crochet',
  'water',
  'journal',
] as unknown as TabId[]

/**
 * 通用 App 默认底栏内容位：首页 · 记录 · 灵感
 * 壳层再插入助手（正中）与「更多」（末位）
 */
export const DEFAULT_BOTTOM_TAB_IDS: TabId[] = ['home', 'journal', 'inspiration']

export const LEGACY_SHIPPED_BOTTOM_TAB_KEYS: string[] = [
  LEGACY_FIVE_TAB_IDS.join(','),
  LEGACY_DEFAULT_BOTTOM_TAB_IDS.join(','),
  LEGACY_DOMAIN_BOTTOM_TAB_IDS.join(','),
]

export const MIN_BOTTOM_TABS = 3
export const MAX_BOTTOM_TABS = 4

/** 旧 id → 新 id */
export function remapLegacyTabId(id: string): TabId | null {
  if (id === 'crochet' || id === 'recipe') return 'collection'
  if (TAB_REGISTRY.some((t) => t.id === id)) return id as TabId
  return null
}

export function isAppEntryPath(path: string) {
  return path === '/'
}

export function defaultContentPath() {
  return getTabById(DEFAULT_BOTTOM_TAB_IDS[0])?.to ?? '/today'
}

/** 内容 Tab 偏左切开，助手落在底栏正中，「更多」垫底 */
export function buildTabBarItems(contentTabs: TabRegistryItem[]): TabBarChromeItem[] {
  const mid = Math.ceil(contentTabs.length / 2)
  return [...contentTabs.slice(0, mid), AI_TAB, ...contentTabs.slice(mid), MORE_TAB]
}

export function getTabById(id: TabId) {
  return TAB_REGISTRY.find((t) => t.id === id)
}

export function getTabByPath(path: string) {
  if (path === AI_TAB.to || path.startsWith(`${AI_TAB.to}/`)) return AI_TAB
  if (path === MORE_TAB.to || path.startsWith(`${MORE_TAB.to}/`)) return MORE_TAB
  if (isAppEntryPath(path)) return undefined
  return TAB_REGISTRY.find((t) => path === t.to || path.startsWith(`${t.to}/`))
}
