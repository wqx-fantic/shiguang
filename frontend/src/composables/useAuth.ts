import { computed, ref } from 'vue'
import {
  clearStoredTokens,
  fetchMe,
  loadStoredTokens,
  login as loginApi,
  logout as logoutApi,
  persistTokens,
  refresh as refreshApi,
  updateProfile as updateProfileApi,
  type AuthUser,
  type UserUpdatePayload,
} from '../api/auth'
import { setAccessToken } from '../api/client'
import { maybeImportLegacyData } from '../api/legacy'
import { useTabConfig } from './useTabConfig'

const user = ref<AuthUser | null>(null)
const ready = ref(false)
let bootstrapPromise: Promise<boolean> | null = null

/** 登录/会话恢复后：同步服务端偏好 + 一次性迁移本地数据 */
function syncAfterAuth() {
  useTabConfig()
    .refresh()
    .catch((error) => console.error('[auth] sync tab config failed', error))
  return maybeImportLegacyData()
}

export function useAuth() {
  const isLoggedIn = computed(() => Boolean(user.value && user.value.id))

  async function bootstrap(): Promise<boolean> {
    if (bootstrapPromise) return bootstrapPromise
    bootstrapPromise = (async () => {
      const stored = loadStoredTokens()
      if (!stored.access) {
        ready.value = true
        return false
      }
      try {
        const me = await fetchMe()
        user.value = me.user
        void syncAfterAuth()
        return true
      } catch {
        if (stored.refresh) {
          try {
            const tokens = await refreshApi(stored.refresh)
            persistTokens(tokens)
            const me = await fetchMe()
            user.value = me.user
            void syncAfterAuth()
            return true
          } catch {
            clearSession()
            return false
          }
        }
        clearSession()
        return false
      } finally {
        ready.value = true
      }
    })()
    return bootstrapPromise
  }

  async function login(phone: string, password: string) {
    const res = await loginApi(phone.trim(), password)
    persistTokens(res.tokens)
    user.value = res.user
    // 登录即迁移本地数据（await：保证落地首页时数据已就绪）
    await syncAfterAuth()
    return res.user
  }

  async function logout() {
    const refreshToken = localStorage.getItem('shiguang.refresh_token')
    if (refreshToken) {
      try {
        await logoutApi(refreshToken)
      } catch {
        // ignore network errors on logout
      }
    }
    clearSession()
  }

  function clearSession() {
    user.value = null
    clearStoredTokens()
    setAccessToken(null)
  }

  /** 修改个人资料（昵称/头像/密码），成功后同步本地用户状态 */
  async function updateProfile(payload: UserUpdatePayload) {
    const updated = await updateProfileApi(payload)
    user.value = updated
    return updated
  }

  return {
    user,
    ready,
    isLoggedIn,
    bootstrap,
    login,
    logout,
    clearSession,
    updateProfile,
  }
}
