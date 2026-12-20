<script setup lang="ts">
import type { Theme } from '@/theme'

defineProps<{ theme: Theme }>()
defineEmits<{ select: [theme: Theme] }>()
</script>

<template>
  <div class="theme-control" role="group" aria-label="Color theme">
    <button type="button" :aria-pressed="theme === 'light'" @click="$emit('select', 'light')">Light</button>
    <button type="button" :aria-pressed="theme === 'dark'" @click="$emit('select', 'dark')">Dark</button>
  </div>
</template>

<style scoped>
.theme-control {
  display: flex;
  align-items: center;
  height: var(--control-height);
  gap: var(--space-1);
  padding: var(--space-1);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-control);
  background: var(--color-background-soft);
}

.theme-control button {
  align-self: stretch;
  min-width: 2.8rem;
  padding-inline: var(--space-2);
  border: 1px solid transparent;
  border-radius: calc(var(--radius-control) - var(--space-1));
  background: transparent;
  color: var(--color-text-muted);
  font: inherit;
  font-size: var(--font-size-secondary);
  cursor: pointer;
}

.theme-control button:hover {
  color: var(--color-heading);
}

.theme-control button[aria-pressed="true"] {
  border-color: var(--color-border);
  background: var(--color-surface);
  color: var(--color-heading);
  font-weight: 600;
}
</style>
