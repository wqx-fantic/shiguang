import { ref } from 'vue'

/**
 * 小红书搜索历史词（统一存储，兼容旧分模块 key）。
 */
const HISTORY_LIMIT = 10
const HISTORY_KEY = 'xhs_history'
const LEGACY_KEYS = ['xhs_history_crochet', 'xhs_history_recipe']

export function useSearchHistory(_module?: 'crochet' | 'recipe' | 'all') {
  const history = ref<string[]>(load())

  function load(): string[] {
    try {
      const merged: string[] = []
      const raw = localStorage.getItem(HISTORY_KEY)
      if (raw) {
        const list = JSON.parse(raw) as unknown[]
        merged.push(...list.filter((x): x is string => typeof x === 'string'))
      }
      for (const key of LEGACY_KEYS) {
        const legacy = localStorage.getItem(key)
        if (!legacy) continue
        try {
          const list = JSON.parse(legacy) as unknown[]
          for (const item of list) {
            if (typeof item === 'string' && !merged.includes(item)) merged.push(item)
          }
        } catch {
          // ignore
        }
      }
      return merged.slice(0, HISTORY_LIMIT)
    } catch {
      return []
    }
  }

  function reload() {
    history.value = load()
  }

  function persist() {
    try {
      localStorage.setItem(HISTORY_KEY, JSON.stringify(history.value.slice(0, HISTORY_LIMIT)))
    } catch {
      // storage 不可用时忽略
    }
  }

  function record(word: string) {
    const w = word.trim()
    if (!w) return
    history.value = [w, ...history.value.filter((h) => h !== w)].slice(0, HISTORY_LIMIT)
    persist()
  }

  function clear() {
    history.value = []
    persist()
  }

  return { history, record, clear, reload }
}
