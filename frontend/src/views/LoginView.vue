<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { isAppEntryPath } from '../config/tabs'
import { useAuth } from '../composables/useAuth'

const DEMO_PHONE = '13800000000'

const router = useRouter()
const route = useRoute()
const { login } = useAuth()

/** otp | pwd — 验证码仅 UI，登录 API 仅密码 */
const loginMode = ref<'otp' | 'pwd'>('pwd')
const phone = ref('')
const password = ref('')
const otpCode = ref('')
const showPassword = ref(false)
const agreed = ref(true)
const loading = ref(false)
const error = ref('')

const canSubmitPassword = computed(
  () =>
    loginMode.value === 'pwd' &&
    agreed.value &&
    /^1\d{10}$/.test(phone.value.trim()) &&
    password.value.length > 0,
)

const phoneDisplay = computed(() => {
  const p = phone.value
  if (p.length !== 11) return p
  return `${p.slice(0, 3)} ${p.slice(3, 7)} ${p.slice(7)}`
})

function formatPhoneInput(e: Event) {
  const input = e.target as HTMLInputElement
  phone.value = input.value.replace(/\D/g, '').slice(0, 11)
}

function clearPhone() {
  phone.value = ''
}

function fillDemoAccount() {
  // 仅填充手机号；密码见 README / deploy，不写死进源码
  phone.value = DEMO_PHONE
  agreed.value = true
  error.value = ''
}

