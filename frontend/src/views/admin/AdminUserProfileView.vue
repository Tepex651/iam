<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  assignableRoles, getAdminUser, updateAdminUserActive, updateAdminUserRole,
  type AdminUser, type AssignableRole,
} from '@/api/adminUsers'
import { ApiError, getErrorMessage } from '@/api/client'
import AdminFeedback from '@/components/admin/AdminFeedback.vue'
import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'
import AdminStatusBadge from '@/components/admin/AdminStatusBadge.vue'

type AccountChange = { type: 'role'; role: AssignableRole } | { type: 'activity'; active: boolean }

const props = defineProps<{ userId: string; viewerId?: string; sessionError?: string }>()
const route = useRoute()
const router = useRouter()
const dateFormatter = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
const roleLabels: Record<AssignableRole, string> = { admin: 'Administrator', user: 'User' }

const user = ref<AdminUser | null>(null)
const role = ref<AssignableRole | ''>('')
const loading = ref(true)
const loadError = ref('')
const reload = ref(0)
const notice = ref('')
const noticeElement = ref<HTMLElement>()
const dialog = ref<HTMLDialogElement>()
const change = ref<AccountChange | null>(null)
const saving = ref(false)
const actionError = ref('')
let profileLoad: AbortController | undefined

const ownAccount = computed(() => props.viewerId === props.userId)
const canChangeRole = computed(() => Boolean(role.value && role.value !== user.value?.role))
const confirmationTitle = computed(() => {
  const action = change.value
  if (action?.type === 'activity') return action.active ? 'Activate account' : 'Deactivate account'
  return 'Change role'
})
const consequence = computed(() => {
  const action = change.value
  if (!action) return ''
  if (action.type === 'role') {
    if (action.role === 'admin') return 'This account will gain access to IAM administration.'
    return ownAccount.value
      ? 'You will lose access to IAM administration and return to your own profile.'
      : 'This account will have the User role and no administrator access.'
  }
  if (action.active) return 'This account will be eligible to sign in again.'
  return ownAccount.value
    ? 'You will lose access to IAM and return to the sign-in page.'
    : 'This account will no longer be able to sign in or access authenticated IAM pages.'
})

watch([() => props.userId, () => props.sessionError, reload], async ([id, sessionError], [previousId], onCleanup) => {
  const controller = new AbortController()
  profileLoad = controller
  onCleanup(() => controller.abort())
  const { signal } = controller

  if (id !== previousId || sessionError) {
    dialog.value?.close()
    resetConfirmation()
    saving.value = false
    notice.value = ''
  }
  user.value = null
  role.value = ''
  loadError.value = ''
  loading.value = !sessionError
  if (sessionError) return

  try {
    const result = await getAdminUser(id, signal)
    if (signal.aborted) return
    user.value = result
    role.value = assignableRoles.find(option => option === result.role) ?? ''
  } catch (error) {
    if (!signal.aborted) loadError.value = getErrorMessage(error, 'Unable to load the user profile.')
  } finally {
    if (!signal.aborted) loading.value = false
  }
}, { immediate: true })

async function retry() {
  const path = route.fullPath
  const failure = await router.replace({ path: route.path, query: route.query, hash: route.hash, force: true })
  if (!failure && route.fullPath === path) reload.value++
}

function formatDate(value: string) {
  return dateFormatter.format(new Date(value))
}

async function confirmChange(action: AccountChange) {
  if (!props.viewerId || !user.value || saving.value) return
  const activeProfile = profileLoad
  change.value = action
  actionError.value = ''
  await nextTick()
  if (activeProfile?.signal.aborted || dialog.value?.open) return
  dialog.value?.showModal()
}

function confirmRole() {
  if (role.value && canChangeRole.value) void confirmChange({ type: 'role', role: role.value })
}

function dismissConfirmation() {
  if (!saving.value) dialog.value?.close()
}

function resetConfirmation() {
  if (dialog.value?.open) return
  change.value = null
  actionError.value = ''
}

async function applyChange() {
  const target = user.value
  const action = change.value
  const viewerId = props.viewerId
  const signal = profileLoad?.signal
  if (!target || !action || !viewerId || !signal || signal.aborted || saving.value) return
  saving.value = true
  actionError.value = ''
  notice.value = ''

  try {
    if (action.type === 'role') {
      await updateAdminUserRole(target.id, action.role)
    } else {
      await updateAdminUserActive(target.id, action.active)
    }
  } catch (error) {
    if (signal.aborted) return
    if (error instanceof ApiError && error.code === 'invalid_session') {
      saving.value = false
      dialog.value?.close()
      await retry()
      if (route.name === 'admin-user-details' && route.params.userId === target.id && route.meta.profile?.is_admin) {
        notice.value = 'Session restored. Review and confirm the change again.'
      }
    } else {
      actionError.value = getErrorMessage(error, 'Unable to save the account change.')
    }
    return
  } finally {
    if (!signal.aborted) saving.value = false
  }

  if (!signal.aborted) {
    dialog.value?.close()
    notice.value = action.type === 'role' ? 'Role changed.' : action.active ? 'Account activated.' : 'Account deactivated.'
  }

  const current = router.currentRoute.value
  if (target.id === viewerId && current.meta.profile?.id === viewerId) {
    await router.replace({ path: current.path, query: current.query, hash: current.hash, force: true })
  }
  if (!signal.aborted) {
    reload.value++
    await nextTick()
    noticeElement.value?.focus()
  }
}
</script>

