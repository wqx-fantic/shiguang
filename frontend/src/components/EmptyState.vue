<script setup lang="ts">
defineProps<{
  title: string
  message: string
}>()
</script>

<template>
  <div class="flex flex-col items-center justify-center gap-2 px-6 py-12 text-center">
    <div
      class="mb-2 flex h-14 w-14 items-center justify-center rounded-full bg-surface-container text-on-surface-variant"
    >
      <slot name="icon" />
    </div>
    <h3 class="font-headline text-base font-semibold text-on-surface">{{ title }}</h3>
    <p class="max-w-[28ch] text-sm text-on-surface-variant">{{ message }}</p>
  </div>
</template>
