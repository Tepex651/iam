<script setup lang="ts">
defineProps<{ positive: boolean }>()
</script>

<template>
  <span class="status-badge" :class="{ 'is-positive': positive }"><slot /></span>
</template>

<style scoped>
.status-badge {
  display: inline-block;
  padding: 0.1rem var(--space-2);
  border-radius: calc(var(--radius-control) - 2px);
  background: var(--color-background-mute);
  color: var(--color-text);
  font-size: var(--font-size-secondary);
}

.status-badge.is-positive {
  background: var(--color-success-background);
  color: var(--color-success);
}
</style>
