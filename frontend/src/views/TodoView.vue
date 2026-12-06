<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import ActionSheet from '../components/ActionSheet.vue'
import EmptyState from '../components/EmptyState.vue'
import PageTitle from '../components/PageTitle.vue'
import { useTodos } from '../composables/useTodos'
import { usePageAction } from '../composables/usePageChrome'
import { usePageRefresh } from '../composables/usePageRefresh'
import { haptic } from '../utils/haptics'
import { dateKey } from '../utils/date'

defineOptions({ name: 'TodoView' })

const { todos, add, toggle, remove, refresh } = useTodos()
const filter = ref<'active' | 'today' | 'done'>('active')
const open = ref(false)
const menuId = ref<string | null>(null)

usePageAction(() => ({
  label: '新建',
  icon: 'add',
  onClick: () => {
    open.value = true
  },
}))

const form = reactive({
  title: '',
  note: '',
  due: dateKey(),
  priority: 'normal' as 'high' | 'normal',
})

const today = dateKey()

const dateEyebrow = computed(() => {
  const d = new Date()
  const months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']
  const week = ['SUNDAY', 'MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY']
  return `${months[d.getMonth()]} ${d.getDate()} · ${week[d.getDay()]}`
})

const activeCount = computed(() => todos.value.filter((t) => !t.done).length)
const todayCount = computed(
  () => todos.value.filter((t) => !t.done && t.due === today).length,
)
const doneCount = computed(() => todos.value.filter((t) => t.done).length)

const filters = computed(() => [
  { label: '进行中', value: 'active' as const, count: activeCount.value },
  { label: '今天', value: 'today' as const, count: todayCount.value },
  { label: '已完成', value: 'done' as const, count: doneCount.value },
])

const filtered = computed(() => {
  return todos.value
    .filter((todo) => {
      if (filter.value === 'today') return !todo.done && todo.due === today
      if (filter.value === 'done') return todo.done
      return !todo.done
    })
    .slice()
    .sort((a, b) => {
      const pr = (Number(b.priority === 'high') - Number(a.priority === 'high'))
      if (pr) return pr
      return Number(a.done) - Number(b.done) || (a.due < b.due ? -1 : 1)
    })
})

/** 今日专注度：今日到期项完成比例（真实数据，无则隐藏） */
const todayTodos = computed(() => todos.value.filter((t) => t.due === today))
const focusDone = computed(() => todayTodos.value.filter((t) => t.done).length)
const focusTotal = computed(() => todayTodos.value.length)
const focusPercent = computed(() =>
  focusTotal.value ? Math.round((focusDone.value / focusTotal.value) * 100) : 0,
)

/** 高优焦点卡：未完成的高优项 */
const focusTodo = computed(
  () => todos.value.find((t) => !t.done && t.priority === 'high') ?? null,
)

function dueLabel(due: string) {
  return due === today ? '今天' : due
}

async function submit() {
  if (!form.title.trim()) return
  await add(form.title.trim(), form.due, form.note.trim(), form.priority)
  form.title = ''
  form.note = ''
  form.due = dateKey()
  form.priority = 'normal'
  open.value = false
}

onMounted(() => {
  refresh()
})
usePageRefresh(refresh)

async function onToggle(id: string) {
  await toggle(id)
  haptic('success')
}

async function onRemove(id: string) {
  menuId.value = null
  await remove(id)
}
</script>

