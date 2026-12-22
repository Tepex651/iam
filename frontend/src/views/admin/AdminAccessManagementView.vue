<script setup lang="ts">
import { ref, watch } from 'vue'

import { listPermissionResources, listPermissions, listRoles, type Permission, type Role } from '@/api/accessManagement'
import { getErrorMessage } from '@/api/client'
import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'
import AdminPagination from '@/components/admin/AdminPagination.vue'
import AdminTable from '@/components/admin/AdminTable.vue'
import CreatePermissionDialog from '@/components/admin/CreatePermissionDialog.vue'
import { useAccessPage } from '@/composables/useAccessPage'

const props = defineProps<{ tab: 'roles' | 'permissions'; sessionError?: string }>()
const search = ref('')
const resource = ref('')
const resources = ref<string[]>([])
const resourcesError = ref('')
const resourcesRevision = ref(0)
const creating = ref(false)
const notice = ref('')

const { page, limit, offset, loading, result, error, reload } = useAccessPage<Role | Permission>(
  (limit, offset, signal) => {
    if (props.sessionError) return
    const options = { limit, offset, signal, search: search.value.trim() }
    return props.tab === 'roles' ? listRoles(options) : listPermissions({ ...options, resource: resource.value })
  },
  'Unable to load access management.',
)

watch([search, resource], () => { page.value = 1 }, { flush: 'sync' })
watch(() => props.tab, () => {
  search.value = ''
  resource.value = ''
  page.value = 1
  notice.value = ''
  creating.value = false
}, { flush: 'sync' })

watch([() => props.tab, () => props.sessionError, resourcesRevision], async ([tab, sessionError], _, onCleanup) => {
  if (tab !== 'permissions' || sessionError) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  resourcesError.value = ''
  try {
    resources.value = await listPermissionResources(controller.signal)
  } catch (cause) {
    if (!controller.signal.aborted) resourcesError.value = getErrorMessage(cause, 'Unable to load resources.')
  }
}, { immediate: true })

function closePermission(permission?: Permission, created?: boolean) {
  creating.value = false
  if (!permission) return

  if (created) {
    notice.value = `Created ${permission.code}.`
    if (resource.value && resource.value !== permission.code.split(':')[0]) resource.value = ''
    if (!permission.code.toLowerCase().includes(search.value.trim().toLowerCase())) search.value = ''
  } else {
    search.value = permission.code
    resource.value = ''
    notice.value = ''
  }
  page.value = 1
  reload()
  resourcesRevision.value++
}
</script>

<template>
  <div>
    <AdminPageHeading title="Access Management">
      <template v-if="!loading && !error && !sessionError" #actions>
        <RouterLink v-if="tab === 'roles'" class="button button--primary" :to="{ name: 'admin-role-create' }">Create role</RouterLink>
        <button v-else class="button button--primary" type="button" @click="creating = true">Create permission</button>
      </template>
    </AdminPageHeading>

    <nav class="access-tabs" aria-label="Access management">
      <RouterLink :to="{ name: 'admin-roles' }">Roles</RouterLink>
      <RouterLink :to="{ name: 'admin-permissions' }">Permissions</RouterLink>
    </nav>

    <div v-if="!error && !sessionError" class="list-controls">
      <div class="form-field search-field">
        <input v-model="search" type="search" maxlength="255"
          :aria-label="`Search ${tab}`" :placeholder="`Search ${tab}…`">
      </div>
      <div v-if="tab === 'permissions'" class="form-field">
        <select v-model="resource" aria-label="Filter by resource" :disabled="Boolean(sessionError)">
          <option value="">Resource: All</option>
          <option v-for="item in resources" :key="item" :value="item">Resource: {{ item }}</option>
        </select>
      </div>
    </div>
    <p v-if="tab === 'permissions' && !error && !sessionError && resourcesError" class="list-message" role="status">
      {{ resourcesError }}
      <button class="button" type="button" @click="resourcesRevision++">Retry resources</button>
    </p>
    <p v-if="notice" class="list-message" role="status">{{ notice }}</p>

    <AdminTable :label="tab === 'roles' ? 'Role list' : 'Permission list'" :loading="loading"
      :empty="!result.data.length" :error="sessionError || error" :loading-message="`Loading ${tab}…`"
      :empty-message="search.trim() || resource ? `No ${tab} match your filters.` : `No ${tab} yet.`"
      @retry="sessionError ? $router.go(0) : reload()">
      <thead>
        <tr v-if="tab === 'roles'">
          <th scope="col">Role</th>
          <th scope="col">Description</th>
          <th scope="col">Permissions</th>
        </tr>
        <tr v-else>
          <th scope="col">Code</th>
          <th scope="col">Resource</th>
          <th scope="col">Action</th>
          <th scope="col">Description</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in result.data" :key="item.id">
          <template v-if="'name' in item">
            <th scope="row">
              <RouterLink class="role-link" :to="{ name: 'admin-role-detail', params: { roleId: item.id } }">{{ item.name }}</RouterLink>
            </th>
            <td>{{ item.description || '—' }}</td>
            <td>
              <ul v-if="item.permissions.length" class="permission-codes" aria-label="Role permissions">
                <li v-for="code in item.permissions" :key="code">{{ code }}</li>
              </ul>
              <span v-else>—</span>
            </td>
          </template>
          <template v-else>
            <th scope="row">{{ item.code }}</th>
            <td>{{ item.code.split(':')[0] }}</td>
            <td>{{ item.code.slice(item.code.indexOf(':') + 1) }}</td>
            <td>{{ item.description || '—' }}</td>
          </template>
        </tr>
      </tbody>
      <template v-if="result.count > limit" #pagination>
        <AdminPagination :label="`Pages for ${tab}`" :first="offset + 1" :last="offset + result.data.length" :total="result.count">
          <button class="button" type="button" :disabled="page === 1 || loading" @click="page--">Previous</button>
          <button class="button" type="button" :disabled="offset + result.data.length >= result.count || loading" @click="page++">Next</button>
        </AdminPagination>
      </template>
    </AdminTable>
    <CreatePermissionDialog v-if="creating" @close="closePermission" />
  </div>
</template>

<style scoped>
.access-tabs {
  display: flex;
  gap: var(--space-3);
  border-bottom: 1px solid var(--color-border);
  margin-bottom: var(--space-5);
}

.access-tabs a {
  display: flex;
  min-height: var(--control-height);
  align-items: center;
  padding-inline: var(--space-3);
  border-bottom: 2px solid transparent;
  color: var(--color-text-muted);
  font-weight: 600;
  text-decoration: none;
}

.access-tabs a.router-link-exact-active {
  border-bottom-color: var(--color-primary);
  color: var(--color-info);
}

a.button--primary:hover {
  background: var(--color-action-hover-background);
}

.list-controls {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  margin-bottom: var(--space-5);
}

.search-field {
  flex: 1 1 14rem;
  max-width: 24rem;
}

.list-controls select {
  max-width: min(16rem, 75vw);
}

.list-message {
  margin-bottom: var(--space-3);
}

.role-link {
  color: var(--color-text);
  font-weight: 600;
  text-underline-offset: 0.15em;
  text-decoration: none;
}

.role-link:is(:hover, :focus-visible) {
  text-decoration: underline;
}

.permission-codes {
  margin: 0;
  padding: 0;
  list-style: none;
}

tbody :is(td, th) {
  vertical-align: top;
  overflow-wrap: anywhere;
}
</style>
