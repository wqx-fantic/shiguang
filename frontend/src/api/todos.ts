import { api } from './client'

export interface ApiTodo {
  id: string
  title: string
  done: boolean
  due_date: string
  note: string
  priority: string
  tag: string
  created_at: string
}

export interface ApiTodoCreate {
  title: string
  due_date: string
  note?: string
  priority?: 'high' | 'normal'
  tag?: string
}

export type ApiTodoPatch = Partial<ApiTodoCreate> & { done?: boolean }

export function listTodos(params?: { due?: string; done?: boolean }) {
  const query = new URLSearchParams()
  if (params?.due) query.set('due', params.due)
  if (params?.done !== undefined) query.set('done', String(params.done))
  const qs = query.toString()
  return api.get<ApiTodo[]>(`/todos${qs ? `?${qs}` : ''}`)
}

export function getPendingCount() {
  return api.get<{ pending_count: number }>('/todos/pending-count')
}

export function createTodo(body: ApiTodoCreate) {
  return api.post<ApiTodo>('/todos', body)
}

export function updateTodo(id: string, body: ApiTodoPatch) {
  return api.patch<ApiTodo>(`/todos/${id}`, body)
}

export function removeTodo(id: string) {
  return api.delete(`/todos/${id}`)
}
