<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'

const props = defineProps<{
  options: { label: string; value: string }[]
  modelValue: string
  block?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const segRef = ref<HTMLElement | null>(null)
const pillStyle = ref({ width: '0px', transform: 'translateX(0px)' })

function updatePill() {
  nextTick(() => {
    const root = segRef.value
    if (!root) return
    const active = root.querySelector('.seg-btn.active') as HTMLElement | null
    if (!active) return
    pillStyle.value = {
      width: `${active.offsetWidth}px`,
      transform: `translateX(${active.offsetLeft}px)`,
    }
  })
}

watch(() => props.modelValue, updatePill)
watch(() => props.options, updatePill, { deep: true })
onMounted(updatePill)
</script>

<template>
  <div ref="segRef" class="seg" :class="{ block }" role="tablist">
    <span class="seg-pill" :style="pillStyle" aria-hidden="true"></span>
    <button
      v-for="option in options"
      :key="option.value"
      role="tab"
      class="seg-btn"
      :aria-selected="modelValue === option.value"
      :class="{ active: modelValue === option.value }"
      @click="emit('update:modelValue', option.value)"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<style scoped>
.seg {
  position: relative;
  display: inline-flex;
  background: rgba(0, 0, 0, 0.05);
  border-radius: var(--r-pill);
  padding: 3px;
  gap: 2px;
}

.seg.block {
  display: flex;
  width: 100%;
}

.seg-pill {
  position: absolute;
  top: 3px;
  left: 0;
  height: calc(100% - 6px);
  border-radius: var(--r-pill);
  background: var(--surface);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12);
  transition:
    transform 0.32s var(--ease-spring),
    width 0.32s var(--ease-spring);
  pointer-events: none;
}

.seg-btn {
  position: relative;
  z-index: 1;
  border: none;
  cursor: pointer;
  min-height: 34px;
  padding: 0 15px;
  font-size: 13px;
  font-weight: 500;
  border-radius: var(--r-pill);
  background: transparent;
  color: var(--text-2);
  transition: color 0.2s ease, transform 100ms ease-out;
}

.seg.block .seg-btn {
  flex: 1;
}

.seg-btn:active {
  transform: scale(0.97);
}

.seg-btn.active {
  color: var(--text);
  font-weight: 600;
}
</style>
