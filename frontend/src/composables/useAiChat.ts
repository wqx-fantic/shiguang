import { computed, ref } from 'vue'
  import {
  cancelAiAction,
  clearAiConversation,
  confirmAiAction,
  getAiImageUploadUrl,
  getAiStatus,
  getConversation,
  listConversations,
  streamAiChat,
  toolLabel,
  type AiAttachment,
  type AiConversationSummary,
  type AiPendingAction,
} from '../api/ai'
import { compressImage } from '../utils/image'

export interface AiStep {
  id: string
  name: string
  label: string
  state: 'running' | 'done'
}

export interface AiMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  /** 本轮用过的工具，用于在气泡下方显示来源 */
  tools: string[]
  /** 这一轮的过程步骤。只在当次回答时填充，历史消息不恢复。 */
  steps: AiStep[]
  /** 当前阶段说明，例如「正在看附件」 */
  phase: string
  startedAt?: number
  elapsedMs?: number
  traceOpen?: boolean
  action?: AiPendingAction
  /** 用户对写操作的处置结果 */
  actionState?: 'pending' | 'confirmed' | 'cancelled' | 'failed'
  error?: string
  attachments?: AiAttachment[]
}

/** 输入框里待发送的图片草稿（先压缩直传 MinIO，拿到 public_url 再随消息发出） */
export interface AiImageDraft {
  id: string
  fileId?: string
  name: string
  isImage: boolean
  previewUrl: string
  publicUrl?: string
  status: 'uploading' | 'ready' | 'error'
}

/** 后端限制：带图请求最多 4 张（AiChatRequest.images） */
export const MAX_IMAGES = 4

const messages = ref<AiMessage[]>([])
const streaming = ref(false)
const enabled = ref(true)
const statusChecked = ref(false)
const conversationId = ref<string | null>(null)
const activeTool = ref<string | null>(null)

const panelOpen = ref(false)
const historyOpen = ref(false)
const conversations = ref<AiConversationSummary[]>([])
const historyLoading = ref(false)
const pendingImages = ref<AiImageDraft[]>([])

let controller: AbortController | null = null

