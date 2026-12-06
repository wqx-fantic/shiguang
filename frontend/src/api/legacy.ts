import { api } from './client'
import { ACCESS_KEY, REFRESH_KEY } from './auth'

/** 过渡期 localStorage 键前缀，迁移完成后全部清除 */
export const LEGACY_STORAGE_PREFIX = 'shiguang.'

/** 认证 Token 也以 shiguang. 开头，清理业务数据时必须保留 */
const AUTH_TOKEN_KEYS = new Set([ACCESS_KEY, REFRESH_KEY])

export const LEGACY_STORAGE_KEYS = [
  'shiguang.water.entries',
  'shiguang.water.days',
  'shiguang.todos',
  'shiguang.crochet',
  'shiguang.journal.records',
  'shiguang.journal.types',
  'shiguang.tabs.bottom',
] as const

/**
 * 迁移用的客户端 ID（跨登录保留，保证后端 (client_id, item.id) 幂等）。
 * 故意不使用 `shiguang.` 前缀，避免被 clearLegacyLocalStorage 清掉。
 */
const MIGRATION_CLIENT_KEY = 'shiguang_migration_client_id'

export function hasLegacyLocalData(): boolean {
  return LEGACY_STORAGE_KEYS.some((key) => localStorage.getItem(key) !== null)
}

/** 收集待导入的 localStorage 快照（发送前规范化，避免旧数据形态触发后端 422） */
export function collectLegacyLocalPayload() {
  const read = <T>(key: string): T | null => {
    try {
      const raw = localStorage.getItem(key)
      return raw ? (JSON.parse(raw) as T) : null
    } catch {
      return null
    }
  }

  // 后端要求 list[dict]：缺失或非数组时降级为 []
  const asArray = (value: unknown): unknown[] =>
    Array.isArray(value) ? (value as unknown[]) : []

  // 旧版钩织数据（category/totalRows/doneRows）缺少 status，导入会被后端跳过；
  // 这里按旧版迁移规则补全 status，避免导入即丢失。
  const normalizeCrochet = (items: unknown[]): unknown[] =>
    items.map((raw) => {
      const item = (raw ?? {}) as Record<string, unknown>
      const done = Number(item.doneRows ?? 0) >= Number(item.totalRows ?? 1)
      return {
        ...item,
        status:
          typeof item.status === 'string' && item.status.length > 0
            ? item.status
            : done
              ? 'completed'
              : 'in_progress',
      }
    })

  // 后端要求 3–5 项字符串：不满足时降级为 null（后端允许不更新）
  const rawTabs = read<unknown>('shiguang.tabs.bottom')
  const bottomTabIds = Array.isArray(rawTabs)
    ? rawTabs.filter((id): id is string => typeof id === 'string')
    : []
  const validBottomTabIds =
    bottomTabIds.length >= 3 && bottomTabIds.length <= 5 ? bottomTabIds : null

  // 后端要求 id/label/icon/enabled 齐全：过滤残缺条目
  const rawTypes = asArray(read<unknown>('shiguang.journal.types'))
  const journalTypeFilters = rawTypes
    .map((raw) => raw as Record<string, unknown>)
    .filter(
      (item) =>
        item &&
        typeof item === 'object' &&
        typeof item.id === 'string' &&
        typeof item.label === 'string' &&
        typeof item.icon === 'string' &&
        typeof item.enabled === 'boolean',
    )

  return {
    water_entries: asArray(read<unknown>('shiguang.water.entries')),
    todos: asArray(read<unknown>('shiguang.todos')),
    crochet_projects: normalizeCrochet(asArray(read<unknown>('shiguang.crochet'))),
    journal_records: asArray(read<unknown>('shiguang.journal.records')),
    preferences: {
      bottom_tab_ids: validBottomTabIds,
      journal_type_filters: journalTypeFilters,
    },
  }
}

/** 导入成功后调用，废弃 localStorage 业务存储 */
export function clearLegacyLocalStorage() {
  for (const key of LEGACY_STORAGE_KEYS) {
    localStorage.removeItem(key)
  }
  // 兜底：清除任何遗漏的 shiguang.* 键
  const toRemove: string[] = []
  for (let i = 0; i < localStorage.length; i++) {
    const key = localStorage.key(i)
    if (key?.startsWith(LEGACY_STORAGE_PREFIX) && !AUTH_TOKEN_KEYS.has(key)) {
      toRemove.push(key)
    }
  }
  toRemove.forEach((key) => localStorage.removeItem(key))
}

function getOrCreateClientId(): string {
  let id = localStorage.getItem(MIGRATION_CLIENT_KEY)
  if (!id) {
    id =
      typeof crypto !== 'undefined' && 'randomUUID' in crypto
        ? crypto.randomUUID()
        : `legacy-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
    localStorage.setItem(MIGRATION_CLIENT_KEY, id)
  }
  return id
}

export interface LegacyImportResult {
  imported: number
  skipped: number
}

/** 一次性导入（POST /sync/import-local），成功后清理本地数据 */
export async function importLegacyLocalData(clientId: string): Promise<LegacyImportResult> {
  const payload = collectLegacyLocalPayload()
  const res = await api.post<LegacyImportResult>('/sync/import-local', {
    client_id: clientId,
    payload,
  })
  return res
}

/**
 * 登录/会话恢复后调用：存在本地业务数据则一次性导入云端并清理；
 * 失败时保留本地数据（避免数据丢失），下次登录重试。
 */
export async function maybeImportLegacyData(): Promise<boolean> {
  if (!hasLegacyLocalData()) return false
  try {
    await importLegacyLocalData(getOrCreateClientId())
    clearLegacyLocalStorage()
    return true
  } catch (error) {
    console.error('[legacy] 导入本地数据失败，保留本地数据待重试', error)
    return false
  }
}