<template>
  <div class="mx-auto max-w-3xl space-y-4 px-4 pb-12">
    <PageTitle title="待办" :eyebrow="dateEyebrow" />

    <!-- 分类筛选 -->
    <div class="no-scrollbar -mx-4 overflow-x-auto px-4">
      <div class="flex gap-1.5">
        <button
          v-for="item in filters"
          :key="item.value"
          type="button"
          class="press-spring flex shrink-0 items-center gap-1 rounded-full px-3.5 py-1.5 text-[13px] font-semibold transition-all"
          :class="
            filter === item.value
              ? 'bg-white text-primary shadow-sm'
              : 'bg-surface-container-low text-[var(--text-muted,#6E716E)]'
          "
          @click="filter = item.value"
        >
          <span>{{ item.label }}</span>
          <span
            class="rounded-full px-1.5 text-[10px] font-semibold"
            :class="
              filter === item.value
                ? 'bg-surface-container text-primary'
                : 'opacity-70'
            "
          >{{ item.count }}</span>
        </button>
      </div>
    </div>

    <!-- 高优焦点卡（有真实高优待办时） -->
    <section v-if="focusTodo && filter !== 'done'" class="stitch-card relative overflow-hidden p-4">
      <div class="mb-3 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <span class="h-2 w-2 animate-pulse rounded-full bg-primary"></span>
          <span
            class="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted,#6E716E)]"
          >今日重要日程</span>
        </div>
        <span
          v-if="focusTodo.due === today"
          class="text-[10px] font-semibold text-primary"
        >今天到期</span>
      </div>
      <div class="flex items-start justify-between gap-3">
        <div class="min-w-0">
          <h3 class="font-display text-xl font-medium leading-7 text-on-surface">
            {{ focusTodo.title }}
          </h3>
          <p
            v-if="focusTodo.note"
            class="mt-1 text-[15px] leading-6 text-[var(--text-muted,#6E716E)]"
          >{{ focusTodo.note }}</p>
        </div>
        <button
          type="button"
          class="press-spring flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-surface-container-low text-on-surface"
          aria-label="完成此项"
          @click="onToggle(focusTodo.id)"
        >
          <span class="material-symbols-outlined text-[18px]">check</span>
        </button>
      </div>
      <div
        class="mt-3.5 flex items-center justify-between border-t border-[rgba(232,232,236,0.8)] pt-3 text-xs text-[var(--text-muted,#6E716E)]"
      >
        <span>{{ dueLabel(focusTodo.due) }}</span>
        <span class="font-semibold text-primary">高优先级</span>
      </div>
    </section>

    <!-- 今日专注进度（有今日待办时） -->
    <section v-if="focusTotal" class="stitch-card flex items-center justify-between p-3.5">
      <div class="flex items-center gap-3">
        <div
          class="flex h-8 w-8 items-center justify-center rounded-full bg-surface-container text-primary"
        >
          <span class="material-symbols-outlined text-[18px]">trending_up</span>
        </div>
        <div>
          <div class="text-[13px] font-semibold text-on-surface">今日专注度达成</div>
          <div class="text-[10px] font-medium text-[var(--text-muted,#6E716E)]">
            已完成 {{ focusDone }} / {{ focusTotal }} 项
          </div>
        </div>
      </div>
      <div class="flex w-28 flex-col items-end gap-1">
        <span class="text-[10px] font-semibold text-primary">{{ focusPercent }}%</span>
        <div class="h-1.5 w-full overflow-hidden rounded-full bg-surface-container">
          <div
            class="h-full rounded-full bg-primary transition-all duration-500 ease-out"
            :style="{ width: `${focusPercent}%` }"
          ></div>
        </div>
      </div>
    </section>

    <div class="flex items-center justify-between px-0.5">
      <span
        class="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted,#6E716E)]"
      >
        待办项 ({{ filtered.length }})
      </span>
    </div>

    <div v-if="filtered.length" class="flex flex-col gap-2.5">
      <div
        v-for="todo in filtered"
        :key="todo.id"
        class="stitch-card relative flex items-start gap-3 p-3.5 transition-transform active:scale-[0.99]"
      >
        <button
          type="button"
          class="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full transition-all"
          :class="todo.done ? 'bg-primary text-on-primary' : 'bg-surface-container'"
          :aria-label="todo.done ? '标为未完成' : '标为完成'"
          @click="onToggle(todo.id)"
        >
          <span
            class="material-symbols-outlined text-[16px] transition-transform"
            :class="todo.done ? 'scale-100 text-on-primary' : 'scale-0'"
          >check</span>
        </button>

        <div class="min-w-0 flex-1">
          <div
            class="truncate text-base leading-6 text-on-surface"
            :class="{ 'text-[var(--text-muted,#6E716E)] line-through': todo.done }"
          >
            {{ todo.title }}
          </div>
          <div class="mt-1.5 flex flex-wrap items-center gap-1.5">
            <span
              v-if="todo.tag"
              class="rounded-full bg-[var(--warm-tint,#F8FAF1)] px-2 py-0.5 text-[10px] font-semibold text-primary"
            >{{ todo.tag }}</span>
            <span
              v-if="todo.priority === 'high' && !todo.done"
              class="rounded-full bg-error-container px-2 py-0.5 text-[10px] font-semibold text-on-error-container"
            >高优</span>
            <span
              class="inline-flex items-center gap-1 rounded-full bg-surface-container px-2 py-0.5 text-[10px] font-medium text-[var(--text-muted,#6E716E)]"
            >
              <span class="material-symbols-outlined text-[11px]">event</span>
              {{ dueLabel(todo.due) }}
            </span>
            <span
              v-if="todo.note"
              class="max-w-[140px] truncate rounded-full bg-surface-container px-2 py-0.5 text-[10px] font-medium text-[var(--text-muted,#6E716E)]"
            >{{ todo.note }}</span>
          </div>
        </div>

        <div class="relative shrink-0">
          <button
            type="button"
            class="p-1 text-[var(--text-muted,#6E716E)]/60 hover:text-[var(--text-muted,#6E716E)]"
            aria-label="更多操作"
            @click="menuId = menuId === todo.id ? null : todo.id"
          >
            <span class="material-symbols-outlined text-[18px]">more_horiz</span>
          </button>
          <div
            v-if="menuId === todo.id"
            class="absolute right-0 top-8 z-10 min-w-[100px] overflow-hidden rounded-xl border border-[rgba(232,232,236,0.8)] bg-white shadow-lg"
          >
            <button
              type="button"
              class="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm text-error"
              @click="onRemove(todo.id)"
            >
              <span class="material-symbols-outlined text-[16px]">delete</span>
              删除
            </button>
          </div>
        </div>
      </div>
    </div>

    <EmptyState
      v-else
      title="这里还没有待办"
      :message="filter === 'done' ? '完成一件，就会出现在这里。' : '新建一件小事吧。'"
    />

    <div
      class="flex items-center justify-between rounded-2xl bg-white/60 p-4"
    >
      <div class="flex items-center gap-3">
        <span class="material-symbols-outlined text-[22px] text-primary">spa</span>
        <span class="font-display text-[15px] text-on-surface-variant">慢下来，享受指尖与当下的交织</span>
      </div>
      <span class="text-[10px] font-semibold text-[var(--text-muted,#6E716E)]">拾光纪</span>
    </div>
  </div>

  <ActionSheet
    v-model:open="open"
    title="新建待办"
    confirm-label="添加"
    :confirm-disabled="!form.title.trim()"
    @confirm="submit"
  >
    <form class="flex flex-col gap-3" @submit.prevent="submit">
      <label class="text-sm font-semibold text-on-surface-variant" for="todo-title">内容</label>
      <input
        id="todo-title"
        v-model="form.title"
        class="w-full rounded-xl border border-[rgba(232,232,236,0.8)] bg-white px-4 py-3 outline-none transition-shadow focus:shadow-[0_0_0_2px_rgba(67,94,75,0.25)]"
        placeholder="例如：整理今天钩织的进度"
        required
      />
      <label class="text-sm font-semibold text-on-surface-variant" for="todo-note">备注</label>
      <input
        id="todo-note"
        v-model="form.note"
        class="w-full rounded-xl border border-[rgba(232,232,236,0.8)] bg-white px-4 py-3 outline-none transition-shadow focus:shadow-[0_0_0_2px_rgba(67,94,75,0.25)]"
        placeholder="补充一点细节"
      />
      <div class="grid grid-cols-2 gap-3">
        <label class="flex flex-col gap-2 text-sm font-semibold text-on-surface-variant">
          日期
          <input
            v-model="form.due"
            type="date"
            class="w-full rounded-xl border border-[rgba(232,232,236,0.8)] bg-white px-4 py-3 outline-none transition-shadow focus:shadow-[0_0_0_2px_rgba(67,94,75,0.25)]"
          />
        </label>
        <label class="flex flex-col gap-2 text-sm font-semibold text-on-surface-variant">
          优先级
          <select
            v-model="form.priority"
            class="w-full rounded-xl border border-[rgba(232,232,236,0.8)] bg-white px-4 py-3 outline-none transition-shadow focus:shadow-[0_0_0_2px_rgba(67,94,75,0.25)]"
          >
            <option value="normal">普通</option>
            <option value="high">高优</option>
          </select>
        </label>
      </div>
    </form>
  </ActionSheet>
</template>
