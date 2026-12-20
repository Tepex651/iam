<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  getApplication, updateApplication, validateApplicationName, type ApplicationDetail, type ApplicationSettings,
} from '@/api/applications'
import { ApiError, formErrors, getErrorMessage } from '@/api/client'
import AdminFeedback from '@/components/admin/AdminFeedback.vue'
import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'
import AdminStatusBadge from '@/components/admin/AdminStatusBadge.vue'
import ApplicationCredentialsDialog from '@/components/admin/ApplicationCredentialsDialog.vue'

const props = defineProps<{ clientId: string; sessionError?: string }>()
const route = useRoute()
const router = useRouter()
const dateFormatter = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

const application = ref<ApplicationDetail>()
const clientIdField = ref<HTMLElement>()
const nameInput = ref<HTMLInputElement>()
const name = ref('')
const enabled = ref(false)
const loading = ref(true)
const loadError = ref('')
const reload = ref(0)
const saving = ref(false)
const saveError = ref('')
const nameError = ref('')
const notice = ref('')
const copyNotice = ref('')
const rotating = ref(false)
let activeLoad: AbortSignal | undefined

const changed = computed(() => {
  const current = application.value
  return current && (name.value.trim() !== current.client_name || enabled.value !== current.enabled)
})

function setApplication(result: ApplicationDetail) {
  application.value = result
  name.value = result.client_name
  enabled.value = result.enabled
}

async function retry() {
  const path = route.fullPath
  const failure = await router.replace({ path: route.path, query: route.query, hash: route.hash, force: true })
  if (!failure && route.fullPath === path) reload.value++
}

watch([() => props.clientId, () => props.sessionError, reload], async ([id, sessionError], _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  const { signal } = controller
  activeLoad = signal
  application.value = undefined
  loadError.value = ''
  saveError.value = ''
  nameError.value = ''
  notice.value = ''
  copyNotice.value = ''
  saving.value = false
  rotating.value = false
  loading.value = !sessionError
  if (sessionError) return

  try {
    const result = await getApplication(id, signal)
    if (!signal.aborted) setApplication(result)
  } catch (cause) {
    if (!signal.aborted) {
      loadError.value = cause instanceof ApiError && cause.status === 404
        ? 'Application not found.'
        : getErrorMessage(cause, 'Unable to load the application.')
    }
  } finally {
    if (!signal.aborted) loading.value = false
  }
}, { immediate: true })

async function save() {
  const current = application.value
  const signal = activeLoad
  if (!current || !signal || signal.aborted || !changed.value || saving.value || rotating.value) return

  notice.value = ''
  saveError.value = ''
  const clientName = name.value.trim()
  nameError.value = validateApplicationName(clientName)
  if (nameError.value) {
    nameInput.value?.focus()
    return
  }

  const changes: Partial<ApplicationSettings> = {}
  if (clientName !== current.client_name) changes.client_name = clientName
  if (enabled.value !== current.enabled) changes.enabled = enabled.value
  saving.value = true
  try {
    const result = await updateApplication(current.client_id, changes)
    if (signal.aborted) return
    setApplication(result)
    notice.value = 'Changes saved.'
  } catch (cause) {
    if (signal.aborted) return
    const errors = formErrors(cause, ['client_name'], 'Unable to save the application.')
    nameError.value = errors.fields.client_name ?? ''
    saveError.value = errors.message
    if (nameError.value) {
      saving.value = false
      await nextTick()
      if (!signal.aborted) nameInput.value?.focus()
    }
  } finally {
    if (!signal.aborted) saving.value = false
  }
}

async function copyClientId() {
  const id = application.value?.client_id
  const signal = activeLoad
  if (!id || !signal || signal.aborted) return
  copyNotice.value = ''
  try {
    await navigator.clipboard.writeText(id)
    if (!signal.aborted) copyNotice.value = 'Client ID copied.'
  } catch {
    if (signal.aborted) return
    const selection = window.getSelection()
    if (selection && clientIdField.value) {
      const range = document.createRange()
      range.selectNodeContents(clientIdField.value)
      selection.removeAllRanges()
      selection.addRange(range)
    }
    copyNotice.value = 'Clipboard unavailable. Copy the client ID manually.'
  }
}

function onRotated(updatedAt: string) {
  if (application.value) {
    application.value = { ...application.value, updated_at: updatedAt }
    notice.value = 'Client secret rotated.'
  }
}
</script>

