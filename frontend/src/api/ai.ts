import { API_BASE_URL } from '../config/api'
import { api, getAccessToken } from './client'

export interface AiStatus {
  enabled: boolean
  model: string
  tools: string[]
}

/** 模型提议、等用户点确认才落库的写操作 */
export interface AiPendingAction {
  token: string
  tool: string
  title: string
  summary: string
  arguments: Record<string, unknown>
}

export type AiStreamEvent =
  | { type: 'start'; conversationId: string }
  | { type: 'delta'; text: string }
  | { type: 'status'; label: string }
  | { type: 'tool'; name: string }
  | { type: 'tool_end'; name: string }
  | { type: 'action'; action: AiPendingAction }
  | { type: 'file'; attachment: AiAttachment }
  | { type: 'done'; conversationId: string }
  | { type: 'error'; code: string; message: string }

export interface AiConversationSummary {
  id: string
  title: string
  updated_at: string
  turns: number
  snippet?: string
}

export interface AiConversationMessage {
  role: 'user' | 'assistant'
  content: string
  attachments?: AiAttachment[]
}

export interface AiAttachment {
  file_id: string
  url: string
  filename: string
  content_type: string
  kind: string
}

export interface AiImageUploadUrl {
  file_id: string
  upload_url: string
  object_key: string
  public_url: string
  content_type: string
}

export function getAiStatus() {
  return api.get<AiStatus>('/ai/status')
}

export function listConversations() {
  return api.get<AiConversationSummary[]>('/ai/conversations')
}

export function getConversation(conversationId: string) {
  return api.get<{ conversation_id: string; messages: AiConversationMessage[] }>(
    `/ai/conversations/${conversationId}`,
  )
}

export function getAiImageUploadUrl(body: { filename: string; content_type: string }) {
  return api.post<AiImageUploadUrl>('/ai/images/upload-url', body)
}

export function confirmAiAction(token: string) {
  return api.post<{ executed: boolean; detail: Record<string, unknown> }>(
    `/ai/actions/${token}/confirm`,
    {},
  )
}

export function cancelAiAction(token: string) {
  return api.post<{ executed: boolean }>(`/ai/actions/${token}/cancel`, {})
}

export function clearAiConversation(conversationId: string) {
  return api.delete(`/ai/conversations/${conversationId}`)
}

/** 中文标签，用于在气泡里显示「正在……」 */
const TOOL_LABELS: Record<string, string> = {
  search_knowledge: '检索知识库',
  list_records: '清点记录',
  get_journal_entries: '翻阅记录',
  get_journal_stats: '统计记录',
  get_water_stats: '查询饮水',
  get_todos: '查看待办',
  search_chats: '翻查对话',
  search_files: '查找文件',
  web_search: '联网搜索',
  search_xhs: '搜索小红书',
  create_todo: '准备新建待办',
  log_water: '准备记录饮水',
  export_file: '生成文件',
}

export function toolLabel(name: string) {
  return TOOL_LABELS[name] ?? name
}

function parseEvent(name: string, raw: string): AiStreamEvent | null {
  const data = JSON.parse(raw) as Record<string, string>
  switch (name) {
    case 'start':
      return { type: 'start', conversationId: data.conversation_id }
    case 'delta':
      return { type: 'delta', text: data.text }
    case 'status':
      return { type: 'status', label: data.label }
    case 'tool':
      return { type: 'tool', name: data.name }
    case 'tool_end':
      return { type: 'tool_end', name: data.name }
    case 'action':
      return { type: 'action', action: data as unknown as AiPendingAction }
    case 'file':
      return { type: 'file', attachment: data as unknown as AiAttachment }
    case 'done':
      return { type: 'done', conversationId: data.conversation_id }
    case 'error':
      return { type: 'error', code: data.code, message: data.message }
    default:
      return null
  }
}

/**
 * 发起一次对话并逐帧产出事件。
 *
 * 不走 apiRequest：那条路径会把响应体当 JSON 一次性读完，SSE 必须流式消费。
 * 代价是要自己处理 401，这里的做法是直接把错误抛给调用方，让用户重发一次即可。
 */
export async function* streamAiChat(
  body: { message: string; conversationId?: string; images?: string[]; fileIds?: string[] },
  signal?: AbortSignal,
): AsyncGenerator<AiStreamEvent> {
  const token = getAccessToken()
  const res = await fetch(`${API_BASE_URL}/ai/chat`, {
    method: 'POST',
    signal,
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({
      message: body.message,
      conversation_id: body.conversationId ?? null,
      images: body.images ?? [],
      file_ids: body.fileIds ?? [],
    }),
  })

  if (!res.ok || !res.body) {
    yield {
      type: 'error',
      code: 'AI_HTTP_ERROR',
      message: res.status === 401 ? '登录已过期，请重新登录' : `请求失败（${res.status}）`,
    }
    return
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let eventName = 'message'

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      // SSE 以空行分隔帧；末尾残缺的一段留在 buffer 里等下一个 chunk
      let boundary = buffer.indexOf('\n\n')
      while (boundary !== -1) {
        const frame = buffer.slice(0, boundary)
        buffer = buffer.slice(boundary + 2)
        boundary = buffer.indexOf('\n\n')

        for (const line of frame.split('\n')) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim()
          } else if (line.startsWith('data:')) {
            try {
              const parsed = parseEvent(eventName, line.slice(5).trim())
              if (parsed) yield parsed
            } catch {
              // 单帧解析失败不该中断整段回答
            }
          }
        }
      }
    }
  } finally {
    reader.cancel().catch(() => undefined)
  }
}
