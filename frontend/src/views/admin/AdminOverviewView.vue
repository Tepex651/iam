<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AdminFeedback from '@/components/admin/AdminFeedback.vue'
import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'

defineProps<{ sessionError?: string }>()

const route = useRoute()
const router = useRouter()
const retrying = ref(false)

const actions = [
  {
    route: 'admin-users',
    title: 'Users',
    description: 'Review accounts, assigned roles, and last sign-in.',
  },
  {
    route: 'admin-applications',
    title: 'Applications',
    description: 'View registered applications and their status.',
  },
  {
    route: 'identity-providers',
    title: 'Identity providers',
    description: 'View identity providers, including LDAP directories.',
  },
] as const

async function retry() {
  if (retrying.value) return
  retrying.value = true
  try {
    await router.replace({ path: route.path, query: route.query, hash: route.hash, force: true })
  } finally {
    retrying.value = false
  }
}
</script>

<template>
  <div>
    <AdminPageHeading title="Overview" />

    <AdminFeedback v-if="sessionError" class="overview-panel admin-panel" state="error" :message="sessionError">
      <template #actions>
        <button class="button" type="button" :disabled="retrying" @click="retry">
          {{ retrying ? 'Checking session…' : 'Retry' }}
        </button>
      </template>
    </AdminFeedback>

    <section v-else class="overview-panel admin-panel" aria-labelledby="quick-actions-title">
      <h2 id="quick-actions-title">Quick actions</h2>
      <ul>
        <li v-for="action in actions" :key="action.route">
          <RouterLink class="quick-action" :to="{ name: action.route }">
            <span class="action-copy">
              <span class="action-title">{{ action.title }}</span>
              <span class="action-description">{{ action.description }}</span>
            </span>
            <span class="action-chevron" aria-hidden="true"></span>
          </RouterLink>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.overview-panel {
  max-width: 46rem;
}

.overview-panel h2 {
  padding: var(--space-4) var(--space-5);
  color: var(--color-heading);
  font-size: var(--font-size-section-title);
  font-weight: 600;
}

.overview-panel ul {
  padding: 0;
  list-style: none;
}

.overview-panel li {
  border-top: 1px solid var(--color-border);
}

.quick-action {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-4) var(--space-5);
  outline-offset: -2px;
  text-decoration: none;
}

.action-copy {
  display: grid;
  gap: var(--space-1);
}

.action-title {
  font-weight: 600;
}

.action-description {
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
}

.action-chevron {
  flex: none;
  width: 0.5rem;
  height: 0.5rem;
  margin-inline-end: var(--space-1);
  border-block-start: 2px solid currentColor;
  border-inline-end: 2px solid currentColor;
  transform: rotate(45deg);
}
</style>
