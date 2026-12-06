/** 文本处理工具：HTML 清洗、#话题过滤等 */

/** 判断文本是否包含 HTML 标记（用于详情页选择渲染方式） */
export function looksLikeHtml(text: string): boolean {
  return /<\/?[a-z][\s\S]*?>/i.test(text)
}

/** 移除所有标签，返回纯文本 */
export function stripHtmlTags(html: string): string {
  if (typeof document === 'undefined') {
    return html.replace(/<[^>]*>/g, '')
  }
  const div = document.createElement('div')
  div.innerHTML = html
  return div.innerText || div.textContent || ''
}

/** HTML 转义（纯文本写入富文本时使用） */
export function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

/** 清洗 HTML：移除危险节点/事件属性，仅保留安全标签 */
export function sanitizeHtml(html: string): string {
  if (!html) return ''
  if (typeof document === 'undefined') return html
  const div = document.createElement('div')
  div.innerHTML = html
  div
    .querySelectorAll('script, iframe, object, embed, style, link, meta, form')
    .forEach((n) => n.remove())
  div.querySelectorAll('*').forEach((el) => {
    for (const attr of [...el.attributes]) {
      const name = attr.name.toLowerCase()
      if (
        name.startsWith('on') ||
        name === 'style' ||
        name === 'srcdoc' ||
        (name === 'href' && /^\s*javascript:/i.test(attr.value))
      ) {
        el.removeAttribute(attr.name)
      }
    }
  })
  const ALLOWED = new Set([
    'P', 'BR', 'STRONG', 'B', 'EM', 'I', 'U', 'S', 'STRIKE',
    'UL', 'OL', 'LI', 'BLOCKQUOTE', 'SPAN', 'DIV',
  ])
  div.querySelectorAll('*').forEach((el) => {
    if (!ALLOWED.has(el.tagName)) {
      el.replaceWith(...el.childNodes)
    }
  })
  return div.innerHTML
}

/** 段落化的纯文本 → HTML（把换行转为 <br>，保留空白） */
export function plainToHtml(text: string): string {
  return escapeHtml(text).replace(/\n/g, '<br>')
}

/**
 * 过滤小红书风格的 #话题 文本。
 * 规则：
 * - 去除「#话题名」与「#话题名#」形式的标签；
 * - 话题名允许中文、字母、数字、下划线（连续）；
 * - 清理后合并多余空行，避免整段残留空白。
 */
export function stripHashtags(text: string): string {
  if (!text) return text
  return text
    .replace(/#[\p{L}\p{N}_]+#?/gu, '')
    .replace(/[ \t]*\n[ \t]*/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/^[ \t\n]+|[ \t\n]+$/g, '')
}

/** 从标题/正文提取话题标签（不含 #） */
export function extractHashtags(text: string, limit = 6): string[] {
  if (!text) return []
  const seen = new Set<string>()
  const out: string[] = []
  for (const m of text.matchAll(/#([\p{L}\p{N}_]+)#?/gu)) {
    const tag = m[1]
    if (!tag || seen.has(tag)) continue
    seen.add(tag)
    out.push(tag)
    if (out.length >= limit) break
  }
  return out
}
