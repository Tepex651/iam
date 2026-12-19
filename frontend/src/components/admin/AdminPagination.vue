<script setup lang="ts">
defineProps<{
  label: string
  first: number
  last: number
  total: number
}>()
</script>

<template>
  <nav class="admin-pagination" :aria-label="label">
    <span>{{ first }}–{{ last }} of {{ total }}</span>
    <slot />
  </nav>
</template>

<style scoped>
.admin-pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-3) var(--space-4);
  border-top: 1px solid var(--color-border);
}

.admin-pagination span {
  margin-inline-end: auto;
  font-size: var(--font-size-secondary);
  font-variant-numeric: tabular-nums;
}
</style>