function uid() {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`
}

export function useAiChat() {
  const canSend = computed(() => enabled.value && !streaming.value)
  const activeToolLabel = computed(() =>
    activeTool.value ? toolLabel(activeTool.value) : '',
  )
  /** 带图时后端切视觉模型且不挂工具，提示用户避免误以为能用 agent 操作 */
  const visionHint = computed(() =>
    pendingImages.value.some((img) => img.status === 'ready')
      ? '图片会先被看懂，这一轮仍然可以查询和记录'
      : '',
  )

  async function ensureStatus() {
    if (statusChecked.value && enabled.value) return
    try {
      enabled.value = (await getAiStatus()).enabled
      statusChecked.value = true
    } catch {
      enabled.value = false
      statusChecked.value = false
    }
  }

  /** 进入助手页时载入状态和最近会话 */
  async function ensureReady() {
    await ensureStatus()
    if (!enabled.value) return
    if (messages.value.length === 0) {
      await loadLatestConversation()
    }
  }

  async function openPanel() {
    panelOpen.value = true
    await ensureReady()
  }

  function closePanel() {
    panelOpen.value = false
    // 关闭即停：避免后台继续烧模型额度
    if (streaming.value) stop()
    historyOpen.value = false
  }

  function togglePanel() {
    if (panelOpen.value) closePanel()
    else void openPanel()
  }

  async function loadConversations() {
    historyLoading.value = true
    try {
      conversations.value = await listConversations()
    } catch {
      // 登录态问题等：保持旧列表
    } finally {
      historyLoading.value = false
    }
  }

  async function loadLatestConversation() {
    try {
      const list = await listConversations()
      conversations.value = list
      const latest = list[0]
      if (latest) await openConversation(latest.id)
    } catch {
      // 无会话或接口失败时保持空状态（显示引导语）
    }
  }

  /** 切换到指定历史会话并恢复气泡 */
  async function openConversation(id: string) {
    try {
      const detail = await getConversation(id)
      conversationId.value = detail.conversation_id
      messages.value = detail.messages.map((m, i) => ({
        id: `${detail.conversation_id}-${i}`,
        role: m.role,
        text: m.content,
        tools: [],
        steps: [],
        phase: '',
        attachments: m.attachments ?? [],
      }))
    } catch {
      // 会话已过期（Redis TTL）：回到空状态
      messages.value = []
      conversationId.value = null
    }
    historyOpen.value = false
  }

  async function startNewConversation() {
    stop()
    messages.value = []
    conversationId.value = null
    pendingImages.value = []
    historyOpen.value = false
    await loadConversations()
  }

  async function removeConversation(id: string) {
    try {
      await clearAiConversation(id)
    } catch {
      return false
    }
    conversations.value = conversations.value.filter((c) => c.id !== id)
    if (conversationId.value === id) {
      messages.value = []
      conversationId.value = null
    }
    return true
  }

  async function send(text: string) {
    const typed = text.trim()
    const ready = pendingImages.value.filter((img) => img.status === 'ready' && img.publicUrl)
    if ((!typed && ready.length === 0) || streaming.value) return
    const content = typed

    const readyImages = ready.filter((img) => img.isImage).map((img) => img.publicUrl as string)
    const fileIds = ready.map((img) => img.fileId).filter((id): id is string => Boolean(id))

    messages.value.push({
      id: uid(),
      role: 'user',
      text: typed,
      tools: [],
      steps: [],
      phase: '',
      attachments: ready.map((img) => ({
        file_id: img.fileId ?? img.id,
        url: img.publicUrl as string,
        filename: img.name,
        content_type: img.isImage ? 'image/*' : 'application/octet-stream',
        kind: img.isImage ? 'image' : 'document',
      })),
    })
    const reply: AiMessage = {
      id: uid(),
      role: 'assistant',
      text: '',
      tools: [],
      steps: [],
      phase: '正在连接',
      startedAt: Date.now(),
      attachments: [],
    }
    messages.value.push(reply)

    // 关键：push 进响应式数组后，数组里存的是原始对象，模板读到的却是 reactive
    // 代理。直接改 reply（原始对象）不会触发渲染，流式文本会攒到整轮结束才
    // 一次性显示。必须改回从数组读到的同一个代理对象，才能逐字渲染。
    // （Vue 对同一 raw target 缓存同一 proxy，这里读回的就是 reply 的代理。）
    const live = messages.value[messages.value.length - 1] as AiMessage

    streaming.value = true
    activeTool.value = null
    controller = new AbortController()
    // 图片随消息发出后清空草稿区
    pendingImages.value = []

    try {
      for await (const event of streamAiChat(
        {
          message: content,
          conversationId: conversationId.value ?? undefined,
          images: readyImages,
          fileIds,
        },
        controller.signal,
      )) {
        switch (event.type) {
          case 'start':
            conversationId.value = event.conversationId
            break
          case 'status':
            live.phase = event.label
            break
          case 'delta':
            live.phase = ''
            live.text += event.text
            break
          case 'tool':
            // 工具之前的文字是开场白，留着会和最终答案重复
            live.text = ''
            live.phase = `正在${toolLabel(event.name)}`
            live.tools.push(event.name)
            live.steps.push({
              id: uid(),
              name: event.name,
              label: toolLabel(event.name),
              state: 'running',
            })
            activeTool.value = event.name
            break
          case 'tool_end': {
            const step = [...live.steps].reverse().find((item) => item.name === event.name && item.state === 'running')
            if (step) step.state = 'done'
            live.phase = '正在整理回答'
            if (activeTool.value === event.name) activeTool.value = null
            break
          }
          case 'action':
            live.action = event.action
            live.actionState = 'pending'
            break
          case 'file':
            live.attachments = [...(live.attachments ?? []), event.attachment]
            break
          case 'error':
            live.error = event.message
            break
          case 'done':
            conversationId.value = event.conversationId
            live.phase = ''
            if (live.startedAt) live.elapsedMs = Date.now() - live.startedAt
            for (const step of live.steps) step.state = 'done'
            break
        }
      }
    } catch (error) {
      if ((error as Error)?.name !== 'AbortError') {
        live.error = '连接中断，请重试'
      }
    } finally {
      streaming.value = false
      activeTool.value = null
      controller = null
      if (!live.text && !live.error && !live.action && !live.attachments?.length) {
        live.error = 'AI 没有返回内容，请重试'
      }
      // 新会话 / 新消息产生后，历史列表的标题与时间需要刷新
      void loadConversations()
    }
  }

  function stop() {
    controller?.abort()
  }

  async function pickImages(files: File[] | FileList) {
    const list = Array.from(files)
    for (const file of list) {
      if (pendingImages.value.length >= MAX_IMAGES) break
      const draft: AiImageDraft = {
        id: uid(),
        name: file.name,
        isImage: file.type.startsWith('image/'),
        previewUrl: file.type.startsWith('image/') ? URL.createObjectURL(file) : '',
        status: 'uploading',
      }
      pendingImages.value.push(draft)
      void uploadImage(draft, file)
    }
  }

  async function uploadImage(draft: AiImageDraft, file: File) {
    try {
      const compressed = await compressImage(file)
      const { file_id, upload_url, public_url, content_type } = await getAiImageUploadUrl({
        filename: compressed.name,
        content_type: compressed.type || 'application/octet-stream',
      })
      const res = await fetch(upload_url, {
        method: 'PUT',
        headers: { 'Content-Type': content_type },
        body: compressed,
      })
      if (!res.ok) throw new Error(`upload ${res.status}`)
      draft.fileId = file_id
      draft.publicUrl = public_url
      draft.status = 'ready'
    } catch {
      draft.status = 'error'
    }
  }

  function removeImage(id: string) {
    const index = pendingImages.value.findIndex((img) => img.id === id)
    if (index === -1) return
    if (pendingImages.value[index].previewUrl) {
      URL.revokeObjectURL(pendingImages.value[index].previewUrl)
    }
    pendingImages.value.splice(index, 1)
  }

  /**
   * 各模块的列表是模块级单例缓存，AI 在后端写完数据后它们不会自己变新。
   * 这里按写入类型主动刷一次，否则用户切回待办页看到的还是旧列表。
   */
  async function refreshAffected(kind: unknown) {
    try {
      if (kind === 'todo') {
        const { useTodos } = await import('./useTodos')
        await useTodos().refresh()
      } else if (kind === 'water') {
        const { useWater } = await import('./useWater')
        await useWater().refresh()
      }
    } catch {
      // 刷新失败不影响写入本身，用户下拉一次即可
    }
  }

  async function confirm(message: AiMessage) {
    if (!message.action || message.actionState !== 'pending') return
    try {
      const result = await confirmAiAction(message.action.token)
      message.actionState = 'confirmed'
      await refreshAffected(result.detail?.kind)
    } catch {
      message.actionState = 'failed'
    }
  }

  async function cancel(message: AiMessage) {
    if (!message.action || message.actionState !== 'pending') return
    try {
      await cancelAiAction(message.action.token)
    } catch {
      // 取消失败无所谓：动作本身有 TTL，过期即失效
    }
    message.actionState = 'cancelled'
  }

  return {
    messages,
    streaming,
    enabled,
    canSend,
    activeToolLabel,
    visionHint,
    panelOpen,
    historyOpen,
    conversations,
    historyLoading,
    pendingImages,
    conversationId,
    ensureStatus,
    ensureReady,
    openPanel,
    closePanel,
    togglePanel,
    loadConversations,
    openConversation,
    startNewConversation,
    removeConversation,
    send,
    stop,
    pickImages,
    removeImage,
    confirm,
    cancel,
  }
}
