import { computed, ref } from 'vue'
import {
  createJournalCustom,
  createJournalDiary,
  getJournalCalendar,
  getJournalDay,
  getJournalRecord,
  removeJournalRecord,
  upsertJournalBody,
} from '../api/journal'
import {
  getPreferences,
  updateJournalCustomTypes,
  updateJournalTypes,
  type ApiJournalCustomType,
} from '../api/preferences'
import { mapJournalGroup, mapJournalRecord } from '../api/mappers'
import { stripHtmlTags } from '../utils/text'
import {
  customTypeColorOptions,
  defaultJournalTypes,
  diaryMoodOptions,
  journalKindBarColors,
  newCustomTypeId,
  periodFlowOptions,
  periodPainOptions,
} from '../config/journal'
import type {
  DiaryPayload,
  IntimacyPayload,
  JournalCustomType,
  JournalEntryKind,
  JournalKindId,
  JournalListItem,
  JournalRecord,
  JournalTypeOption,
  PeriodPayload,
} from '../types'

export const kindMeta: Record<
  JournalEntryKind,
  { label: string; icon: string; colorClass: string }
> = {
  diary: { label: '日记', icon: 'edit_note', colorClass: 'text-primary' },
  water: { label: '喝水', icon: 'water_drop', colorClass: 'text-primary' },
  todo: { label: '待办', icon: 'check_circle', colorClass: 'text-secondary' },
  period: { label: '经期', icon: 'female', colorClass: 'text-error' },
  intimacy: { label: '爱爱', icon: 'favorite', colorClass: 'text-tertiary' },
  ledger: { label: '记账', icon: 'payments', colorClass: 'text-secondary' },
}

const bodyGroupMeta = {
  label: '身体',
  icon: 'spa',
  colorClass: 'text-error',
}

type JournalGroupView = {
  kind: JournalKindId | 'body'
  meta: { label: string; icon: string; colorClass: string }
  list: JournalListItem[]
}

/** 模块级单例：记万物日历/日视图/记录缓存共享同一份服务端状态 */
const calendarMarks = ref<Set<string>>(new Set())
/** 日期 → 该日存在的记录类型（日历彩色类型条） */
const calendarKindDates = ref<Record<string, string[]>>({})
const dayGroups = ref<JournalGroupView[]>([])
const journalLoading = ref(false)
const apiTypeOptions = ref<JournalTypeOption[]>(defaultJournalTypes.map((t) => ({ ...t })))
const apiCustomTypes = ref<JournalCustomType[]>([])
const apiRecordsCache = ref<Record<string, JournalRecord>>({})

const moodLabel = Object.fromEntries(diaryMoodOptions.map((m) => [m.id, m.label]))
const flowLabel = Object.fromEntries(periodFlowOptions.map((f) => [f.id, f.label]))
const painLabel = Object.fromEntries(periodPainOptions.map((p) => [p.id, p.label]))

export function colorForKind(kind: string) {
  const custom = apiCustomTypes.value.find((t) => t.id === kind)
  if (custom?.color) return custom.color
  return journalKindBarColors[kind] ?? '#adb4a7'
}

export function metaForKind(kind: string) {
  if (kind in kindMeta) return kindMeta[kind as JournalEntryKind]
  const custom = apiCustomTypes.value.find((t) => t.id === kind)
  if (custom) {
    return {
      label: custom.label,
      icon: custom.icon,
      colorClass: 'text-primary',
    }
  }
  return { label: '自定义', icon: 'edit_note', colorClass: 'text-on-surface-variant' }
}

export interface BodyRecordInput {
  period?: boolean
  periodStart?: boolean
  intimacy?: boolean
  flow?: PeriodPayload['flow']
  pain?: PeriodPayload['pain']
  symptoms?: string[]
  protection?: boolean
  intimacyNote?: string
}

function buildPeriodTitle(payload: PeriodPayload) {
  if (payload.periodStart) return '经期开始'
  return '经期中'
}

function buildPeriodSummary(payload: PeriodPayload) {
  const parts: string[] = []
  if (payload.flow) parts.push(`流量${flowLabel[payload.flow]}`)
  if (payload.pain && payload.pain !== 'none') parts.push(painLabel[payload.pain])
  if (payload.symptoms?.length) parts.push(payload.symptoms.join('、'))
  return parts.join(' · ') || '已记录'
}

function buildIntimacySummary(payload: IntimacyPayload) {
  const parts: string[] = []
  if (payload.protection === true) parts.push('有保护')
  if (payload.protection === false) parts.push('无保护')
  if (payload.note) parts.push(payload.note)
  return parts.join(' · ') || '已记录'
}

export function formatRecordTitle(record: JournalRecord): string {
  if (record.kind === 'period') {
    return buildPeriodTitle((record.payload as PeriodPayload) ?? {})
  }
  if (record.kind === 'intimacy') return '爱爱'
  if (record.kind === 'diary') {
    const payload = record.payload as DiaryPayload | undefined
    if (payload?.mood) {
      const base = moodLabel[payload.mood]
      return record.title ? `${base} · ${record.title}` : base
    }
  }
  if (String(record.kind).startsWith('ct_')) {
    return record.title || metaForKind(record.kind).label
  }
  return record.title || '日记'
}

