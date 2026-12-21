<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRouter } from 'vue-router'

import { getRole, listPermissions, saveRole, type Permission, type Role } from '@/api/accessManagement'
import { formErrors, getErrorMessage } from '@/api/client'
import AdminFeedback from '@/components/admin/AdminFeedback.vue'
import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'
import AdminPagination from '@/components/admin/AdminPagination.vue'
import CreatePermissionDialog from '@/components/admin/CreatePermissionDialog.vue'
import { useAccessPage } from '@/composables/useAccessPage'

const props = defineProps<{ roleId?: string; sessionError?: string }>()
const router = useRouter()
const rolesLocation = { name: 'admin-roles' }
const role = shallowRef<Role>()
const roleLoading = ref(false)
const loadError = ref('')
const roleRevision = ref(0)
const name = ref('')
const description = ref('')
const selected = ref<string[]>([])
const search = ref('')
const creatingPermission = ref(false)
const saving = ref(false)
const saveError = ref('')
const fieldErrors = ref<Partial<Record<'name' | 'description', string>>>({})
const editable = computed(() => !props.roleId || role.value?.editable === true)
const title = computed(() => !props.roleId ? 'Create role' : editable.value ? 'Edit role' : 'Role details')
const sortedSelection = computed(() => [...selected.value].sort())
const dirty = computed(() =>
  name.value !== (role.value?.name ?? '')
  || description.value !== (role.value?.description ?? '')
  || sortedSelection.value.join('\0') !== [...(role.value?.permissions ?? [])].sort().join('\0'),
)

function fillDraft(value?: Role) {
  role.value = value
  name.value = value?.name ?? ''
  description.value = value?.description ?? ''
  selected.value = value?.permissions ?? []
}

watch([() => props.roleId, () => props.sessionError, roleRevision], async ([id, sessionError], _, onCleanup) => {
  fillDraft()
  loadError.value = ''
  roleLoading.value = Boolean(id && !sessionError)
  if (!id || sessionError) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  try {
    fillDraft(await getRole(id, controller.signal))
  } catch (cause) {
    if (!controller.signal.aborted) loadError.value = getErrorMessage(cause, 'Unable to load the role.')
  } finally {
    if (!controller.signal.aborted) roleLoading.value = false
  }
}, { immediate: true })

const catalogue = useAccessPage(
  (limit, offset, signal) => {
    if (props.sessionError || !editable.value) return
    return listPermissions({ limit, offset, signal, search: search.value.trim() })
  },
  'Unable to load permissions.',
)
const { page, limit, offset, loading, error, result, reload } = catalogue
const groups = computed(() => {
  const items = new Map<string, Permission[]>()
  for (const permission of result.value.data) {
    const resource = permission.code.split(':')[0] ?? ''
    const permissions = items.get(resource) ?? []
    permissions.push(permission)
    items.set(resource, permissions)
  }
  return items
})
watch(search, () => { page.value = 1 }, { flush: 'sync' })

function canLeave() {
  return !saving.value && (!dirty.value || window.confirm('Discard unsaved role changes?'))
}
onBeforeRouteLeave(canLeave)
onBeforeRouteUpdate(canLeave)

watch(() => dirty.value || saving.value, (protect, _, onCleanup) => {
  if (!protect) return
  function confirmUnload(event: BeforeUnloadEvent) {
    event.preventDefault()
    event.returnValue = true
  }
  window.addEventListener('beforeunload', confirmUnload)
  onCleanup(() => window.removeEventListener('beforeunload', confirmUnload))
}, { flush: 'sync' })

function closePermission(permission?: Permission) {
  creatingPermission.value = false
  if (!permission) return
  if (!selected.value.includes(permission.code)) selected.value = [...selected.value, permission.code]
  reload()
}

async function submit() {
  if (saving.value || !editable.value) return
  const roleName = name.value.trim()
  saveError.value = ''
  fieldErrors.value = {}
  if (!roleName) {
    fieldErrors.value.name = 'Enter a role name.'
    return
  }

  saving.value = true
  try {
    const saved = await saveRole(props.roleId, {
      name: roleName,
      description: description.value.trim(),
      permissions: sortedSelection.value,
    })
    fillDraft(saved)
  } catch (cause) {
    const errors = formErrors(cause, ['name', 'description'], 'Unable to save the role.')
    fieldErrors.value = errors.fields
    saveError.value = errors.message
    return
  } finally {
    saving.value = false
  }
  await router.push(rolesLocation)
}
</script>