<template>
  <div>
    <AdminPageHeading :title="user?.username ?? 'User profile'">
      <template #back>
        <RouterLink class="back-link" :to="{ name: 'admin-users', query: route.query }">Back to users</RouterLink>
      </template>
    </AdminPageHeading>

    <p v-if="notice" ref="noticeElement" class="notice" role="status" tabindex="-1">{{ notice }}</p>
    <AdminFeedback v-if="sessionError || loadError" class="admin-panel" state="error" :message="sessionError || loadError">
      <template #actions>
        <button class="button" type="button" @click="retry">Retry</button>
      </template>
    </AdminFeedback>
    <AdminFeedback v-else-if="loading" class="admin-panel" state="loading" message="Loading user…" />
    <div v-else-if="user" class="profile-layout">
      <section class="admin-panel profile-panel" aria-labelledby="overview-title">
        <h2 id="overview-title">Overview</h2>
        <dl class="profile-details">
          <div><dt>Email</dt><dd>{{ user.email }}</dd></div>
          <div><dt>Role</dt><dd>{{ user.role ?? 'Unassigned' }}</dd></div>
          <div>
            <dt>Status</dt>
            <dd><AdminStatusBadge :positive="user.active">{{ user.active ? 'Active' : 'Inactive' }}</AdminStatusBadge></dd>
          </div>
          <div>
            <dt>Last login</dt>
            <dd>
              <time v-if="user.last_login_at" :datetime="user.last_login_at">{{ formatDate(user.last_login_at) }}</time>
              <template v-else>Never</template>
            </dd>
          </div>
          <div><dt>Created</dt><dd><time :datetime="user.created_at">{{ formatDate(user.created_at) }}</time></dd></div>
          <div><dt>User ID</dt><dd>{{ user.id }}</dd></div>
        </dl>
      </section>

      <section v-if="viewerId" class="admin-panel profile-panel" aria-labelledby="account-access-title">
        <h2 id="account-access-title">Account access</h2>
        <form class="role-form" @submit.prevent="confirmRole">
          <div class="form-field">
            <label for="assigned-role">Role</label>
            <select id="assigned-role" v-model="role" :disabled="saving">
              <option value="" disabled>Choose a role</option>
              <option v-for="option in assignableRoles" :key="option" :value="option">{{ roleLabels[option] }}</option>
            </select>
          </div>
          <button class="button button--primary" type="submit" :disabled="saving || !canChangeRole">Change role</button>
        </form>
        <div class="activity-action">
          <button
            class="button"
            :class="{ 'button--danger': user.active }"
            type="button"
            :disabled="saving"
            @click="confirmChange({ type: 'activity', active: !user.active })"
          >{{ user.active ? 'Deactivate account' : 'Activate account' }}</button>
        </div>
      </section>
    </div>

    <dialog
      ref="dialog"
      class="confirm-dialog"
      aria-labelledby="account-confirm-title"
      aria-describedby="account-confirm-description"
      @cancel="saving && $event.preventDefault()"
      @close="resetConfirmation"
      @click.self="dismissConfirmation"
    >
      <div v-if="change && user" class="confirm-content">
        <h2 id="account-confirm-title">{{ confirmationTitle }}</h2>
        <div id="account-confirm-description">
          <p><strong>{{ user.username }}</strong> ({{ user.email }})</p>
          <p v-if="change.type === 'role'">New role: {{ roleLabels[change.role] }}</p>
          <p>{{ consequence }}</p>
        </div>
        <p v-if="actionError" class="text-error" role="alert">{{ actionError }}</p>
        <div class="confirm-actions">
          <button class="button" type="button" :disabled="saving" autofocus @click="dismissConfirmation">Cancel</button>
          <button
            class="button"
            :class="change.type === 'activity' && !change.active ? 'button--danger' : 'button--primary'"
            type="button"
            :disabled="saving"
            @click="applyChange"
          >{{ saving ? 'Saving…' : 'Confirm change' }}</button>
        </div>
      </div>
    </dialog>
  </div>
</template>

<style scoped>
.back-link {
  display: inline-block;
  margin-bottom: var(--space-2);
  padding: 0;
  font-size: var(--font-size-secondary);
}

.notice {
  margin-bottom: var(--space-4);
  color: var(--color-success);
}

.profile-layout {
  display: grid;
  align-items: start;
  gap: var(--space-4);
}

.profile-panel {
  display: grid;
  gap: var(--space-4);
  padding: var(--space-5);
}

h2 {
  color: var(--color-heading);
  font-size: var(--font-size-section-title);
  font-weight: 600;
}

.profile-details {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 11rem), 1fr));
  gap: var(--space-5);
  overflow-wrap: anywhere;
}

.profile-details dt {
  margin-bottom: var(--space-1);
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
  font-weight: 600;
}

.role-form {
  display: grid;
  gap: var(--space-3);
}

.activity-action {
  padding-top: var(--space-4);
  border-top: 1px solid var(--color-border);
}

.confirm-dialog {
  width: min(28rem, calc(100% - 2rem));
  max-height: calc(100% - 2rem);
  margin: auto;
  padding: 0;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-panel);
  background: var(--color-surface);
  color: var(--color-text);
}

.confirm-dialog::backdrop {
  background: var(--color-backdrop);
}

.confirm-content {
  display: grid;
  gap: var(--space-4);
  padding: var(--space-5);
  overflow-wrap: anywhere;
}

.confirm-content p + p {
  margin-top: var(--space-2);
}

.confirm-content strong {
  font-weight: 600;
}

.confirm-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-2);
}

@container admin-content (min-width: 50rem) {
  .profile-layout {
    grid-template-columns: minmax(0, 1fr) minmax(15rem, 0.55fr);
  }
}
</style>
