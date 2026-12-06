<script setup lang="ts">
import AiChatPanel from '../components/AiChatPanel.vue'

defineOptions({ name: 'AiChatView' })
</script>

<template>
  <div class="ai-view">
    <AiChatPanel />
  </div>
</template>

<style scoped>
.ai-view {
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  min-height: 0;
  height: 100%;
  width: 100%;
  background: #f5f5f7;
}
</style>
