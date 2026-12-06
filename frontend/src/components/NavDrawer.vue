<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import type { TabId } from '../types'
import { useTabConfig } from '../composables/useTabConfig'
import { useAuth } from '../composables/useAuth'

defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'open-module', tabId: TabId): void
  (e: 'open-tab-config'): void
  (e: 'open-profile'): void
}>()

const router = useRouter()
const { overflowTabs } = useTabConfig()
const { user, isLoggedIn, logout } = useAuth()

const accountSubtitle = computed(() => {
  if (!isLoggedIn.value) return '未登录'
  const phone = user.value?.phone
  if (phone) return phone.replace(/(\d{3})\d{4}(\d{4})/, '$1****$2')
  return '已登录'
})

const avatarText = computed(() => user.value?.avatar_text ?? '拾')

async function onLogout() {
  await logout()
  emit('close')
  router.replace('/login')
}

const settingsItems = [{ icon: 'tune', label: '底部菜单配置', action: 'tab-config' as const }]

function openModule(tabId: TabId) {
  emit('open-module', tabId)
  emit('close')
}

function onSetting(action: (typeof settingsItems)[number]['action']) {
  if (action === 'tab-config') {
    emit('close')
    emit('open-tab-config')
  }
}

function openProfile() {
  emit('close')
  emit('open-profile')
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="open"
        class="fixed inset-0 z-[95] bg-inverse-surface/40 backdrop-blur-sm"
        @click="emit('close')"
      ></div>
    </Transition>
    <Transition name="slide">
      <aside
        v-if="open"
        class="nav-drawer fixed inset-y-0 z-[100] flex w-72 flex-col rounded-r-2xl bg-surface p-4 shadow-xl"
        style="
          left: max(0px, calc(50% - 320px));
          padding-top: calc(1rem + env(safe-area-inset-top, 0px));
          padding-bottom: calc(1rem + env(safe-area-inset-bottom, 0px));
        "
      >
        <button
          type="button"
          class="mb-5 flex w-full items-center gap-4 border-b border-surface-variant p-2 pb-5 text-left transition-colors hover:bg-surface-container-high active:opacity-80"
          :aria-label="isLoggedIn ? '编辑个人资料' : '登录'"
          @click="isLoggedIn ? openProfile() : onLogout()"
        >
          <div
            class="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-primary-container text-lg font-bold text-primary"
          >
            {{ avatarText }}
          </div>
          <div class="min-w-0 flex-1">
            <p class="font-display text-lg font-black leading-tight text-primary">
              {{ isLoggedIn ? user?.nickname ?? '我的账号' : '我的账号' }}
            </p>
            <p class="text-xs text-on-surface-variant">{{ accountSubtitle }}</p>
          </div>
          <span
            v-if="isLoggedIn"
            class="material-symbols-outlined shrink-0 text-[18px] text-faint"
          >edit</span>
        </button>

        <!-- 未在底部菜单的模块入口（始终展示该区域） -->
        <nav class="mb-4 space-y-2">
          <div class="flex items-center justify-between px-3">
            <p class="text-xs font-semibold uppercase tracking-wider text-on-surface-variant">
              菜单入口
            </p>
            <span
              v-if="overflowTabs.length"
              class="rounded-full bg-primary-container px-2 py-0.5 text-[10px] font-semibold text-on-primary-container"
            >
              {{ overflowTabs.length }}
            </span>
          </div>

          <ul v-if="overflowTabs.length" class="space-y-1.5">
            <li v-for="tab in overflowTabs" :key="tab.id">
              <button
                type="button"
                class="module-entry group flex w-full items-center gap-3 rounded-xl border border-transparent bg-surface-container-low p-3 text-left transition-all hover:border-primary/20 hover:bg-surface-container-high active:scale-[0.99]"
                @click="openModule(tab.id)"
              >
                <span
                  class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary-container/70 text-primary transition-colors group-hover:bg-primary-container"
                >
                  <span class="material-symbols-outlined text-[20px]">{{ tab.icon }}</span>
                </span>
                <span class="min-w-0 flex-1">
                  <span class="block text-sm font-semibold text-on-surface">{{ tab.label }}</span>
                  <span class="block text-[11px] text-on-surface-variant">打开{{ tab.label }}</span>
                </span>
                <span
                  class="material-symbols-outlined shrink-0 text-[20px] text-faint transition-transform group-hover:translate-x-0.5 group-hover:text-primary"
                >chevron_right</span>
              </button>
            </li>
          </ul>

          <div
            v-else
            class="mx-1 rounded-xl border border-dashed border-outline-variant/40 bg-surface-container-low/50 px-4 py-5 text-center"
          >
            <span class="material-symbols-outlined mb-2 block text-[22px] text-outline-variant"
              >dock_to_bottom</span
            >
            <p class="text-xs leading-relaxed text-on-surface-variant">
              所有模块都在底部菜单中<br />可在「底部菜单配置」里移出模块
            </p>
          </div>
        </nav>

        <div class="my-2 border-t border-outline-variant/30"></div>

        <nav class="flex-1 space-y-1">
          <p class="px-3 pb-2 text-xs font-semibold uppercase tracking-wider text-on-surface-variant">
            系统
          </p>
          <button
            v-for="item in settingsItems"
            :key="item.label"
            type="button"
            class="flex w-full items-center gap-3 rounded-xl p-3 text-left text-sm text-on-surface-variant transition-colors hover:bg-surface-container-high active:opacity-80"
            @click="onSetting(item.action)"
          >
            <span class="material-symbols-outlined">{{ item.icon }}</span>
            {{ item.label }}
          </button>
        </nav>

        <div class="mt-auto space-y-2 border-t border-outline-variant/30 px-2 pb-2 pt-4">
          <button
            v-if="isLoggedIn"
            type="button"
            class="flex w-full items-center gap-3 rounded-xl p-3 text-left text-sm text-error transition-colors hover:bg-error-container/20 active:opacity-80"
            @click="onLogout"
          >
            <span class="material-symbols-outlined">logout</span>
            退出登录
          </button>
          <p class="text-xs text-on-surface-variant">
            底栏还可以在「底部菜单配置」里增减
          </p>
          <span class="text-xs text-outline-variant">版本 0.2.0</span>
        </div>
      </aside>
    </Transition>
  </Teleport>
</template>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.25s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.slide-enter-active,
.slide-leave-active {
  transition: transform 0.32s cubic-bezier(0.32, 0.72, 0, 1);
}

.slide-enter-from,
.slide-leave-to {
  transform: translateX(-100%);
}

.module-entry {
  position: relative;
}

.module-entry::before {
  content: '';
  position: absolute;
  left: 18px;
  top: 50%;
  width: 0;
  height: 2px;
  border-radius: 999px;
  background: var(--color-primary-container);
  opacity: 0;
  transition: width 0.28s ease, opacity 0.28s ease;
  transform: translateY(-50%);
  pointer-events: none;
}
</style>
