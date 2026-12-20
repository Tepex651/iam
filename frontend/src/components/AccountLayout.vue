<script setup lang="ts">
import { useTheme } from '@/theme'
import ThemeSwitch from './ThemeSwitch.vue'

defineProps<{ centered?: boolean }>()
const { theme, setTheme } = useTheme()
</script>

<template>
  <div class="iam-theme account-layout" :class="{ 'is-centered': centered }" :data-theme="theme">
    <header class="account-bar">
      <div class="account-bar-content">
        <span class="account-brand">IAM Console</span>
        <div class="account-actions">
          <ThemeSwitch :theme="theme" @select="setTheme" />
          <slot name="actions" />
        </div>
      </div>
    </header>
    <main class="account-content">
      <slot />
    </main>
  </div>
</template>

<style scoped>
.account-layout {
  display: flex;
  flex-direction: column;
  min-height: 100dvh;
}

.account-bar {
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface);
}

.account-bar-content,
.account-content {
  width: 100%;
  max-width: 69rem;
  margin-inline: auto;
  padding-inline: var(--page-padding);
}

.account-bar-content,
.account-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-3);
}

.account-bar-content {
  justify-content: space-between;
  min-height: 4rem;
  padding-block: var(--space-2);
}

.account-actions {
  justify-content: flex-end;
}

.account-brand {
  color: var(--color-heading);
  font-size: 1rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.account-content {
  flex: 1;
  padding-block: var(--space-6);
}

.is-centered .account-content {
  display: grid;
  place-items: center;
  padding-block: clamp(var(--space-5), 7vw, 4rem);
}

@media (width < 32rem) {
  .account-bar-content,
  .account-actions {
    gap: var(--space-2);
  }

  .account-layout:not(.is-centered) .account-actions {
    justify-content: flex-start;
  }
}
</style>
