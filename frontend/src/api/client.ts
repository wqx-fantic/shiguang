import { API_BASE_URL } from '../config/api'

export class ApiError extends Error {
  status: number
  code?: string
  details?: unknown

  constructor(message: string, status: number, code?: string, details?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

let accessToken: string | null = null

export function setAccessToken(token: string | null) {
  accessToken = token
}

export function getAccessToken() {
  return accessToken
}

/** 并发 401 时只触发一次 refresh（单例 Promise） */
let refreshing: Promise<boolean> | null = null

async function refreshAccessToken(): Promise<boolean> {
  if (!refreshing) {
    refreshing = (async () => {
      try {
        const { loadStoredTokens, refresh, persistTokens } = await import('./auth')
        const stored = loadStoredTokens()
        if (!stored.refresh) return false
        const tokens = await refresh(stored.refresh)
        persistTokens(tokens)
        return true
      } catch {
        return false
      } finally {
        refreshing = null
      }
    })()
  }
  return refreshing
}

async function clearSessionAndRedirect() {
  const { clearStoredTokens } = await import('./auth')
  clearStoredTokens()
  setAccessToken(null)
  if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
    window.location.assign('/login')
  }
}

async function doFetch(path: string, options: RequestInit & { json?: unknown }) {
  const { json, headers, ...rest } = options
  return fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: {
      Accept: 'application/json',
      ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}),
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...headers,
    },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  })
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { json?: unknown } = {},
): Promise<T> {
  const isAuthPath = path.startsWith('/auth/')

  let res = await doFetch(path, options)

  // Access Token 过期：尝试用 Refresh Token 换新后重放一次
  if (res.status === 401 && !isAuthPath) {
    const refreshed = await refreshAccessToken()
    if (refreshed) {
      res = await doFetch(path, options)
    } else {
      await clearSessionAndRedirect()
    }
  }

  if (!res.ok) {
    let payload: { code?: string; message?: string; details?: unknown } = {}
    try {
      payload = await res.json()
    } catch {
      // ignore
    }
    throw new ApiError(
      payload.message ?? res.statusText,
      res.status,
      payload.code,
      payload.details,
    )
  }

  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export const api = {
  get: <T>(path: string) => apiRequest<T>(path),
  post: <T>(path: string, json: unknown) => apiRequest<T>(path, { method: 'POST', json }),
  put: <T>(path: string, json: unknown) => apiRequest<T>(path, { method: 'PUT', json }),
  patch: <T>(path: string, json: unknown) => apiRequest<T>(path, { method: 'PATCH', json }),
  delete: (path: string) => apiRequest<void>(path, { method: 'DELETE' }),
}