export function formatRecordSummary(record: JournalRecord): string {
  if (record.kind === 'period') {
    return buildPeriodSummary((record.payload as PeriodPayload) ?? {})
  }
  if (record.kind === 'intimacy') {
    return buildIntimacySummary((record.payload as IntimacyPayload) ?? {})
  }
  if (record.kind === 'diary' || String(record.kind).startsWith('ct_')) {
    const payload = record.payload as DiaryPayload | undefined
    return stripHtmlTags(record.summary || payload?.content || '')
  }
  return record.summary || ''
}

export function useJournal() {
  const records = computed<JournalRecord[]>(() => Object.values(apiRecordsCache.value))
  const customTypes = computed(() => apiCustomTypes.value)
  const typeOptions = computed<JournalTypeOption[]>(() => [
    ...apiTypeOptions.value,
    ...apiCustomTypes.value.map((t) => ({
      id: t.id,
      label: t.label,
      icon: t.icon,
      enabled: t.enabled,
      color: t.color,
      custom: true,
    })),
  ])

  const enabledKinds = computed(() =>
    typeOptions.value.filter((t) => t.enabled).map((t) => t.id),
  )
  const intimacyEnabled = computed(
    () => typeOptions.value.find((t) => t.id === 'intimacy')?.enabled ?? false,
  )

  async function addDiary(input: {
    date: string
    title: string
    mood?: DiaryPayload['mood']
    content?: string
  }) {
    const created = await createJournalDiary({
      record_date: input.date,
      title: input.title,
      mood: input.mood ?? null,
      content: input.content ?? null,
    })
    apiRecordsCache.value[created.id] = mapJournalRecord(created)
    return created
  }

  async function addCustomNote(input: {
    date: string
    typeId: string
    title?: string
    content?: string
  }) {
    const created = await createJournalCustom({
      record_date: input.date,
      type_id: input.typeId,
      title: input.title ?? '',
      content: input.content ?? null,
    })
    apiRecordsCache.value[created.id] = mapJournalRecord(created)
    return created
  }

  async function removeRecord(id: string) {
    await removeJournalRecord(id)
    delete apiRecordsCache.value[id]
  }

  function getRecord(id: string) {
    return apiRecordsCache.value[id] ?? null
  }

  async function loadRecord(id: string) {
    const record = await getJournalRecord(id)
    apiRecordsCache.value[record.id] = mapJournalRecord(record)
    return record
  }

  /** 缺省沿用 defaultJournalTypes（爱爱默认关），只有用户存过的才覆盖 */
  function mergeTypeFilters(filters: { id: string; enabled: boolean }[]) {
    const saved = new Map(filters.map((f) => [f.id, f.enabled]))
    return defaultJournalTypes.map((t) => ({
      ...t,
      enabled: saved.get(t.id) ?? t.enabled,
    }))
  }

  function mapCustomTypes(list: ApiJournalCustomType[] | undefined): JournalCustomType[] {
    return (list ?? []).map((t) => ({
      id: t.id,
      label: t.label,
      icon: t.icon,
      color: t.color || customTypeColorOptions[0],
      enabled: t.enabled !== false,
      template: 'note' as const,
    }))
  }

  async function refreshTypes() {
    try {
      const prefs = await getPreferences()
      const filters = prefs.journal_type_filters
      apiTypeOptions.value = filters.length
        ? mergeTypeFilters(filters)
        : defaultJournalTypes.map((t) => ({ ...t }))
      apiCustomTypes.value = mapCustomTypes(prefs.journal_custom_types)
    } catch (error) {
      console.error('[journal] refresh types failed', error)
    }
  }

  async function toggleType(id: JournalKindId) {
    const custom = apiCustomTypes.value.find((t) => t.id === id)
    if (custom) {
      const next = apiCustomTypes.value.map((t) =>
        t.id === id ? { ...t, enabled: !t.enabled } : t,
      )
      apiCustomTypes.value = next
      try {
        const prefs = await updateJournalCustomTypes(next)
        apiCustomTypes.value = mapCustomTypes(prefs.journal_custom_types)
      } catch (error) {
        console.error('[journal] toggle custom type failed', error)
        await refreshTypes()
      }
      return
    }

    const item = apiTypeOptions.value.find((t) => t.id === id)
    if (!item) return

    const next = apiTypeOptions.value.map((t) =>
      t.id === id ? { ...t, enabled: !t.enabled } : t,
    )
    apiTypeOptions.value = next
    try {
      const prefs = await updateJournalTypes(
        next.map((t) => ({
          id: t.id,
          label: t.label,
          icon: t.icon,
          enabled: t.enabled,
        })),
      )
      if (prefs.journal_type_filters.length) {
        apiTypeOptions.value = mergeTypeFilters(prefs.journal_type_filters)
      }
    } catch (error) {
      console.error('[journal] toggle type failed', error)
      await refreshTypes()
    }
  }

  async function saveCustomTypes(next: JournalCustomType[]) {
    apiCustomTypes.value = next
    const prefs = await updateJournalCustomTypes(next)
    apiCustomTypes.value = mapCustomTypes(prefs.journal_custom_types)
    return apiCustomTypes.value
  }

  async function createCustomType(input: {
    label: string
    icon: string
    color: string
  }) {
    const created: JournalCustomType = {
      id: newCustomTypeId(),
      label: input.label.trim(),
      icon: input.icon,
      color: input.color,
      enabled: true,
      template: 'note',
    }
    await saveCustomTypes([...apiCustomTypes.value, created])
    return created
  }

  async function removeCustomType(id: string) {
    await saveCustomTypes(apiCustomTypes.value.filter((t) => t.id !== id))
  }

  async function refreshMonth(year: number, month: number) {
    journalLoading.value = true
    try {
      const remote = await getJournalCalendar(year, month + 1)
      calendarMarks.value = new Set(remote.marked_dates)
      const kindMap: Record<string, string[]> = {}
      for (const item of remote.kind_dates ?? []) {
        kindMap[item.date] = item.kinds
      }
      calendarKindDates.value = kindMap
    } catch (error) {
      console.error('[journal] calendar refresh failed', error)
      calendarMarks.value = new Set()
      calendarKindDates.value = {}
    } finally {
      journalLoading.value = false
    }
  }

  function withGroupMeta(group: ReturnType<typeof mapJournalGroup>): JournalGroupView {
    return {
      kind: group.kind as JournalKindId | 'body',
      meta:
        group.kind === 'body'
          ? bodyGroupMeta
          : metaForKind(group.kind),
      list: group.list,
    }
  }

  async function refreshDay(day: string) {
    journalLoading.value = true
    try {
      const remote = await getJournalDay(day)
      dayGroups.value = remote.groups.map((group) => withGroupMeta(mapJournalGroup(group)))
      const bodyItems = dayGroups.value
        .filter((group) => group.kind === 'body')
        .flatMap((group) => group.list)
      await Promise.all(
        bodyItems.map((item) =>
          item.sourceId && !apiRecordsCache.value[item.sourceId]
            ? loadRecord(item.sourceId)
            : undefined,
        ),
      )
    } catch (error) {
      console.error('[journal] day refresh failed', error)
      dayGroups.value = []
    } finally {
      journalLoading.value = false
    }
  }

  async function ensureDayRecords(day: string) {
    await refreshDay(day)
  }

  function getBodyStateForDate(date: string): BodyRecordInput {
    const dayRecords = Object.values(apiRecordsCache.value).filter((r) => r.date === date)
    const period = dayRecords.find((r) => r.kind === 'period')
    const intimacy = dayRecords.find((r) => r.kind === 'intimacy')
    const periodPayload = period?.payload as PeriodPayload | undefined
    const intimacyPayload = intimacy?.payload as IntimacyPayload | undefined
    return {
      period: Boolean(period),
      periodStart: periodPayload?.periodStart,
      intimacy: Boolean(intimacy),
      flow: periodPayload?.flow,
      pain: periodPayload?.pain,
      symptoms: periodPayload?.symptoms ? [...periodPayload.symptoms] : [],
      protection: intimacyPayload?.protection,
      intimacyNote: intimacyPayload?.note,
    }
  }

  async function syncBodyRecords(date: string, input: BodyRecordInput) {
    const res = await upsertJournalBody(date, {
      period: input.period ?? false,
      period_start: input.periodStart ?? false,
      intimacy: input.intimacy ?? false,
      flow: input.flow ?? null,
      pain: input.pain ?? null,
      symptoms: input.symptoms ?? [],
      protection: input.protection ?? null,
      intimacy_note: input.intimacyNote ?? null,
    })
    // 清除该日旧的身体记录缓存，避免「取消勾选后仍显示旧状态」的残留
    for (const key of Object.keys(apiRecordsCache.value)) {
      const cached = apiRecordsCache.value[key]
      if (cached.date === date && (cached.kind === 'period' || cached.kind === 'intimacy')) {
        delete apiRecordsCache.value[key]
      }
    }
    for (const record of res.records) {
      apiRecordsCache.value[record.id] = mapJournalRecord(record)
    }
  }

  return {
    records,
    typeOptions,
    customTypes,
    enabledKinds,
    intimacyEnabled,
    kindMeta,
    bodyGroupMeta,
    addDiary,
    addCustomNote,
    createCustomType,
    removeCustomType,
    saveCustomTypes,
    syncBodyRecords,
    getBodyStateForDate,
    removeRecord,
    getRecord,
    loadRecord,
    toggleType,
    refreshTypes,
    formatRecordTitle,
    formatRecordSummary,
    colorForKind,
    metaForKind,
    calendarMarks,
    calendarKindDates,
    dayGroups,
    journalLoading,
    refreshMonth,
    refreshDay,
    ensureDayRecords,
  }
}