<template>
  <div>
    <AdminPageHeading :title="application?.client_name ?? 'Application'">
      <template #back>
        <RouterLink class="back-link" :to="{ name: 'admin-applications', query: route.query }">← Applications</RouterLink>
      </template>
      <template v-if="application" #status>
        <AdminStatusBadge :positive="application.enabled">{{ application.enabled ? 'Enabled' : 'Disabled' }}</AdminStatusBadge>
      </template>
    </AdminPageHeading>

    <div v-if="sessionError || loadError || loading" class="admin-panel">
      <AdminFeedback v-if="sessionError || loadError" state="error" :message="sessionError || loadError">
        <template #actions>
          <button class="button" type="button" @click="retry">Retry</button>
        </template>
      </AdminFeedback>
      <AdminFeedback v-else state="loading" message="Loading application…" />
    </div>

    <div v-else-if="application" class="application-layout">
      <p v-if="notice" class="notice" role="status">{{ notice }}</p>

      <section class="admin-panel application-panel" aria-labelledby="application-settings-title">
        <h2 id="application-settings-title">General settings</h2>
        <form class="settings-form" @submit.prevent="save">
          <div class="form-field name-field">
            <label for="application-name">Application name</label>
            <input
              id="application-name"
              ref="nameInput"
              v-model="name"
              :disabled="saving"
              :aria-invalid="nameError ? true : undefined"
              :aria-describedby="nameError ? 'application-name-error' : undefined"
              required
              @input="nameError = ''"
            >
            <p v-if="nameError" id="application-name-error" class="text-error">{{ nameError }}</p>
          </div>
          <p v-if="saveError" class="text-error" role="alert">{{ saveError }}</p>
          <div class="action-row">
            <label class="enabled-field">
              <input v-model="enabled" type="checkbox" role="switch" :disabled="saving"> Enabled
            </label>
            <button class="button button--primary" :disabled="!changed || saving" type="submit">
              {{ saving ? 'Saving…' : 'Save changes' }}
            </button>
          </div>
        </form>
        <dl class="application-dates">
          <div>
            <dt>Created</dt>
            <dd><time :datetime="application.created_at">{{ dateFormatter.format(new Date(application.created_at)) }}</time></dd>
          </div>
          <div>
            <dt>Last updated</dt>
            <dd><time :datetime="application.updated_at">{{ dateFormatter.format(new Date(application.updated_at)) }}</time></dd>
          </div>
        </dl>
      </section>

      <section class="admin-panel application-panel" aria-labelledby="application-credentials-title">
        <h2 id="application-credentials-title">Credentials</h2>
        <div class="action-row">
          <dl>
            <dt>Client ID</dt>
            <dd><code ref="clientIdField">{{ application.client_id }}</code></dd>
          </dl>
          <button class="button" type="button" aria-label="Copy client ID" @click="copyClientId">Copy</button>
        </div>
        <p v-if="copyNotice" class="secondary" role="status">{{ copyNotice }}</p>
        <div class="action-row separated">
          <div>
            <h3>Client secret</h3>
            <p class="secondary">Rotating the secret invalidates the previous one.</p>
          </div>
          <button class="button button--danger" type="button" :disabled="saving" @click="rotating = true">
            Rotate secret
          </button>
        </div>
      </section>

      <ApplicationCredentialsDialog
        v-if="rotating"
        :application="{ id: application.client_id, name: application.client_name }"
        @rotated="onRotated"
        @close="rotating = false"
      />
    </div>
  </div>
</template>

<style scoped>
.back-link {
  display: inline-block;
  margin-bottom: var(--space-2);
  color: var(--color-info);
  font-size: var(--font-size-secondary);
}

.application-layout,
.application-panel,
.settings-form {
  display: grid;
  gap: var(--space-4);
}

.application-panel {
  padding: var(--space-5);
}

h2 {
  font-size: var(--font-size-section-title);
  font-weight: 600;
}

h3 {
  font-size: inherit;
  font-weight: 600;
}

.name-field {
  max-width: 24rem;
}

.action-row,
.enabled-field {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-2) var(--space-3);
}

.action-row {
  justify-content: space-between;
}

.enabled-field {
  width: fit-content;
}

.enabled-field input {
  accent-color: var(--color-action-background);
}

.application-dates,
.separated {
  padding-top: var(--space-3);
  border-top: 1px solid var(--color-border);
}

.application-dates {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 11rem), 1fr));
  gap: var(--space-3);
}

dt,
.secondary {
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.notice {
  color: var(--color-success);
}
</style>