<template>
  <div>
    <AdminPageHeading :title="title">
      <template #back><RouterLink :to="rolesLocation" class="back-link">‹ Roles</RouterLink></template>
    </AdminPageHeading>

    <div v-if="sessionError || loadError || roleLoading" class="admin-panel">
      <AdminFeedback v-if="sessionError || loadError" state="error" :message="sessionError || loadError">
        <template #actions>
          <button class="button" type="button" @click="sessionError ? $router.go(0) : roleRevision++">Retry</button>
        </template>
      </AdminFeedback>
      <AdminFeedback v-else state="loading" message="Loading role…" />
    </div>

    <form v-else @submit.prevent="submit">
      <div class="admin-panel role-fields">
        <div class="form-field">
          <label for="role-name">Role name</label>
          <input id="role-name" v-model="name" required maxlength="50" :readonly="!editable" :disabled="saving"
            :aria-invalid="Boolean(fieldErrors.name)" :aria-describedby="fieldErrors.name ? 'role-name-error' : undefined"
            @input="fieldErrors.name = undefined">
          <p v-if="fieldErrors.name" id="role-name-error" class="text-error">{{ fieldErrors.name }}</p>
        </div>
        <div class="form-field">
          <label for="role-description">Description <span class="secondary">(optional)</span></label>
          <input id="role-description" v-model="description" maxlength="255" :readonly="!editable" :disabled="saving"
            :aria-invalid="Boolean(fieldErrors.description)"
            :aria-describedby="fieldErrors.description ? 'role-description-error' : undefined"
            @input="fieldErrors.description = undefined">
          <p v-if="fieldErrors.description" id="role-description-error" class="text-error">{{ fieldErrors.description }}</p>
        </div>
        <p v-if="!editable" class="secondary">Built-in roles are read-only.</p>
      </div>

      <section class="role-permissions" aria-labelledby="role-permissions-title">
        <h2 id="role-permissions-title">Permissions</h2>
        <div v-if="editable" class="permission-controls">
          <div class="form-field search-field">
            <input v-model="search" type="search" maxlength="255" aria-label="Search permissions" placeholder="Search permissions…">
          </div>
          <button class="button" type="button" :disabled="saving" @click="creatingPermission = true">Create permission</button>
        </div>

        <div class="admin-panel permission-panel" :class="{ 'is-read-only': !editable }">
          <div v-if="editable" class="choices">
            <AdminFeedback v-if="error" state="error" :message="error">
              <template #actions><button class="button" type="button" @click="reload">Retry</button></template>
            </AdminFeedback>
            <AdminFeedback v-else-if="loading" state="loading" message="Loading permissions…" />
            <AdminFeedback v-else-if="!groups.size" state="empty"
              :message="search.trim() ? 'No permissions match your search.' : 'No permissions yet.'" />
            <template v-else>
              <details v-for="[resource, permissions] in groups" :key="resource" open>
                <summary>{{ resource }}</summary>
                <label v-for="permission in permissions" :key="permission.id" class="permission-option">
                  <input v-model="selected" type="checkbox" :value="permission.code" :disabled="saving"
                    :aria-label="permission.code"
                    :aria-describedby="permission.description ? `role-permission-${permission.id}` : undefined">
                  <span>{{ permission.code }}
                    <span v-if="permission.description" :id="`role-permission-${permission.id}`" class="secondary option-description">
                      {{ permission.description }}
                    </span>
                  </span>
                </label>
              </details>
              <AdminPagination v-if="result.count > limit" label="Permission pages" :first="offset + 1"
                :last="offset + result.data.length" :total="result.count">
                <button class="button" type="button" :disabled="page === 1 || loading" @click="page--">Previous</button>
                <button class="button" type="button" :disabled="offset + result.data.length >= result.count || loading" @click="page++">Next</button>
              </AdminPagination>
            </template>
          </div>
          <div class="selection">
            <h3 v-if="editable">Selected ({{ selected.length }})</h3>
            <ul v-if="selected.length">
              <li v-for="code in sortedSelection" :key="code">{{ code }}</li>
            </ul>
            <p v-else class="secondary">{{ editable ? 'No permissions selected.' : 'No permissions assigned to this role.' }}</p>
          </div>
        </div>
      </section>

      <p v-if="saveError" class="text-error save-error" role="alert">{{ saveError }}</p>
      <div v-if="editable" class="form-actions">
        <button class="button" type="button" :disabled="saving" @click="router.push(rolesLocation)">Cancel</button>
        <button class="button button--primary" type="submit" :disabled="saving">
          {{ saving ? 'Saving…' : roleId ? 'Save changes' : 'Create role' }}
        </button>
      </div>
    </form>

    <CreatePermissionDialog v-if="creatingPermission" for-role @close="closePermission" />
  </div>
</template>

<style scoped>
.back-link {
  display: inline-block;
  margin-bottom: var(--space-2);
  color: var(--color-info);
}

.role-fields,
.selection {
  padding: var(--space-4);
}

.role-fields,
.role-permissions {
  display: grid;
  gap: var(--space-4);
}

.role-permissions,
.form-actions,
.save-error {
  margin-top: var(--space-5);
}

h2 {
  font-size: var(--font-size-section-title);
  font-weight: 650;
}

h3,
summary {
  font-weight: 600;
}

.secondary {
  color: var(--color-text-muted);
}

.permission-controls,
.form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}

.permission-controls {
  justify-content: space-between;
}

.search-field {
  flex: 1 1 14rem;
  max-width: 36rem;
}

.permission-panel {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
  overflow-wrap: anywhere;
}

.permission-panel.is-read-only {
  display: block;
}

.selection {
  border-inline-start: 1px solid var(--color-border);
  background: var(--color-background-soft);
}

.is-read-only .selection {
  border: none;
  background: var(--color-surface);
}

.selection :is(ul, p) {
  margin-top: var(--space-2);
}

.selection ul {
  list-style: none;
  padding: 0;
}

.selection li + li {
  margin-top: var(--space-1);
}

details {
  padding: var(--space-3) var(--space-4);
}

details + details {
  border-top: 1px solid var(--color-border);
}

summary {
  cursor: pointer;
  padding-block: var(--space-1);
}

.permission-option {
  display: flex;
  align-items: flex-start;
  gap: var(--space-3);
  min-height: var(--control-height);
  padding: var(--space-2);
}

.permission-option input {
  width: 1rem;
  height: 1rem;
  flex: 0 0 auto;
  margin-top: var(--space-1);
  accent-color: var(--color-primary);
}

.option-description {
  display: block;
  font-size: var(--font-size-secondary);
}

.form-actions { justify-content: flex-end; }

@media (width < 45rem) {
  .permission-panel { grid-template-columns: minmax(0, 1fr); }
  .selection {
    border-inline-start: 0;
    border-top: 1px solid var(--color-border);
  }
}
</style>
