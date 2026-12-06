import { computed, ref } from 'vue'
import { createTodo, listTodos, removeTodo, updateTodo } from '../api/todos'
import { mapTodo, mapTodoCreate } from '../api/mappers'
import type { TodoItem } from '../types'

/** 模块级单例：多个页面共享同一份列表，避免 KeepAlive 下状态分叉 */
const apiTodos = ref<TodoItem[]>([])
const loaded = ref(false)
const loading = ref(false)

export function useTodos() {
  const todos = computed<TodoItem[]>(() => apiTodos.value)
  const pendingCount = computed(() => todos.value.filter((t) => !t.done).length)

  async function refresh() {
    loading.value = true
    try {
      const rows = await listTodos()
      apiTodos.value = rows.map(mapTodo)
      loaded.value = true
    } catch (error) {
      console.error('[todos] refresh failed', error)
    } finally {
      loading.value = false
    }
  }

  async function ensureLoaded() {
    if (loaded.value) return
    await refresh()
  }

  async function add(
    title: string,
    due: string,
    note = '',
    priority: 'high' | 'normal' = 'normal',
    tag = '',
  ) {
    const optimistic: TodoItem = {
      id: `tmp-${Date.now()}`,
      title,
      due,
      note,
      priority,
      tag,
      done: false,
      createdAt: new Date().toISOString(),
    }
    apiTodos.value.unshift(optimistic)
    try {
      const created = await createTodo(mapTodoCreate({ title, due, note, priority, tag }))
      const mapped = mapTodo(created)
      const idx = apiTodos.value.findIndex((t) => t.id === optimistic.id)
      if (idx >= 0) apiTodos.value[idx] = mapped
      else apiTodos.value.unshift(mapped)
    } catch (error) {
      apiTodos.value = apiTodos.value.filter((t) => t.id !== optimistic.id)
      console.error('[todos] create failed', error)
    }
  }

  async function toggle(id: string) {
    const todo = todos.value.find((t) => t.id === id)
    if (!todo) return

    const next = !todo.done
    todo.done = next
    try {
      const updated = await updateTodo(id, { done: next })
      Object.assign(todo, mapTodo(updated))
    } catch (error) {
      todo.done = !next
      console.error('[todos] toggle failed', error)
    }
  }

  async function remove(id: string) {
    const removed = apiTodos.value.find((t) => t.id === id)
    apiTodos.value = apiTodos.value.filter((t) => t.id !== id)
    try {
      await removeTodo(id)
    } catch (error) {
      if (removed) apiTodos.value.unshift(removed)
      console.error('[todos] remove failed', error)
    }
  }

  return {
    todos,
    pendingCount,
    add,
    toggle,
    remove,
    refresh,
    ensureLoaded,
    loading,
  }
}
