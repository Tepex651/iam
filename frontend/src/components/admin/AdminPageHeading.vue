<script setup lang="ts">
defineProps<{ title: string }>()
</script>

<template>
  <header class="admin-page-heading">
    <div>
      <slot name="back" />
      <div class="heading-title">
        <h1>{{ title }}</h1>
        <slot name="status" />
      </div>
    </div>
    <slot name="actions" />
  </header>
</template>

<style scoped>
.admin-page-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-6);
}

.admin-page-heading h1 {
  color: var(--color-heading);
  font-size: var(--font-size-page-title);
  font-weight: 650;
  line-height: 1.25;
  letter-spacing: -0.02em;
  overflow-wrap: anywhere;
}

.heading-title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
}
</style>