async function onSubmit() {
  if (loginMode.value === 'otp') {
    error.value = '验证码登录暂未开通，请使用账号密码登录'
    return
  }
  if (!agreed.value) {
    error.value = '请先勾选并同意《服务协议》与《隐私保护条款》'
    return
  }
  if (!/^1\d{10}$/.test(phone.value.trim()) || !password.value.length || loading.value) return
  loading.value = true
  error.value = ''
  try {
    await login(phone.value.trim(), password.value)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    const next =
      !redirect || redirect === '/login' || isAppEntryPath(redirect) ? '/' : redirect
    await router.replace(next)
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : '登录失败，请稍后重试'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-host">
    <div class="login-frame">
      <div class="login-scroll">
        <!-- Brand -->
        <header class="relative mb-7 mt-2 flex flex-col items-center text-center">
          <div
            class="pointer-events-none absolute -top-10 -z-10 h-44 w-44 rounded-full bg-secondary-container/40 blur-3xl"
            aria-hidden="true"
          />
          <div
            class="relative mb-4 flex h-16 w-16 items-center justify-center rounded-[22px] bg-gradient-to-b from-surface-container-lowest to-surface-container-low shadow-sm"
          >
            <div
              class="flex h-12 w-12 items-center justify-center rounded-[16px] bg-primary shadow-md"
            >
              <span
                class="material-symbols-outlined filled-icon text-[28px] text-on-primary"
              >hourglass_top</span>
            </div>
            <div
              class="absolute -bottom-1 -right-1 flex h-5 w-5 items-center justify-center rounded-full bg-secondary-container shadow-sm"
            >
              <span
                class="material-symbols-outlined filled-icon text-[12px] text-on-secondary-container"
              >spa</span>
            </div>
          </div>
          <h1
            class="font-display text-[30px] font-semibold leading-[38px] tracking-[-0.3px] text-on-surface"
          >
            拾光
            <span class="ml-1 font-sans text-[15px] font-normal tracking-normal text-[var(--text-muted)]"
            >Keeptime</span>
          </h1>
          <p class="mt-1 font-display text-xl font-medium italic leading-7 text-on-surface-variant/80">
            “记录光阴流淌的细微痕迹”
          </p>
        </header>

        <!-- Login plate -->
        <section
          class="relative rounded-[24px] bg-white p-5 shadow-[0_8px_30px_rgba(28,29,27,0.06)]"
        >
          <!-- Segmented tabs -->
          <div
            class="relative mb-6 flex h-11 w-full items-center rounded-full bg-surface-container p-1"
          >
            <div
              class="pointer-events-none absolute bottom-1 top-1 w-[calc(50%-4px)] rounded-full bg-white shadow-[0_2px_8px_rgba(0,0,0,0.06)] transition-all duration-300 ease-out"
              :style="{ left: loginMode === 'otp' ? '4px' : 'calc(50%)' }"
            />
            <button
              type="button"
              class="relative z-10 flex h-full flex-1 items-center justify-center text-[13px] font-semibold tracking-[0.1px] transition-colors duration-200"
              :class="loginMode === 'otp' ? 'text-primary' : 'text-[var(--text-muted)]'"
              @click="loginMode = 'otp'; error = ''"
            >
              验证码登录
            </button>
            <button
              type="button"
              class="relative z-10 flex h-full flex-1 items-center justify-center text-[13px] font-semibold tracking-[0.1px] transition-colors duration-200"
              :class="loginMode === 'pwd' ? 'text-primary' : 'text-[var(--text-muted)]'"
              @click="loginMode = 'pwd'; error = ''"
            >
              账号密码登录
            </button>
          </div>

          <!-- OTP form (UI only) -->
          <div v-show="loginMode === 'otp'" class="flex flex-col gap-4">
            <div
              class="flex h-12 items-center gap-2 rounded-xl bg-surface-container-low px-3.5 transition-colors focus-within:bg-surface-container"
            >
              <div class="flex items-center gap-1 opacity-60">
                <span class="text-[13px] font-semibold text-on-surface">+86</span>
                <span class="material-symbols-outlined text-[16px] text-[var(--text-muted)]"
                >expand_more</span>
              </div>
              <div class="mx-1 h-4 w-px bg-outline-variant/50" />
              <input
                :value="phone"
                type="tel"
                inputmode="numeric"
                maxlength="11"
                placeholder="请输入手机号码"
                class="flex-1 bg-transparent text-[15px] tracking-wide text-on-surface placeholder:text-[var(--text-muted)]/60 focus:outline-none"
                @input="formatPhoneInput"
              />
              <button
                v-if="phone"
                type="button"
                class="flex h-6 w-6 items-center justify-center rounded-full bg-surface-variant text-[var(--text-muted)] active:scale-90"
                aria-label="清空手机号"
                @click="clearPhone"
              >
                <span class="material-symbols-outlined text-[14px]">close</span>
              </button>
            </div>
            <div
              class="flex h-12 items-center gap-2 rounded-xl bg-surface-container-low px-3.5 transition-colors focus-within:bg-surface-container"
            >
              <span class="material-symbols-outlined text-[18px] text-[var(--text-muted)]"
              >verified_user</span>
              <input
                v-model="otpCode"
                type="text"
                inputmode="numeric"
                maxlength="6"
                placeholder="6 位验证码"
                class="flex-1 bg-transparent text-[15px] tracking-widest text-on-surface placeholder:text-[var(--text-muted)]/60 focus:outline-none"
              />
              <button
                type="button"
                disabled
                class="rounded-full bg-secondary-container px-2.5 py-1 text-[12px] font-medium text-on-secondary-container opacity-50"
              >
                获取验证码
              </button>
            </div>
            <p class="text-[12px] leading-4 text-[var(--text-muted)]">验证码登录暂未开通，请切换至账号密码登录。</p>
          </div>

          <!-- Password form -->
          <form
            v-show="loginMode === 'pwd'"
            class="flex flex-col gap-4"
            @submit.prevent="onSubmit"
          >
            <div
              class="flex h-12 items-center gap-2 rounded-xl bg-surface-container-low px-3.5 transition-colors focus-within:bg-surface-container"
            >
              <span class="material-symbols-outlined text-[18px] text-[var(--text-muted)]"
              >account_circle</span>
              <input
                :value="phone"
                type="tel"
                inputmode="numeric"
                autocomplete="tel"
                maxlength="11"
                placeholder="手机号 / Keeptime ID / 邮箱"
                class="flex-1 bg-transparent text-[15px] text-on-surface placeholder:text-[var(--text-muted)]/60 focus:outline-none"
                @input="formatPhoneInput"
              />
              <button
                v-if="phone"
                type="button"
                class="flex h-6 w-6 items-center justify-center rounded-full bg-surface-variant text-[var(--text-muted)] active:scale-90"
                aria-label="清空账号"
                @click="clearPhone"
              >
                <span class="material-symbols-outlined text-[14px]">close</span>
              </button>
            </div>
            <div
              class="flex h-12 items-center gap-2 rounded-xl bg-surface-container-low px-3.5 transition-colors focus-within:bg-surface-container"
            >
              <span class="material-symbols-outlined text-[18px] text-[var(--text-muted)]">lock</span>
              <input
                v-model="password"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="current-password"
                placeholder="请输入账户密码"
                class="flex-1 bg-transparent text-[15px] text-on-surface placeholder:text-[var(--text-muted)]/60 focus:outline-none"
              />
              <button
                type="button"
                class="flex h-6 w-6 items-center justify-center rounded-full text-[var(--text-muted)] active:scale-90"
                :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                @click="showPassword = !showPassword"
              >
                <span class="material-symbols-outlined text-[18px]">{{
                  showPassword ? 'visibility_off' : 'visibility'
                }}</span>
              </button>
            </div>
          </form>

          <!-- Consent -->
          <div class="mt-5 flex items-start gap-2.5">
            <button
              type="button"
              class="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full shadow-sm transition-all"
              :class="agreed ? 'bg-primary' : 'bg-surface-variant'"
              :aria-pressed="agreed"
              aria-label="同意协议"
              @click="agreed = !agreed"
            >
              <span
                class="material-symbols-outlined text-[12px] font-bold text-on-primary transition-opacity"
                :class="agreed ? 'opacity-100' : 'opacity-0'"
              >check</span>
            </button>
            <p class="text-[12px] font-medium leading-relaxed text-[var(--text-muted)]">
              已阅读并同意
              <span class="text-primary">《服务协议》</span>
              与
              <span class="text-primary">《隐私保护条款》</span>
              ，未注册手机号将自动创建账号。
            </p>
          </div>

          <p
            v-if="error"
            class="mt-4 flex items-center gap-1.5 rounded-xl bg-error-container/40 px-3 py-2.5 text-[13px] text-error"
            role="alert"
          >
            <span class="material-symbols-outlined text-[18px]">error</span>
            {{ error }}
          </p>

          <button
            type="button"
            class="press-spring mt-5 flex h-12 w-full items-center justify-center gap-2 rounded-xl text-[13px] font-semibold tracking-[0.1px] text-on-primary shadow-[0_4px_14px_rgba(67,94,75,0.22)] transition-all duration-200"
            :class="
              loginMode === 'otp' || !canSubmitPassword || loading
                ? 'cursor-not-allowed bg-[#435e4b]/55'
                : 'bg-[#435e4b]'
            "
            :disabled="loginMode === 'otp' || !canSubmitPassword || loading"
            @click="onSubmit"
          >
            <template v-if="loading">
              <span
                class="h-[18px] w-[18px] animate-spin rounded-full border-2 border-white/35 border-t-white"
                aria-hidden="true"
              />
              <span>登录中…</span>
            </template>
            <template v-else>
              <span class="material-symbols-outlined text-[18px]">lock_open</span>
              <span>{{ loginMode === 'otp' ? '验证码暂未开通' : '登录 / 快捷注册' }}</span>
            </template>
          </button>
        </section>

        <!-- Social placeholders -->
        <div class="mt-8 flex flex-col items-center">
          <div class="mb-5 flex w-full items-center gap-3">
            <div class="h-px flex-1 bg-surface-container-highest" />
            <span
              class="text-[10px] font-semibold uppercase tracking-[0.3px] text-[var(--text-muted)]/70"
            >其他方式快捷登录</span>
            <div class="h-px flex-1 bg-surface-container-highest" />
          </div>
          <div class="flex w-full gap-3">
            <button
              type="button"
              disabled
              class="flex h-11 flex-1 cursor-not-allowed items-center justify-center gap-2 rounded-full bg-white opacity-60 shadow-sm"
              aria-label="Apple 登录（暂未开通）"
            >
              <svg class="h-4 w-4 fill-current" viewBox="0 0 170 170" aria-hidden="true">
                <path
                  d="M150.37 130.25c-2.45 5.66-5.35 10.87-8.71 15.66-4.58 6.53-8.33 11.05-11.22 13.56-4.48 4.12-9.28 6.23-14.42 6.35-3.69 0-8.14-1.05-13.32-3.18-5.19-2.12-9.97-3.17-14.34-3.17-4.58 0-9.49 1.05-14.75 3.17-5.26 2.13-9.5 3.24-12.74 3.35-4.35.13-9.16-1.9-14.42-6.08-3.7-3.04-7.7-7.74-12-14.1-6.19-9.14-11.01-19.65-14.46-31.54-3.46-11.89-5.19-23.01-5.19-33.37 0-14.36 3.69-26.04 11.07-35.04 7.39-9 16.64-13.58 27.77-13.73 4.8 0 10.11 1.25 15.93 3.75 5.82 2.5 9.73 3.84 11.75 4.02 1.62-.18 5.66-1.57 12.11-4.17 6.45-2.6 11.95-3.76 16.51-3.48 12.63.63 22.84 5.34 30.63 14.13-11.02 6.64-16.38 15.82-16.08 27.53.3 9.47 4.03 17.47 11.2 24.01 4.58 4.12 9.87 7.08 15.87 8.88-2.39 7.18-5.19 14.13-8.4 20.84zM119.22 33.64c0-7.39 2.67-14.34 8.01-20.85 5.34-6.51 11.89-10.77 19.65-12.79.11 1.09.16 2.07.16 2.94 0 7.39-2.83 14.5-8.49 21.33-5.66 6.83-12.39 10.99-20.19 12.49-.22-.98-.33-2.02-.33-3.12z"
                />
              </svg>
              <span class="text-[13px] font-semibold">Apple 登录</span>
            </button>
            <button
              type="button"
              disabled
              class="flex h-11 flex-1 cursor-not-allowed items-center justify-center gap-2 rounded-full bg-white opacity-60 shadow-sm"
              aria-label="微信登录（暂未开通）"
            >
              <span class="material-symbols-outlined text-[20px] text-[#07C160]">chat</span>
              <span class="text-[13px] font-semibold text-on-surface">微信一键登录</span>
            </button>
          </div>
        </div>

        <!-- Demo autofill -->
        <div
          class="mt-7 flex w-full items-center justify-between rounded-2xl bg-[var(--warm-tint)] p-3.5"
        >
          <div class="flex min-w-0 items-center gap-2.5">
            <div
              class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-secondary-container/70"
            >
              <span class="material-symbols-outlined text-[16px] text-secondary">info</span>
            </div>
            <div class="flex min-w-0 flex-col">
              <span class="text-[10px] font-semibold tracking-[0.3px] text-[var(--text-muted)]"
              >拾光测试预览账号</span>
              <span class="truncate text-[13px] font-semibold text-primary">{{
                phoneDisplay || '188 7072 8219'
              }}</span>
            </div>
          </div>
          <button
            type="button"
            class="press-spring shrink-0 rounded-full bg-white px-3 py-1 text-[12px] font-medium text-secondary shadow-sm"
            @click="fillDemoAccount"
          >
            自动填充
          </button>
        </div>

        <div
          class="mt-4 flex w-full items-start gap-3 rounded-2xl bg-surface-container-low/60 p-3.5"
        >
          <span class="material-symbols-outlined mt-0.5 text-[18px] text-secondary">verified</span>
          <div class="flex flex-col gap-0.5">
            <span class="text-[10px] font-semibold tracking-[0.3px] text-on-surface-variant"
            >iOS 27 Liquid Spec</span>
            <p class="text-[10px] leading-relaxed text-[var(--text-muted)]">
              全端采用 28px/190% 饱和度高折射率漫透光玻璃，触控反馈采调临界阻尼弹簧微动。
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-host {
  min-height: 100dvh;
  display: flex;
  justify-content: center;
  background: #cdd4c5;
}

.login-frame {
  width: 100%;
  max-width: 640px;
  min-height: 100dvh;
  background: var(--color-background, #f5f5f7);
  overflow: hidden;
}

.login-scroll {
  min-height: 100dvh;
  padding: calc(env(safe-area-inset-top, 0px) + 24px) 16px
    calc(env(safe-area-inset-bottom, 0px) + 32px);
  display: flex;
  flex-direction: column;
}

@media (min-width: 600px) {
  .login-host {
    padding: 16px 0;
  }

  .login-frame {
    min-height: calc(100dvh - 32px);
    border-radius: 28px;
    box-shadow:
      0 0 0 1px rgba(0, 0, 0, 0.04),
      0 30px 90px rgba(0, 0, 0, 0.22);
  }
}
</style>
