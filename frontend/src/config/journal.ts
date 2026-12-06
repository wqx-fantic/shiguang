import type {
  DiaryMood,
  JournalAddCategory,
  JournalTypeOption,
  PeriodFlow,
  PeriodPain,
} from '../types'

/** 记万物类型筛选默认值（服务端偏好为空时使用） */
export const defaultJournalTypes: JournalTypeOption[] = [
  { id: 'diary', label: '日记', icon: 'edit_note', enabled: true },
  { id: 'water', label: '喝水', icon: 'water_drop', enabled: true },
  { id: 'todo', label: '待办', icon: 'check_circle', enabled: true },
  { id: 'period', label: '经期', icon: 'female', enabled: true },
  { id: 'intimacy', label: '爱爱', icon: 'favorite', enabled: false },
]

export const journalKindBarColors: Record<string, string> = {
  diary: '#45683c',
  water: '#3d7dd8',
  todo: '#c98a2d',
  period: '#c04a32',
  intimacy: '#c75f8f',
  ledger: '#c98a2d',
}

/** 自定义类型可选图标 */
export const customTypeIconOptions = [
  'spa',
  'self_improvement',
  'menu_book',
  'fitness_center',
  'coffee',
  'music_note',
  'pets',
  'local_florist',
  'nightlight',
  'psychology',
  'edit_note',
  'favorite',
] as const

/** 自定义类型可选色 */
export const customTypeColorOptions = [
  '#5B8A72',
  '#6B7FBF',
  '#C98A2D',
  '#C04A32',
  '#8B6BB0',
  '#4A9B8C',
  '#7A8B6F',
  '#B07A5C',
] as const

export function newCustomTypeId() {
  const hex = Array.from(crypto.getRandomValues(new Uint8Array(6)))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
  return `ct_${hex}`
}

export const journalAddCategories: {
  id: JournalAddCategory
  label: string
  icon: string
  description: string
}[] = [
  { id: 'diary', label: '日记', icon: 'edit_note', description: '记录心情与文字' },
  { id: 'ledger', label: '记账', icon: 'payments', description: '记一笔支出或收入' },
  { id: 'water', label: '喝水', icon: 'water_drop', description: '记一杯水，同步到喝水模块' },
  { id: 'todo', label: '待办', icon: 'check_circle', description: '添加待办，同步到待办模块' },
  { id: 'body', label: '经期', icon: 'female', description: '记录经期' },
]

export const diaryMoodOptions: { id: DiaryMood; label: string; emoji: string }[] = [
  { id: 'great', label: '超开心', emoji: '😄' },
  { id: 'good', label: '还不错', emoji: '🙂' },
  { id: 'neutral', label: '一般', emoji: '😐' },
  { id: 'low', label: '有点丧', emoji: '😔' },
  { id: 'bad', label: '很糟糕', emoji: '😣' },
]

export const periodFlowOptions: { id: PeriodFlow; label: string }[] = [
  { id: 'light', label: '少' },
  { id: 'medium', label: '中' },
  { id: 'heavy', label: '多' },
]

export const periodPainOptions: { id: PeriodPain; label: string }[] = [
  { id: 'none', label: '无不适' },
  { id: 'mild', label: '轻微' },
  { id: 'moderate', label: '明显' },
  { id: 'severe', label: '严重' },
]

export const periodSymptomOptions = [
  '腹痛',
  '腰酸',
  '头痛',
  '胸胀',
  '疲劳',
  '情绪波动',
  '痘痘',
] as const

export const waterQuickOptions = [
  { label: '玻璃杯', value: 250, icon: 'local_drink' },
  { label: '马克杯', value: 350, icon: 'coffee' },
  { label: '水瓶', value: 500, icon: 'water_bottle' },
  { label: '大杯', value: 750, icon: 'water_full' },
] as const
