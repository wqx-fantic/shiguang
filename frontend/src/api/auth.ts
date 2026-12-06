import { api, setAccessToken } from './client'
import type { ApiJournalTypeFilter } from './preferences'

export const ACCESS_KEY = 'shiguang.access_token'
export const REFRESH_KEY = 'shiguang.refresh_token'

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface AuthUser {
  id: string
  nickname: string
  avatar_text: string
  phone: string | null
  email: string | null
  mode: string
  last_login_at: string | null
}

export interface AuthResponse {
  user: AuthUser
  tokens: TokenPair
}

export interface MeResponse {
  user: AuthUser
  preferences: {
    bottom_tab_ids: string[]
    journal_type_filters: ApiJournalTypeFilter[]
    water_goal_ml: number
    timezone: string
  }
}

/** 个人资料修改（昵称 / 头像字符 / 修改密码） */
export interface UserUpdatePayload {
  nickname?: string
  avatar_text?: string
  /** 修改密码时必填 */
  current_password?: string
  /** 新密码（≥8 位），与 current_password 成对 */
  new_password?: string
}

export function loadStoredTokens() {
  const access = localStorage.getItem(ACCESS_KEY)
  const refresh = localStorage.getItem(REFRESH_KEY)
  if (access) setAccessToken(access)
  return { access, refresh }
}

export function persistTokens(tokens: TokenPair) {
  localStorage.setItem(ACCESS_KEY, tokens.access_token)
  localStorage.setItem(REFRESH_KEY, tokens.refresh_token)
  setAccessToken(tokens.access_token)
}

export function clearStoredTokens() {
  localStorage.removeItem(ACCESS_KEY)
  localStorage.removeItem(REFRESH_KEY)
  setAccessToken(null)
}

export function login(phone: string, password: string) {
  return api.post<AuthResponse>('/auth/login', { phone, password })
}

export function refresh(refreshToken: string) {
  return api.post<TokenPair>('/auth/refresh', { refresh_token: refreshToken })
}

export function logout(refreshToken: string) {
  return api.post<void>('/auth/logout', { refresh_token: refreshToken })
}

export function fetchMe() {
  return api.get<MeResponse>('/users/me')
}

export function updateProfile(payload: UserUpdatePayload) {
  return api.patch<AuthUser>('/users/me', payload)
}
