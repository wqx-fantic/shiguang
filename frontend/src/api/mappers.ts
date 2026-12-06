import type {
  CrochetProject,
  CrochetStatus,
  JournalListItem,
  JournalPayload,
  JournalRecord,
  TodoItem,
  WaterEntry,
} from '../types'
import type {
  ApiCrochetProject,
  ApiCrochetProjectCreate,
  ApiCrochetProjectDetail,
  ApiCrochetProjectPatch,
} from './crochet'
import type { ApiTodo, ApiTodoCreate } from './todos'
import type { ApiWaterEntry } from './water'
import type { ApiJournalGroup, ApiJournalListItem, ApiJournalRecordRead } from './journal'
import { stripHtmlTags } from '../utils/text'

export function mapTodo(todo: ApiTodo): TodoItem {
  return {
    id: String(todo.id),
    title: todo.title,
    done: todo.done,
    due: todo.due_date,
    note: todo.note || undefined,
    priority: todo.priority === 'high' ? 'high' : 'normal',
    tag: todo.tag || undefined,
    createdAt: todo.created_at,
  }
}

export function mapTodoCreate(input: {
  title: string
  due: string
  note?: string
  priority?: 'high' | 'normal'
  tag?: string
}): ApiTodoCreate {
  return {
    title: input.title,
    due_date: input.due,
    note: input.note ?? '',
    priority: input.priority ?? 'normal',
    tag: input.tag ?? '',
  }
}

export function mapWaterEntry(entry: ApiWaterEntry): WaterEntry {
  return {
    id: String(entry.id),
    amount: entry.amount_ml,
    time: entry.recorded_at,
    note: entry.note,
  }
}

export function mapJournalListItem(item: ApiJournalListItem): JournalListItem {
  return {
    id: item.id,
    kind: item.kind as JournalListItem['kind'],
    date: item.date,
    title: item.title,
    // 富文本正文入库后 summary 可能含 HTML，列表展示时转纯文本
    summary: stripHtmlTags(item.summary),
    timeLabel: item.time_label,
    sourceId: item.source_id ? String(item.source_id) : undefined,
    route: item.route ?? undefined,
    displayGroup: (item.display_group as JournalListItem['displayGroup']) ?? undefined,
  }
}

export function mapJournalGroup(group: ApiJournalGroup) {
  return {
    kind: group.kind,
    label: group.label,
    icon: group.icon,
    list: group.items.map(mapJournalListItem),
  }
}

export function mapJournalRecord(record: ApiJournalRecordRead): JournalRecord {
  return {
    id: String(record.id),
    kind: record.kind as JournalRecord['kind'],
    date: record.record_date,
    title: record.title,
    summary: record.summary || undefined,
    time: record.recorded_at ?? undefined,
    sourceId: String(record.id),
    payload: record.payload as JournalPayload,
    createdAt: record.created_at,
  }
}

export function mapCrochetProject(project: ApiCrochetProject): CrochetProject {
  return {
    id: String(project.id),
    name: project.name,
    description: project.description,
    images: project.cover_url ? [project.cover_url] : [],
    tags: project.tags ?? [],
    status: project.status as CrochetStatus,
    yarnName: project.yarn_name ?? undefined,
    color: project.color ?? undefined,
    note: project.note ?? undefined,
    source: project.source ?? undefined,
    updatedAt: project.updated_at,
  }
}

export function mapCrochetProjectDetail(detail: ApiCrochetProjectDetail): CrochetProject {
  const base = mapCrochetProject(detail)
  return {
    ...base,
    images: detail.images
      .map((image) => image.url || image.object_key)
      .filter(Boolean),
  }
}

export function mapCrochetCreate(input: {
  name: string
  description?: string
  tags?: string[]
  status?: CrochetStatus
  color?: string
  yarnName?: string
  note?: string
}): ApiCrochetProjectCreate {
  return {
    name: input.name,
    description: input.description ?? '',
    status: input.status ?? 'in_progress',
    yarn_name: input.yarnName ?? null,
    color: input.color ?? null,
    note: input.note ?? null,
    tags: input.tags ?? [],
  }
}

export function mapCrochetPatch(patch: Partial<CrochetProject>): ApiCrochetProjectPatch {
  const out: ApiCrochetProjectPatch = {}
  if (patch.name !== undefined) out.name = patch.name
  if (patch.description !== undefined) out.description = patch.description
  if (patch.status !== undefined) out.status = patch.status
  if (patch.yarnName !== undefined) out.yarn_name = patch.yarnName ?? null
  if (patch.color !== undefined) out.color = patch.color ?? null
  if (patch.note !== undefined) out.note = patch.note ?? null
  if (patch.tags !== undefined) out.tags = patch.tags
  return out
}
