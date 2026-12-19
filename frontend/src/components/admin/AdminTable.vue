<script setup lang="ts">
import AdminFeedback from './AdminFeedback.vue'

defineProps<{
  label: string
  loading: boolean
  empty: boolean
  error?: string
  loadingMessage: string
  emptyMessage: string
}>()

defineEmits<{ retry: [] }>()
</script>

<template>
  <div class="admin-panel">
    <AdminFeedback v-if="error" state="error" :message="error">
      <template #actions>
        <button class="button" type="button" @click="$emit('retry')">Retry</button>
      </template>
    </AdminFeedback>
    <AdminFeedback v-else-if="empty && loading" state="loading" :message="loadingMessage" />
    <AdminFeedback v-else-if="empty" state="empty" :message="emptyMessage">
      <template v-if="$slots['empty-actions']" #actions>
        <slot name="empty-actions" />
      </template>
    </AdminFeedback>
    <template v-else>
      <div class="table-scroll" role="region" :aria-label="label" tabindex="0">
        <table :aria-busy="loading">
          <slot />
        </table>
      </div>
      <slot name="pagination" />
    </template>
  </div>
</template>

<style scoped>
.table-scroll {
  overflow-x: auto;
  outline-offset: -2px;
}

table {
  width: 100%;
  min-width: var(--admin-table-min-width, auto);
  border-collapse: collapse;
}

table :deep(:is(th, td)) {
  padding: var(--space-3) clamp(var(--space-2), 2vw, var(--space-4));
  border-bottom: 1px solid var(--color-border);
  text-align: start;
}

table :deep(thead th) {
  background: var(--color-background-soft);
  font-size: var(--font-size-secondary);
  font-weight: 600;
  white-space: nowrap;
}

table :deep(tbody tr:last-child > *) {
  border-bottom: 0;
}

table :deep(tbody tr:is(:focus-within, :hover)) {
  background: var(--color-background-soft);
}
</style>
