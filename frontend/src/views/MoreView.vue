<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import TabConfigSheet from '../components/TabConfigSheet.vue'
import ProfileEditSheet from '../components/ProfileEditSheet.vue'
import { buildTabBarItems } from '../config/tabs'
import { useTabConfig } from '../composables/useTabConfig'
import { useAuth } from '../composables/useAuth'
import { usePageRefresh } from '../composables/usePageRefresh'
import { listCollections } from '../api/collections'
import { getHomeSummary } from '../api/home'
import { listTodos } from '../api/todos'

defineOptions({ name: 'MoreView' })

const HAPTIC_KEY = 'shiguang.pref.haptic'
const GLASS_KEY = 'shiguang.pref.glass'
const APP_VERSION = '0.2.0'

const router = useRouter()
const { bottomTabs } = useTabConfig()
const { user, isLoggedIn, logout } = useAuth()

const tabConfigOpen = ref(false)
const profileOpen = ref(false)
const hapticOn = ref(true)
const glassOn = ref(true)

const recipeCount = ref(0)
const todoPending = ref(0)
const todoDoneToday = ref(0)
const todoTotalToday = ref(0)
const nextTodoTitle = ref('')
const recipeHint = ref('打开你的私房灵感')
const recipeCover = ref<string | null>(null)
const journalCoverA = ref<string | null>(null)
const journalCoverB = ref<string | null>(null)
const collectionImageCount = ref(0)

onMounted(() => {
  hapticOn.value = localStorage.getItem(HAPTIC_KEY) !== '0'
  glassOn.value = localStorage.getItem(GLASS_KEY) !== '0'
  document.documentElement.dataset.glass = glassOn.value ? 'on' : 'off'
  void loadStats()
})

usePageRefresh(loadStats)

watch(hapticOn, (v) => localStorage.setItem(HAPTIC_KEY, v ? '1' : '0'))
watch(glassOn, (v) => {
  localStorage.setItem(GLASS_KEY, v ? '1' : '0')
  document.documentElement.dataset.glass = v ? 'on' : 'off'
})

async function loadStats() {
  try {
    const [collections, summary, todos] = await Promise.all([
      listCollections({ limit: 40 }),
      getHomeSummary(),
      listTodos(),
    ])
    const recipes = collections.items.filter((c) => c.kind === 'recipe')
    recipeCount.value = recipes.length
    const withCover = recipes.find((r) => r.cover_url)
    recipeCover.value = withCover?.cover_url ?? null
    recipeHint.value = withCover?.name
      ? `本周寻味：${withCover.name}`
      : recipes[0]?.name
        ? `最近：${recipes[0].name}`
        : '打开你的私房灵感'

    const covers = collections.items
      .map((c) => c.cover_url)
      .filter((u): u is string => Boolean(u))
    journalCoverA.value = covers[0] ?? null
    journalCoverB.value = covers[1] ?? null
    collectionImageCount.value = collections.items.reduce(
      (n, c) => n + (c.images?.length || (c.cover_url ? 1 : 0)),
      0,
    )

    todoPending.value = summary.todos.pending_count
    nextTodoTitle.value = summary.todos.today_items[0]?.title ?? ''

    const today = summary.date
    const todayTodos = todos.filter((t) => t.due_date === today)
    todoTotalToday.value = todayTodos.length
    todoDoneToday.value = todayTodos.filter((t) => t.done).length
  } catch (error) {
    console.error('[more] load stats failed', error)
  }
}

const accountSubtitle = computed(() => {
  if (!isLoggedIn.value) return '点此登录拾光账号'
  const phone = user.value?.phone
  if (phone) return phone.replace(/(\d{3})\d{4}(\d{4})/, '$1****$2')
  return '本地私有数据已就绪'
})

const avatarText = computed(() => user.value?.avatar_text ?? '拾')
const displayName = computed(() =>
  isLoggedIn.value ? (user.value?.nickname ?? '我的账号') : '我的账号',
)

const tabPreview = computed(() => buildTabBarItems(bottomTabs.value))

