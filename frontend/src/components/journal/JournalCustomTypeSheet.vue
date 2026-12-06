<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  customTypeColorOptions,
  customTypeIconOptions,
} from '../../config/journal'

const props = defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'created', payload: { label: string; icon: string; color: string }): void
}>()

const label = ref('')
const icon = ref<string>(customTypeIconOptions[0])
const color = ref<string>(customTypeColorOptions[0])

const canSubmit = computed(() => label.value.trim().length > 0)

watch(
  () => props.open,
  (open) => {
    if (open) {
      label.value = ''
      icon.value = customTypeIconOptions[0]
      color.value = customTypeColorOptions[0]
    }
  },
)

function close() {
  emit('update:open', false)
}

function submit() {
  if (!canSubmit.value) return
  emit('created', {
    label: label.value.trim(),
    icon: icon.value,
    color: color.value,
  })
  close()
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="open"
        class="fixed inset-0 z-[110] bg-inverse-surface/30 backdrop-blur-sm"
        @click="close"
      ></div>
    </Transition>
    <Transition name="rise">
      <section
        v-if="open"
        class="fixed bottom-0 left-1/2 z-[111] w-full max-w-[640px] -translate-x-1/2 rounded-t-[28px] bg-white p-5 pb-[max(24px,env(safe-area-inset-bottom))] shadow-2xl"
        role="dialog"
        @click.stop
      >
        <div class="mx-auto mb-3 h-1 w-9 rounded-full bg-on-surface/20"></div>
        <div class="mb-4 flex items-center justify-between">
          <button type="button" class="text-[13px] font-semibold text-[var(--text-muted)]" @click="close">
            取消
          </button>
          <h2 class="font-display text-[18px] text-on-surface">新建记录类型</h2>
          <button
            type="button"
            class="rounded-full bg-primary px-3 py-1 text-[13px] font-semibold text-on-primary disabled:opacity-40"
            :disabled="!canSubmit"
            @click="submit"
          >
            创建
          </button>
        </div>

        <input
          v-model="label"
          type="text"
          maxlength="20"
          class="mb-4 w-full rounded-xl bg-surface-container-low px-3 py-2.5 text-[15px] outline-none"
          placeholder="例如：晨间拉伸、阅读打卡"
        />

        <p class="mb-2 text-[12px] font-semibold text-on-surface-variant">图标</p>
        <div class="mb-4 flex flex-wrap gap-2">
          <button
            v-for="opt in customTypeIconOptions"
            :key="opt"
            type="button"
            class="flex h-10 w-10 items-center justify-center rounded-xl"
            :class="
              icon === opt
                ? 'bg-primary text-on-primary'
                : 'bg-surface-container text-on-surface-variant'
            "
            @click="icon = opt"
          >
            <span class="material-symbols-outlined text-[20px]">{{ opt }}</span>
          </button>
        </div>

        <p class="mb-2 text-[12px] font-semibold text-on-surface-variant">颜色</p>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="c in customTypeColorOptions"
            :key="c"
            type="button"
            class="h-8 w-8 rounded-full ring-2 ring-offset-2"
            :class="color === c ? 'ring-primary' : 'ring-transparent'"
            :style="{ background: c }"
            @click="color = c"
          ></button>
        </div>
      </section>
    </Transition>
  </Teleport>
</template>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
.rise-enter-active {
  transition: transform 0.35s cubic-bezier(0.32, 0.72, 0, 1);
}
.rise-leave-active {
  transition: transform 0.25s ease;
}
.rise-enter-from,
.rise-leave-to {
  transform: translateX(-50%) translateY(100%);
}
</style>
