<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ActionSheet from './ActionSheet.vue'
import { useAuth } from '../composables/useAuth'
import { ApiError } from '../api/client'
import type { UserUpdatePayload } from '../api/auth'

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'saved'): void
}>()

const props = defineProps<{
  open: boolean
}>()

const { user, updateProfile } = useAuth()

/** 预设头像表情（当前头像模型为单字符/emoji） */
const AVATAR_PRESETS = ['🧶', '🍲', '💧', '📔', '🌸', '🍀', '⭐', '🌙', '☀️', '🐱', '🌿', '🎀', '🧵', '🎨', '🍰', '🪴']

const nickname = ref('')
const avatar = ref('拾')
const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const saving = ref(false)
const error = ref('')
const toast = ref('')

let toastTimer: ReturnType<typeof setTimeout> | null = null

const previewText = computed(() => {
  const v = avatar.value.trim()
  if (v) return v
  const n = nickname.value.trim()
  return n ? [...n][0] : '拾'
})

const canSave = computed(() => {
  if (!nickname.value.trim()) return false
  if (newPassword.value) {
    if (!currentPassword.value || newPassword.value.length < 8) return false
    if (confirmPassword.value !== newPassword.value) return false
  }
  return !saving.value
})

const passwordHint = computed(() => {
  if (!newPassword.value) return ''
  if (newPassword.value.length < 8) return '新密码至少 8 位'
  if (confirmPassword.value && confirmPassword.value !== newPassword.value) return '两次输入的新密码不一致'
  return ''
})

watch(
  () => props.open,
  (isOpen) => {
    if (!isOpen) return
    // 打开时预填当前资料
    nickname.value = user.value?.nickname ?? ''
    avatar.value = user.value?.avatar_text ?? '拾'
    currentPassword.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
    error.value = ''
  },
)

function showToast(message: string) {
  toast.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => (toast.value = ''), 2200)
}

async function submit() {
  if (!canSave.value) return
  saving.value = true
  error.value = ''
  try {
    const payload: UserUpdatePayload = {
      nickname: nickname.value.trim(),
      avatar_text: avatar.value.trim() || previewText.value,
    }
    if (newPassword.value) {
      payload.current_password = currentPassword.value
      payload.new_password = newPassword.value
    }
    await updateProfile(payload)
    showToast('资料已更新 ✓')
    emit('saved')
    setTimeout(() => emit('update:open', false), 500)
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : '保存失败，请稍后重试'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <ActionSheet
    :open="open"
    title="个人资料"
    fixed-height
    @update:open="emit('update:open', $event)"
  >
    <form class="profile-edit space-y-4" @submit.prevent="submit">
      <!-- 头像 -->
      <section class="form-section">
        <p class="form-label">头像</p>
        <div class="flex items-center gap-4">
          <div
            class="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-primary-container text-2xl font-bold text-primary"
          >
            {{ previewText }}
          </div>
          <input
            v-model="avatar"
            class="form-input flex-1"
            maxlength="8"
            placeholder="输入一个字或表情"
          />
        </div>
        <div class="avatar-grid">
          <button
            v-for="emoji in AVATAR_PRESETS"
            :key="emoji"
            type="button"
            class="avatar-cell"
            :class="{ 'avatar-cell--on': avatar === emoji }"
            @click="avatar = emoji"
          >
            {{ emoji }}
          </button>
        </div>
      </section>

      <!-- 昵称 -->
      <section class="form-section">
        <label class="form-label" for="profile-nickname">昵称</label>
        <input
          id="profile-nickname"
          v-model="nickname"
          class="form-input"
          maxlength="64"
          placeholder="给自己起个名字"
        />
        <p class="form-note">手机号 {{ user?.phone ?? '' }} 为登录账号，暂不支持修改</p>
      </section>

      <!-- 修改密码 -->
      <section class="form-section">
        <p class="form-label">修改密码（可选）</p>
        <div class="space-y-3">
          <input
            v-model="currentPassword"
            type="password"
            autocomplete="current-password"
            class="form-input"
            placeholder="当前密码"
          />
          <input
            v-model="newPassword"
            type="password"
            autocomplete="new-password"
            class="form-input"
            placeholder="新密码（至少 8 位）"
          />
          <input
            v-model="confirmPassword"
            type="password"
            autocomplete="new-password"
            class="form-input"
            placeholder="确认新密码"
          />
          <p v-if="passwordHint" class="text-xs text-error">{{ passwordHint }}</p>
        </div>
      </section>

      <p v-if="error" class="rounded-xl bg-error-container/20 px-3 py-2.5 text-xs text-error">
        {{ error }}
      </p>

      <button type="submit" class="save-btn" :disabled="!canSave">
        {{ saving ? '保存中…' : '保存修改' }}
      </button>
    </form>

    <!-- toast -->
    <Transition name="pf-toast">
      <div
        v-if="toast"
        class="pf-toast fixed left-1/2 top-[12%] z-[130] -translate-x-1/2 rounded-full bg-inverse-surface px-4 py-2 text-sm text-on-inverse-surface shadow-lift"
      >
        {{ toast }}
      </div>
    </Transition>
  </ActionSheet>
</template>

<style scoped>
.profile-edit {
  max-height: 100%;
  overflow-y: auto;
  padding-right: 2px;
}

.form-section {
  border-radius: 14px;
  background: var(--color-surface-container-low);
  padding: 14px;
}

.form-label {
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-on-surface-variant);
}

.form-note {
  margin-top: 8px;
  font-size: 11px;
  color: var(--color-outline);
}

.form-input {
  width: 100%;
  border-radius: 12px;
  border: 1px solid var(--color-surface-container-highest);
  background: var(--color-surface);
  padding: 12px 14px;
  font-size: 14px;
  outline: none;
}

.form-input:focus {
  border-color: var(--color-primary);
}

.avatar-grid {
  margin-top: 12px;
  display: grid;
  grid-template-columns: repeat(8, 1fr);
  gap: 6px;
}

.avatar-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  aspect-ratio: 1;
  border-radius: 12px;
  font-size: 20px;
  background: var(--color-surface);
  border: 1.5px solid transparent;
  transition:
    border-color 0.15s ease,
    background 0.15s ease;
}

.avatar-cell--on {
  border-color: var(--color-primary);
  background: var(--color-primary-container);
}

.save-btn {
  width: 100%;
  border-radius: 14px;
  background: var(--color-primary);
  padding: 13px 16px;
  font-size: 15px;
  font-weight: 600;
  color: var(--color-on-primary);
  transition:
    opacity 0.2s ease,
    transform 0.15s ease;
}

.save-btn:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

.save-btn:not(:disabled):active {
  transform: scale(0.99);
}

.pf-toast-enter-active,
.pf-toast-leave-active {
  transition:
    opacity 0.25s ease,
    transform 0.25s cubic-bezier(0.32, 0.72, 0, 1);
}

.pf-toast-enter-from,
.pf-toast-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(-8px);
}

@media (prefers-reduced-motion: reduce) {
  .pf-toast-enter-active,
  .pf-toast-leave-active {
    transition: none;
  }
}
</style>
