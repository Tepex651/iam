<script setup lang="ts">
defineProps<{
  message: string
  state: 'loading' | 'empty' | 'error'
}>()
</script>

<template>
  <div class="admin-feedback">
    <p v-if="state === 'error'" class="text-error" role="alert">{{ message }}</p>
    <p v-else :role="state === 'loading' ? 'status' : undefined">{{ message }}</p>
    <div v-if="$slots.actions" class="feedback-actions">
      <slot name="actions" />
    </div>
  </div>
</template>

<style scoped>
.admin-feedback {
  padding: var(--space-4);
  overflow-wrap: anywhere;
}

.feedback-actions {
  margin-top: var(--space-3);
}
</style>
