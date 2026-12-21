<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const usersLocation = computed(() => {
  if (route.name === 'admin-user-details') return 'location'
  if (route.name === 'admin-users') return 'page'
})
const applicationsLocation = computed(() => {
  if (route.name === 'admin-application-details') return 'location'
  if (route.name === 'admin-applications') return 'page'
})
const rolesLocation = computed(() => {
  if (route.name === 'admin-roles') return 'page'
  if (route.name === 'admin-permissions' || route.name === 'admin-role-create' || route.name === 'admin-role-detail') return 'location'
})
</script>

<template>
  <nav class="admin-navigation" aria-label="Administration">
    <div class="navigation-group">
      <p>General</p>
      <RouterLink :to="{ name: 'admin-overview' }">Overview</RouterLink>
    </div>
    <div class="navigation-group">
      <p>Identity</p>
      <RouterLink
        :to="{ name: 'admin-users' }"
        :class="{ 'is-current': usersLocation === 'location' }"
        :aria-current="usersLocation"
      >
        Users
      </RouterLink>
      <RouterLink :to="{ name: 'identity-providers' }">Identity providers</RouterLink>
    </div>
    <div class="navigation-group">
      <p>Access management</p>
      <RouterLink
        :to="{ name: 'admin-applications' }"
        :class="{ 'is-current': applicationsLocation === 'location' }"
        :aria-current="applicationsLocation"
      >
        Applications
      </RouterLink>
      <RouterLink
        :to="{ name: 'admin-roles' }"
        :class="{ 'is-current': rolesLocation === 'location' }"
        :aria-current="rolesLocation"
      >Roles &amp; permissions</RouterLink>
    </div>
  </nav>
</template>

<style scoped>
.admin-navigation {
  display: grid;
  gap: var(--space-4);
}

.navigation-group {
  display: grid;
  gap: var(--space-1);
}

.admin-navigation p {
  margin: 0 var(--space-3) var(--space-1);
  color: var(--color-text-muted);
  font-size: var(--font-size-label);
  font-weight: 600;
}

.admin-navigation a {
  display: flex;
  align-items: center;
  min-height: var(--control-height);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-control);
  font-weight: 500;
  text-decoration: none;
}

.admin-navigation a:is(.router-link-exact-active, .is-current) {
  color: var(--color-info);
  background: var(--color-info-background);
  font-weight: 600;
}
</style>
