import { api } from './client'

/** 小红书实时搜索结果项 */
export interface XhsSearchItem {
  note_id: string
  title: string
  author_nickname: string | null
  cover_url: string | null
  like_count: number | null
}

export interface XhsSearchResponse {
  keyword: string
  page: number
  total: number | null
  has_more: boolean
  /** 翻页会话标识，加载更多时回传 */
  search_id: string | null
  items: XhsSearchItem[]
}

/** 小红书笔记预览（正文 + 全部图片） */
export interface XhsNotePreview {
  note_id: string
  title: string
  desc: string
  author_id: string | null
  author_nickname: string | null
  author_avatar: string | null
  follower_count: number | null
  publish_time: string | null
  like_count: number | null
  collect_count: number | null
  comment_count: number | null
  note_url: string | null
  images: string[]
}

export type FavoriteKind = 'recipe' | 'crochet' | 'note'

export interface FavoriteItem {
  note_id: string
  /** 选中收藏的图片下标；缺省 = 一键收藏全部 */
  image_indices?: number[]
}

export interface FavoriteResult {
  kind: FavoriteKind
  id: string
  created: boolean
}

export function searchXhs(params: {
  keyword: string
  page?: number
  sort_type?: string
  note_type?: string
  time_filter?: string
  search_id?: string | null
}): Promise<XhsSearchResponse> {
  const query = new URLSearchParams({ keyword: params.keyword })
  if (params.page) query.set('page', String(params.page))
  if (params.sort_type) query.set('sort_type', params.sort_type)
  if (params.note_type) query.set('note_type', params.note_type)
  if (params.time_filter) query.set('time_filter', params.time_filter)
  if (params.search_id) query.set('search_id', params.search_id)
  return api.get<XhsSearchResponse>(`/xhs/search?${query.toString()}`)
}

export function previewXhs(noteId: string): Promise<XhsNotePreview> {
  return api.get<XhsNotePreview>(`/xhs/preview/${encodeURIComponent(noteId)}`)
}

export function favoriteXhs(
  kind: FavoriteKind,
  items: FavoriteItem[],
  tags: string[] = [],
): Promise<{ kind: FavoriteKind; results: FavoriteResult[] }> {
  return api.post('/xhs/favorites', { kind, tags, items })
}
