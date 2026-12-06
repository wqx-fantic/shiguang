export type TabId =
  | 'collection'
  | 'water'
  | 'home'
  | 'journal'
  | 'todo'
  | 'inspiration'
  // 兼容旧偏好短暂出现；normalize 时会 remap
  | 'crochet'
  | 'recipe'

export type CrochetStatus = 'draft' | 'in_progress' | 'completed' | 'archived'

export interface CrochetProject {
  id: string
  name: string
  description: string
  images: string[]
  tags: string[]
  status: CrochetStatus
  yarnName?: string
  color?: string
  note?: string
  /** 小红书收藏来源（转存时记录） */
  source?: {
    platform?: string
    note_id?: string
    note_url?: string
    author?: string
    collected_at?: string
  }
  updatedAt: string
  /** @deprecated 旧版字段，读取时迁移 */
  category?: string
  totalRows?: number
  doneRows?: number
}

export interface WaterEntry {
  id: string
  amount: number
  time: string
  note: string
}

export interface TodoItem {
  id: string
  title: string
  done: boolean
  due: string
  note?: string
  priority?: 'high' | 'normal'
  tag?: string
  createdAt: string
}

export type JournalEntryKind = 'diary' | 'water' | 'todo' | 'period' | 'intimacy' | 'ledger'

/** 系统类型或自定义类型 id（ct_xxxx） */
export type JournalKindId = JournalEntryKind | (string & {})

/** 添加记录时的入口分类（经期/爱爱都走 body；自定义走 custom:{id}） */
export type JournalAddCategory =
  | 'diary'
  | 'water'
  | 'todo'
  | 'body'
  | 'ledger'
  | `custom:${string}`
  | 'create-custom'

export type DiaryMood = 'great' | 'good' | 'neutral' | 'low' | 'bad'
export type PeriodFlow = 'light' | 'medium' | 'heavy'
export type PeriodPain = 'none' | 'mild' | 'moderate' | 'severe'

export interface DiaryPayload {
  mood?: DiaryMood
  content?: string
}

export interface PeriodPayload {
  /** 标记为经期第一天 */
  periodStart?: boolean
  flow?: PeriodFlow
  pain?: PeriodPain
  symptoms?: string[]
}

export interface IntimacyPayload {
  protection?: boolean
  note?: string
}

export type JournalPayload = DiaryPayload | PeriodPayload | IntimacyPayload | Record<string, unknown>

export interface JournalTypeOption {
  id: JournalKindId
  label: string
  icon: string
  enabled: boolean
  /** 自定义类型颜色 */
  color?: string
  custom?: boolean
}

export interface JournalCustomType {
  id: string
  label: string
  icon: string
  color: string
  enabled: boolean
  template: 'note'
}

export interface JournalRecord {
  id: string
  kind: JournalKindId
  date: string
  title: string
  summary?: string
  time?: string
  sourceId?: string
  payload?: JournalPayload
  createdAt: string
}

export interface JournalListItem {
  id: string
  kind: JournalKindId
  date: string
  title: string
  summary: string
  timeLabel: string
  sourceId?: string
  route?: string
  /** 列表分组用：身体类合并 period + intimacy */
  displayGroup?: 'body' | JournalKindId
}

export interface UserProfile {
  nickname: string
  avatarText: string
  mode: string
}
