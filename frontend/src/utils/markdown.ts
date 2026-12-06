/**
 * 极简 Markdown 渲染，只服务于 AI 回答。
 *
 * 安全前提：模型输出属于不可信内容，所以这里先把整段文本做 HTML 转义，
 * 之后所有变换都在转义后的文本上进行——模型即便吐出 <script> 也只会显示成字面量。
 * 这样就不必引入 marked + dompurify（两者加起来比本文件大两个数量级）。
 */

const ESCAPES: Record<string, string> = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
}

function escapeHtml(text: string) {
  return text.replace(/[&<>"']/g, (ch) => ESCAPES[ch])
}

/** 行内元素：代码 > 加粗 > 斜体 > 链接，顺序不能反，否则会互相吃掉标记 */
function renderInline(text: string) {
  return text
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[\s(])\*([^*\n]+)\*/g, '$1<em>$2</em>')
    // 只放行 http(s)，挡掉 javascript: 之类的伪协议
    .replace(
      /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>',
    )
}

export function renderMarkdown(source: string): string {
  if (!source) return ''

  const escaped = escapeHtml(source)
  const lines = escaped.split('\n')
  const out: string[] = []

  let listType: 'ul' | 'ol' | null = null
  let inCode = false
  let codeLines: string[] = []
  let paragraph: string[] = []

  const closeList = () => {
    if (listType) {
      out.push(`</${listType}>`)
      listType = null
    }
  }

  const closeParagraph = () => {
    if (paragraph.length) {
      out.push(`<p>${renderInline(paragraph.join('<br>'))}</p>`)
      paragraph = []
    }
  }

  const openList = (type: 'ul' | 'ol') => {
    if (listType !== type) {
      closeList()
      out.push(`<${type}>`)
      listType = type
    }
  }

  for (const line of lines) {
    if (/^\s*```/.test(line)) {
      if (inCode) {
        out.push(`<pre><code>${codeLines.join('\n')}</code></pre>`)
        codeLines = []
        inCode = false
      } else {
        closeParagraph()
        closeList()
        inCode = true
      }
      continue
    }
    if (inCode) {
      codeLines.push(line)
      continue
    }

    if (!line.trim()) {
      closeParagraph()
      closeList()
      continue
    }

    const heading = line.match(/^(#{1,4})\s+(.*)$/)
    if (heading) {
      closeParagraph()
      closeList()
      const level = Math.min(heading[1].length + 2, 6)
      out.push(`<h${level}>${renderInline(heading[2])}</h${level}>`)
      continue
    }

    if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) {
      closeParagraph()
      closeList()
      out.push('<hr>')
      continue
    }

    const bullet = line.match(/^\s*[-*+]\s+(.*)$/)
    if (bullet) {
      closeParagraph()
      openList('ul')
      out.push(`<li>${renderInline(bullet[1])}</li>`)
      continue
    }

    const ordered = line.match(/^\s*\d+[.)]\s+(.*)$/)
    if (ordered) {
      closeParagraph()
      openList('ol')
      out.push(`<li>${renderInline(ordered[1])}</li>`)
      continue
    }

    const quote = line.match(/^\s*&gt;\s?(.*)$/)
    if (quote) {
      closeParagraph()
      closeList()
      out.push(`<blockquote>${renderInline(quote[1])}</blockquote>`)
      continue
    }

    closeList()
    paragraph.push(line.trim())
  }

  // 流式输出时代码块可能还没闭合，先按已收到的内容渲染，下一帧会重算
  if (inCode && codeLines.length) {
    out.push(`<pre><code>${codeLines.join('\n')}</code></pre>`)
  }
  closeParagraph()
  closeList()

  return out.join('')
}
