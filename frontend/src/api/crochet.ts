import { api } from './client'
import { compressImage } from '../utils/image'

export interface ApiCrochetImage {
  id: string
  object_key: string
  sort_order: number
  width: number | null
  height: number | null
  url: string | null
}

export interface ApiCrochetSource {
  platform?: string
  note_id?: string
  note_url?: string
  author?: string
  collected_at?: string
}

export interface ApiCrochetProject {
  id: string
  name: string
  description: string
  status: string
  yarn_name: string | null
  color: string | null
  note: string | null
  tags: string[]
  cover_image_key: string | null
  cover_url: string | null
  source: ApiCrochetSource | null
  updated_at: string
}

export interface ApiCrochetProjectDetail extends ApiCrochetProject {
  images: ApiCrochetImage[]
}

export interface ApiCrochetProjectCreate {
  name: string
  description?: string
  status?: string
  yarn_name?: string | null
  color?: string | null
  note?: string | null
  tags?: string[]
}

export type ApiCrochetProjectPatch = Partial<ApiCrochetProjectCreate>

export interface ApiCrochetListResponse {
  items: ApiCrochetProject[]
  next_cursor: string | null
}

export interface ApiCrochetUploadUrl {
  upload_url: string
  object_key: string
  public_url: string
}

export interface ApiCrochetImageConfirm {
  id: string
  object_key: string
  sort_order: number
  width: number | null
  height: number | null
  url: string | null
}

export function listCrochetProjects(params?: {
  status?: string
  cursor?: string
  limit?: number
}) {
  const query = new URLSearchParams()
  if (params?.status) query.set('status', params.status)
  if (params?.cursor) query.set('cursor', params.cursor)
  if (params?.limit !== undefined) query.set('limit', String(params.limit))
  const qs = query.toString()
  return api.get<ApiCrochetListResponse>(`/crochet/projects${qs ? `?${qs}` : ''}`)
}

export function getCrochetProject(id: string) {
  return api.get<ApiCrochetProjectDetail>(`/crochet/projects/${id}`)
}

export function createCrochetProject(body: ApiCrochetProjectCreate) {
  return api.post<ApiCrochetProject>('/crochet/projects', body)
}

export function updateCrochetProject(id: string, body: ApiCrochetProjectPatch) {
  return api.patch<ApiCrochetProject>(`/crochet/projects/${id}`, body)
}

export function removeCrochetProject(id: string) {
  return api.delete(`/crochet/projects/${id}`)
}

export function deleteCrochetImage(projectId: string, imageId: string) {
  return api.delete(`/crochet/projects/${projectId}/images/${imageId}`)
}

const ALLOWED_IMAGE_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp', 'image/gif'])

export async function uploadCrochetImages(
  projectId: string,
  files: File[],
  startOrder = 0,
): Promise<string[]> {
  const prepared = await Promise.all(
    files.map(async (file) => ({ file: await compressImage(file) })),
  )
  const uploaded: string[] = []

  for (const [index, item] of prepared.entries()) {
    const file = item.file
    if (!ALLOWED_IMAGE_TYPES.has(file.type)) continue
    const { upload_url, object_key, public_url } = await api.post<ApiCrochetUploadUrl>(
      `/crochet/projects/${projectId}/images/upload-url`,
      { content_type: file.type, filename: file.name },
    )
    const put = await fetch(upload_url, {
      method: 'PUT',
      headers: { 'Content-Type': file.type },
      body: file,
    })
    if (!put.ok) throw new Error(`图片上传失败：${put.status}`)
    const confirmed = await api.post<ApiCrochetImageConfirm>(
      `/crochet/projects/${projectId}/images/confirm`,
      {
        object_key,
        width: null,
        height: null,
        sort_order: startOrder + index,
      },
    )
    uploaded.push(confirmed.url || public_url)
  }
  return uploaded
}
