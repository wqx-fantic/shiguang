import { api } from './client'
import { compressImage } from '../utils/image'

export type CollectionKind = 'crochet' | 'recipe' | 'note'
export type CollectionStatus = 'draft' | 'in_progress' | 'completed' | 'archived' | 'saved'

export interface ApiCollectionImage {
  index?: number
  object_key?: string | null
  url?: string | null
  source_url?: string | null
  width?: number | null
  height?: number | null
}

export interface ApiCollection {
  id: string
  name: string
  description: string
  kind: CollectionKind
  status: CollectionStatus | null
  tags: string[]
  cover_key: string | null
  cover_url: string | null
  images: ApiCollectionImage[]
  payload: Record<string, unknown>
  source: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface ApiCollectionCreate {
  name: string
  description?: string
  kind?: CollectionKind
  status?: CollectionStatus | null
  tags?: string[]
  payload?: Record<string, unknown>
}

export type ApiCollectionPatch = Partial<ApiCollectionCreate> & {
  cover_url?: string | null
  cover_key?: string | null
}

export interface ApiCollectionListResponse {
  items: ApiCollection[]
  next_cursor: string | null
}

export const KIND_LABELS: Record<CollectionKind, string> = {
  crochet: '钩织',
  recipe: '菜谱',
  note: '其它',
}

export const RECIPE_CATEGORIES = ['家常菜', '汤羹', '主食', '甜点', '小吃'] as const
export const RECIPE_DIFFICULTIES = ['简单', '中等', '较难'] as const

export function listCollections(params?: {
  kind?: string
  status?: string
  tag?: string
  cursor?: string
  limit?: number
}) {
  const query = new URLSearchParams()
  if (params?.kind) query.set('kind', params.kind)
  if (params?.status) query.set('status', params.status)
  if (params?.tag) query.set('tag', params.tag)
  if (params?.cursor) query.set('cursor', params.cursor)
  if (params?.limit !== undefined) query.set('limit', String(params.limit))
  const qs = query.toString()
  return api.get<ApiCollectionListResponse>(`/collections${qs ? `?${qs}` : ''}`)
}

export function getCollection(id: string) {
  return api.get<ApiCollection>(`/collections/${id}`)
}

export function createCollection(body: ApiCollectionCreate) {
  return api.post<ApiCollection>('/collections', body)
}

export function updateCollection(id: string, body: ApiCollectionPatch) {
  return api.patch<ApiCollection>(`/collections/${id}`, body)
}

export function deleteCollection(id: string) {
  return api.delete(`/collections/${id}`)
}

export function deleteCollectionImage(id: string, imageIndex: number) {
  return api.delete(`/collections/${id}/images/${imageIndex}`)
}

export async function uploadCollectionImage(id: string, file: File) {
  const compressed = await compressImage(file)
  const urlRes = await api.post<{
    upload_url: string
    object_key: string
    public_url: string
  }>(`/collections/${id}/images/upload-url`, {
    content_type: compressed.type || 'image/jpeg',
    filename: compressed.name,
  })
  await fetch(urlRes.upload_url, {
    method: 'PUT',
    headers: { 'Content-Type': compressed.type || 'image/jpeg' },
    body: compressed,
  })
  return api.post<ApiCollection>(`/collections/${id}/images/confirm`, {
    object_key: urlRes.object_key,
  })
}