const todoPercent = computed(() => {
  if (!todoTotalToday.value) return 0
  return Math.round((todoDoneToday.value / todoTotalToday.value) * 100)
})

const todoRing = computed(() => {
  const c = 56.5
  const p = todoPercent.value / 100
  return { dash: c, offset: c * (1 - p) }
})

async function onLogout() {
  await logout()
  router.replace('/login')
}

function openProfile() {
  if (isLoggedIn.value) {
    profileOpen.value = true
    return
  }
  router.push('/login')
}

function go(path: string) {
  router.push(path)
}
</script>

<template>
  <div class="mx-auto max-w-3xl space-y-4 px-4 pb-12 pt-4">
    <!-- 1. 用户私享身份岛 -->
    <section
      class="relative overflow-hidden rounded-[26px] bg-white/75 p-4 shadow-[0_8px_32px_rgba(44,70,53,0.06)] backdrop-blur-[30px] saturate-[190%]"
    >
      <div class="flex items-center gap-4">
        <button
          type="button"
          class="relative shrink-0"
          :aria-label="isLoggedIn ? '编辑个人资料' : '登录'"
          @click="openProfile"
        >
          <div
            class="flex h-16 w-16 items-center justify-center overflow-hidden rounded-full bg-surface-container text-2xl font-bold text-primary shadow-sm"
          >
            {{ avatarText }}
          </div>
          <div
            class="absolute -bottom-1 -right-1 flex items-center gap-0.5 rounded-full bg-primary px-1.5 py-0.5 text-[10px] font-semibold text-on-primary shadow-sm"
          >
            <span
              class="h-1.5 w-1.5 rounded-full"
              :class="isLoggedIn ? 'animate-pulse bg-secondary-container' : 'bg-outline-variant'"
            ></span>
            <span>{{ isLoggedIn ? '私有' : '访客' }}</span>
          </div>
        </button>

        <button type="button" class="min-w-0 flex-1 text-left" @click="openProfile">
          <div class="flex items-center gap-1.5">
            <h2 class="truncate font-display text-[20px] font-medium text-on-surface">
              {{ displayName }}
            </h2>
            <span
              v-if="isLoggedIn"
              class="inline-flex shrink-0 items-center rounded-full bg-[var(--warm-tint)] px-2 py-0.5 text-[10px] font-semibold text-primary"
            >
              拾光会员 · 终身私有
            </span>
          </div>
          <p class="mt-0.5 truncate font-display text-[13px] italic leading-tight tracking-wide text-[var(--text-muted)]">
            “慢煮光阴，心纳山海”
          </p>
          <p class="mt-1 truncate text-[11px] text-[var(--text-muted)]">{{ accountSubtitle }}</p>
        </button>

        <button
          type="button"
          class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white/80 text-on-surface-variant shadow-sm active:scale-95"
          aria-label="个人档案编辑"
          @click="openProfile"
        >
          <span class="material-symbols-outlined text-[19px]">edit_note</span>
        </button>
      </div>

      <!-- 同步仪表：尚未实现，置灰 -->
      <div
        class="mt-4 flex items-center justify-between gap-3 rounded-xl bg-surface-container-low/70 p-3 opacity-55"
        aria-disabled="true"
      >
        <div class="flex min-w-0 flex-1 flex-col gap-0.5">
          <div class="flex items-center justify-between text-[10px] font-semibold text-[var(--text-muted)]">
            <span class="flex items-center gap-1 truncate">
              <span class="material-symbols-outlined text-[13px] text-primary">database</span>
              本地库 · 筹备中
            </span>
            <span class="text-primary">即将开放</span>
          </div>
          <div class="mt-1 h-1 w-full overflow-hidden rounded-full bg-surface-variant">
            <div class="h-full w-[28%] rounded-full bg-primary/50"></div>
          </div>
          <div class="mt-0.5 flex items-center justify-between text-[11px] text-[var(--text-muted)]/80">
            <span>云端备份通道未接入</span>
            <span>功能开发中</span>
          </div>
        </div>
        <button
          type="button"
          disabled
          class="flex h-8 cursor-not-allowed items-center gap-1 rounded-lg bg-white/70 px-2.5 text-[12px] font-semibold text-outline"
          aria-label="同步（暂未开放）"
        >
          <span class="material-symbols-outlined text-[15px]">sync</span>
          <span>同步</span>
        </button>
      </div>
    </section>

    <!-- 2. 生活罗盘 -->
    <section class="flex flex-col gap-2">
      <div class="flex items-center justify-between px-1">
        <h3 class="flex items-center gap-1.5 font-display text-[18px] text-on-surface">
          <span>生活罗盘</span>
          <span
            class="text-[10px] font-normal uppercase tracking-widest text-[var(--text-muted)]"
          >LIFESTYLE COMPASS</span>
        </h3>
        <span class="text-[12px] text-[var(--text-muted)]">专属场域</span>
      </div>

      <!-- 时光长卷 → 记万物 -->
      <button
        type="button"
        class="relative overflow-hidden rounded-2xl bg-surface-card p-4 text-left shadow-[0_1px_3px_rgba(28,29,27,0.04)] active:scale-[0.99]"
        @click="go('/journal')"
      >
        <div class="relative z-10 flex items-start justify-between">
          <div class="max-w-[65%]">
            <div
              class="mb-1 inline-flex items-center gap-1 rounded-full bg-[var(--warm-tint)] px-2 py-0.5 text-[10px] font-semibold text-primary"
            >
              <span class="material-symbols-outlined text-[12px]">photo_library</span>
              <span>时光长卷</span>
            </div>
            <h4 class="font-display text-[20px] font-medium text-on-surface">胶片切片与晨昏总览</h4>
            <p class="mt-1 text-[12px] leading-snug text-[var(--text-muted)]">
              {{
                collectionImageCount
                  ? `${collectionImageCount} 帧影像沉淀于收藏与日记之流`
                  : '翻开记万物，沉淀今日的微光与日常'
              }}
            </p>
          </div>
          <div class="relative h-20 w-20 shrink-0">
            <div
              class="absolute right-0 top-0 h-14 w-14 rotate-6 overflow-hidden rounded-xl bg-surface-container shadow-md"
            >
              <img
                v-if="journalCoverA"
                :src="journalCoverA"
                alt=""
                class="h-full w-full object-cover"
              />
              <div
                v-else
                class="flex h-full w-full items-center justify-center text-primary/40"
              >
                <span class="material-symbols-outlined text-[22px]">auto_stories</span>
              </div>
            </div>
            <div
              class="absolute bottom-0 left-0 h-12 w-12 -rotate-6 overflow-hidden rounded-xl bg-surface-container-high shadow-md"
            >
              <img
                v-if="journalCoverB"
                :src="journalCoverB"
                alt=""
                class="h-full w-full object-cover"
              />
              <div
                v-else
                class="flex h-full w-full items-center justify-center text-primary/35"
              >
                <span class="material-symbols-outlined text-[18px]">edit_note</span>
              </div>
            </div>
          </div>
        </div>
        <div
          class="mt-3 flex items-center justify-between border-t border-[var(--hairline)] pt-2 text-[12px] font-medium text-primary"
        >
          <span class="flex items-center gap-1">
            <span class="material-symbols-outlined text-[14px]">auto_stories</span>
            翻阅本周生活画册
          </span>
          <span class="material-symbols-outlined text-[16px]">arrow_forward</span>
        </div>
      </button>

      <div class="grid grid-cols-2 gap-2">
        <!-- 菜谱私房 → 收藏·菜谱 -->
        <button
          type="button"
          class="flex flex-col justify-between rounded-2xl bg-surface-card p-4 text-left shadow-[0_1px_3px_rgba(28,29,27,0.04)] active:scale-[0.98]"
          @click="go('/collection?kind=recipe')"
        >
          <div>
            <div class="mb-2 flex items-center justify-between">
              <div
                class="flex h-8 w-8 items-center justify-center rounded-full bg-[var(--warm-tint)] text-primary"
              >
                <span class="material-symbols-outlined text-[18px]">skillet</span>
              </div>
              <span class="text-[10px] font-semibold text-[var(--text-muted)]"
              >{{ recipeCount }} 道私房</span>
            </div>
            <h4 class="font-display text-[16px] text-on-surface">菜谱私房</h4>
            <p class="mt-0.5 line-clamp-2 text-[12px] text-[var(--text-muted)]">{{ recipeHint }}</p>
          </div>
          <div
            class="mt-3 flex items-center gap-1.5 rounded-lg bg-surface-container-low/60 p-1.5"
          >
            <div
              class="h-7 w-7 shrink-0 overflow-hidden rounded-md bg-surface-container"
            >
              <img
                v-if="recipeCover"
                :src="recipeCover"
                alt=""
                class="h-full w-full object-cover"
              />
              <div
                v-else
                class="flex h-full w-full items-center justify-center text-primary/40"
              >
                <span class="material-symbols-outlined text-[14px]">restaurant</span>
              </div>
            </div>
            <span class="truncate text-[11px] text-on-surface-variant">香气烹制灵感</span>
          </div>
        </button>

        <!-- 待办备忘 -->
        <button
          type="button"
          class="flex flex-col justify-between rounded-2xl bg-surface-card p-4 text-left shadow-[0_1px_3px_rgba(28,29,27,0.04)] active:scale-[0.98]"
          @click="go('/todo')"
        >
          <div>
            <div class="mb-2 flex items-center justify-between">
              <div
                class="flex h-8 w-8 items-center justify-center rounded-full bg-secondary-container/40 text-secondary"
              >
                <span class="material-symbols-outlined text-[18px]">check_circle</span>
              </div>
              <span class="text-[10px] font-semibold text-primary">{{ todoPercent }}%</span>
            </div>
            <h4 class="font-display text-[16px] text-on-surface">待办备忘</h4>
            <p class="mt-0.5 text-[12px] text-[var(--text-muted)]">
              今日 {{ todoTotalToday }} 项 · 待办 {{ todoPending }}
            </p>
          </div>
          <div
            class="mt-3 flex items-center gap-2 rounded-lg bg-surface-container-low/60 p-1.5"
          >
            <div class="relative h-6 w-6 shrink-0">
              <svg class="h-6 w-6 -rotate-90" viewBox="0 0 24 24" aria-hidden="true">
                <circle
                  class="text-surface-variant"
                  cx="12"
                  cy="12"
                  r="9"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2.5"
                />
                <circle
                  class="text-primary"
                  cx="12"
                  cy="12"
                  r="9"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2.5"
                  stroke-linecap="round"
                  :stroke-dasharray="todoRing.dash"
                  :stroke-dashoffset="todoRing.offset"
                />
              </svg>
            </div>
            <span class="truncate text-[11px] text-on-surface">{{
              nextTodoTitle || '今天还没有待办'
            }}</span>
          </div>
        </button>
      </div>
    </section>

    <!-- 3. 底栏常驻调度盘 -->
    <section
      class="relative overflow-hidden rounded-[24px] bg-white/80 p-4 shadow-[0_4px_20px_rgba(28,29,27,0.05)] backdrop-blur-[24px]"
    >
      <div class="mb-2.5 flex items-center justify-between">
        <div class="flex items-center gap-1.5">
          <div class="h-2 w-2 rounded-full bg-primary"></div>
          <h3 class="font-display text-[17px] text-on-surface">底栏常驻调度盘</h3>
        </div>
        <button
          type="button"
          class="rounded-full bg-surface-container px-2 py-0.5 text-[10px] font-semibold text-primary active:scale-95"
          @click="tabConfigOpen = true"
        >
          自定义排布
        </button>
      </div>
      <p class="mb-3 text-[12px] leading-relaxed text-[var(--text-muted)]">
        预览当前底栏排布，点此可自由调整常驻模块。
      </p>
      <button
        type="button"
        class="relative flex w-full items-center justify-between rounded-2xl bg-surface-container-high/60 p-2.5 shadow-inner"
        aria-label="打开底栏定制"
        @click="tabConfigOpen = true"
      >
        <div
          v-for="tab in tabPreview"
          :key="tab.id"
          class="flex flex-1 flex-col items-center gap-1"
          :class="tab.id === 'ai' ? 'relative -top-1' : ''"
        >
          <div
            class="flex items-center justify-center shadow-[0_2px_6px_rgba(0,0,0,0.06)]"
            :class="
              tab.id === 'ai'
                ? 'h-12 w-12 rounded-full bg-primary text-on-primary shadow-[0_4px_12px_rgba(44,70,53,0.3)]'
                : tab.id === 'more'
                  ? 'h-10 w-10 rounded-xl bg-[var(--warm-tint)] text-primary'
                  : 'h-10 w-10 rounded-xl bg-white text-on-surface'
            "
          >
            <span
              class="material-symbols-outlined"
              :class="[
                tab.id === 'ai' ? 'text-[24px]' : 'text-[20px]',
                tab.id === 'more' ? 'filled-icon' : '',
              ]"
            >{{ tab.icon }}</span>
          </div>
          <span
            class="text-[10px]"
            :class="
              tab.id === 'ai' || tab.id === 'more'
                ? 'font-semibold text-primary'
                : 'text-[var(--text-muted)]'
            "
          >{{ tab.label }}</span>
        </div>
      </button>
    </section>

    <!-- 4. 感官与私有化 -->
    <section class="flex flex-col gap-1">
      <div class="mb-1 px-1">
        <h3 class="font-display text-[18px] text-on-surface">感官与私有化安全</h3>
      </div>
      <div
        class="overflow-hidden rounded-2xl bg-surface-card shadow-[0_1px_3px_rgba(28,29,27,0.04)]"
      >
        <!-- 导出：未实现 -->
        <button
          type="button"
          disabled
          class="flex w-full cursor-not-allowed items-center justify-between px-4 py-3.5 text-left opacity-45"
        >
          <div class="flex items-center gap-3">
            <div
              class="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-container text-outline"
            >
              <span class="material-symbols-outlined text-[20px]">lock</span>
            </div>
            <div>
              <div class="text-[13px] font-semibold text-on-surface">本地全量加密导出</div>
              <div class="text-[12px] text-[var(--text-muted)]">即将支持 Markdown / JSON 打包</div>
            </div>
          </div>
          <span class="rounded-full bg-surface-container px-2 py-0.5 text-[10px] font-semibold text-[var(--text-muted)]"
          >筹备中</span>
        </button>

        <!-- 触感：可用 -->
        <div
          class="flex items-center justify-between bg-surface-container-low/30 px-4 py-3.5"
        >
          <div class="flex items-center gap-3">
            <div
              class="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-container text-primary"
            >
              <span class="material-symbols-outlined text-[20px]">vibration</span>
            </div>
            <div>
              <div class="text-[13px] font-semibold text-on-surface">临界物理阻尼震感</div>
              <div class="text-[12px] text-[var(--text-muted)]">本地触控反馈偏好</div>
            </div>
          </div>
          <button
            type="button"
            class="relative h-6 w-11 shrink-0 rounded-full transition-colors duration-200"
            :class="hapticOn ? 'bg-primary' : 'bg-surface-variant'"
            role="switch"
            :aria-checked="hapticOn"
            aria-label="触控反馈"
            @click="hapticOn = !hapticOn"
          >
            <span
              class="absolute top-0.5 left-0.5 h-5 w-5 rounded-full bg-white shadow-sm transition-transform duration-200"
              :class="hapticOn ? 'translate-x-5' : 'translate-x-0'"
            />
          </button>
        </div>

        <!-- 玻璃：可用（本地偏好） -->
        <div class="flex items-center justify-between px-4 py-3.5">
          <div class="flex items-center gap-3">
            <div
              class="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-container text-primary"
            >
              <span class="material-symbols-outlined text-[20px]">blur_on</span>
            </div>
            <div>
              <div class="text-[13px] font-semibold text-on-surface">液态玻璃物理折射</div>
              <div class="text-[12px] text-[var(--text-muted)]">本地材质偏好标记</div>
            </div>
          </div>
          <button
            type="button"
            class="relative h-6 w-11 shrink-0 rounded-full transition-colors duration-200"
            :class="glassOn ? 'bg-primary' : 'bg-surface-variant'"
            role="switch"
            :aria-checked="glassOn"
            aria-label="液态玻璃"
            @click="glassOn = !glassOn"
          >
            <span
              class="absolute top-0.5 left-0.5 h-5 w-5 rounded-full bg-white shadow-sm transition-transform duration-200"
              :class="glassOn ? 'translate-x-5' : 'translate-x-0'"
            />
          </button>
        </div>

        <!-- 色温：未实现 -->
        <button
          type="button"
          disabled
          class="flex w-full cursor-not-allowed items-center justify-between bg-surface-container-low/30 px-4 py-3.5 text-left opacity-45"
        >
          <div class="flex items-center gap-3">
            <div
              class="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-container text-outline"
            >
              <span class="material-symbols-outlined text-[20px]">routine</span>
            </div>
            <div>
              <div class="text-[13px] font-semibold text-on-surface">晨昏节律色温转换</div>
              <div class="text-[12px] text-[var(--text-muted)]">依据日落微调暖调 · 筹备中</div>
            </div>
          </div>
          <span class="material-symbols-outlined text-[16px] text-outline">lock</span>
        </button>

        <!-- WebDAV：未实现 -->
        <button
          type="button"
          disabled
          class="flex w-full cursor-not-allowed items-center justify-between px-4 py-3.5 text-left opacity-45"
        >
          <div class="flex items-center gap-3">
            <div
              class="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-container text-outline"
            >
              <span class="material-symbols-outlined text-[20px]">cloud_sync</span>
            </div>
            <div>
              <div class="text-[13px] font-semibold text-on-surface">自建 WebDAV / iCloud 通道</div>
              <div class="text-[12px] text-[var(--text-muted)]">零商业跟踪 · 筹备中</div>
            </div>
          </div>
          <span class="rounded-full bg-surface-container px-2 py-0.5 text-[10px] font-semibold text-[var(--text-muted)]"
          >未接入</span>
        </button>
      </div>
    </section>

    <!-- 5. 退出 + 落款 -->
    <section class="mt-2 flex flex-col items-center gap-4">
      <button
        v-if="isLoggedIn"
        type="button"
        class="flex h-12 w-full items-center justify-center gap-1.5 rounded-xl bg-white/70 text-[13px] font-semibold text-error shadow-[0_1px_3px_rgba(28,29,27,0.03)] active:scale-[0.98]"
        @click="onLogout"
      >
        <span class="material-symbols-outlined text-[18px]">logout</span>
        <span>登出当前私有通行证</span>
      </button>
      <button
        v-else
        type="button"
        class="flex h-12 w-full items-center justify-center gap-1.5 rounded-xl bg-primary text-[13px] font-semibold text-on-primary active:scale-[0.98]"
        @click="router.push('/login')"
      >
        <span class="material-symbols-outlined text-[18px]">login</span>
        <span>登录拾光通行证</span>
      </button>

      <div class="flex flex-col items-center gap-1 text-center">
        <div class="flex items-center gap-1 text-[var(--text-muted)]/60">
          <span class="material-symbols-outlined text-[14px]">spa</span>
          <span class="font-display text-[13px] italic tracking-wide text-[var(--text-muted)]"
          >KEEPTIME · 随心慢拾</span>
        </div>
        <p class="text-[10px] font-semibold tracking-[0.3px] text-[var(--text-muted)]/70">
          v{{ APP_VERSION }} Liquid Glass · 严谨本地私有驻留
        </p>
      </div>
    </section>

    <TabConfigSheet v-model:open="tabConfigOpen" />
    <ProfileEditSheet v-model:open="profileOpen" />
  </div>
</template>
