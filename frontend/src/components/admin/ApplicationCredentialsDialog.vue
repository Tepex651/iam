<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'

import { createApplication, rotateApplicationSecret, validateApplicationName } from '@/api/applications'
import { formErrors } from '@/api/client'

const props = defineProps<{ application?: { id: string; name: string } }>()
const emit = defineEmits<{
  close: [createdId?: string]
  rotated: [updatedAt: string]
}>()

const dialog = ref<HTMLDialogElement>()
const nameInput = ref<HTMLInputElement>()
const title = ref<HTMLElement>()
const secretField = ref<HTMLInputElement>()
const name = ref('')
const enabled = ref(false)
const pending = ref(false)
const error = ref('')
const nameError = ref('')
const issued = ref<{ client_id: string; client_secret: string }>()
const revealed = ref(false)
const copyNotice = ref('')
const navigationBlocked = ref(false)
const protectsSecret = computed(() => pending.value || issued.value !== undefined)
let disposed = false

function allowNavigation() {
  if (!protectsSecret.value) return true
  navigationBlocked.value = true
  return false
}

onBeforeRouteLeave(allowNavigation)
onBeforeRouteUpdate(allowNavigation)

watch(protectsSecret, (protect, _, onCleanup) => {
  if (!protect) {
    navigationBlocked.value = false
    return
  }

  // Also cover browser history entries outside the Vue app and page reloads.
  function confirmUnload(event: BeforeUnloadEvent) {
    event.preventDefault()
    event.returnValue = true
  }

  window.addEventListener('beforeunload', confirmUnload)
  onCleanup(() => window.removeEventListener('beforeunload', confirmUnload))
}, { flush: 'sync' })

onMounted(() => dialog.value?.showModal())
onUnmounted(() => {
  disposed = true
  issued.value = undefined
})

function close() {
  if (pending.value) return
  const createdId = props.application ? undefined : issued.value?.client_id
  if (secretField.value) secretField.value.value = ''
  issued.value = undefined
  revealed.value = false
  dialog.value?.close()
  emit('close', createdId)
}

function onCancel(event: Event) {
  event.preventDefault()
  if (!issued.value) close()
}

async function submit() {
  if (pending.value || issued.value) return
  const clientName = name.value.trim()
  error.value = ''
  nameError.value = props.application ? '' : validateApplicationName(clientName)
  if (nameError.value) {
    nameInput.value?.focus()
    return
  }

  pending.value = true
  try {
    if (props.application) {
      const result = await rotateApplicationSecret(props.application.id)
      if (disposed) return
      issued.value = { client_id: result.client_id, client_secret: result.client_secret }
      emit('rotated', result.updated_at)
    } else {
      const result = await createApplication({ client_name: clientName, enabled: enabled.value })
      if (disposed) return
      issued.value = result
    }
    await nextTick()
    title.value?.focus()
  } catch (cause) {
    if (disposed) return
    const errors = formErrors(cause, ['client_name'], props.application
      ? 'Unable to rotate the client secret.'
      : 'Unable to create the application.')
    nameError.value = props.application ? '' : errors.fields.client_name ?? ''
    error.value = errors.message
    if (nameError.value) {
      pending.value = false
      await nextTick()
      nameInput.value?.focus()
    }
  } finally {
    if (!disposed) pending.value = false
  }
}

async function copySecret() {
  const credentials = issued.value
  if (!credentials) return
  copyNotice.value = ''
  try {
    await navigator.clipboard.writeText(credentials.client_secret)
    if (issued.value) copyNotice.value = 'Client secret copied.'
  } catch {
    if (!issued.value) return
    revealed.value = true
    copyNotice.value = 'Clipboard unavailable. Copy the selected client secret manually.'
    await nextTick()
    secretField.value?.focus()
    secretField.value?.select()
  }
}
</script>

<template>
  <dialog
    ref="dialog"
    class="credentials-dialog"
    aria-labelledby="application-dialog-title"
    @cancel="onCancel"
  >
    <div v-if="issued" class="dialog-content">
      <h2 id="application-dialog-title" ref="title" tabindex="-1">Save client secret</h2>
      <p>Store the secret in a secure location. You can view and copy it until you close this dialog.</p>
      <dl>
        <dt>Client ID</dt>
        <dd><code>{{ issued.client_id }}</code></dd>
      </dl>
      <div class="form-field">
        <label for="issued-client-secret">Client secret</label>
        <input
          id="issued-client-secret"
          ref="secretField"
          :value="revealed ? issued.client_secret : '••••••••••••••••••••'"
          autocomplete="off"
          spellcheck="false"
          readonly
        >
      </div>
      <div class="secret-actions">
        <button class="button" type="button" @click="revealed = !revealed">{{ revealed ? 'Hide secret' : 'Show secret' }}</button>
        <button class="button" type="button" @click="copySecret">Copy secret</button>
      </div>
      <p v-if="copyNotice" role="status">{{ copyNotice }}</p>
      <p v-if="navigationBlocked" role="status">Save the client secret, then select Done before leaving this page.</p>
      <div class="dialog-actions">
        <button class="button button--primary" type="button" @click="close">Done</button>
      </div>
    </div>

    <form v-else class="dialog-content" @submit.prevent="submit">
      <h2 id="application-dialog-title">{{ application ? 'Rotate client secret' : 'Create application' }}</h2>
      <p v-if="application">
        The previous secret for <strong>{{ application.name }}</strong> will stop working after rotation.
      </p>
      <template v-else>
        <div class="form-field">
          <label for="new-application-name">Application name</label>
          <input
            id="new-application-name"
            ref="nameInput"
            v-model="name"
            :disabled="pending"
            :aria-invalid="nameError ? true : undefined"
            :aria-describedby="nameError ? 'new-application-name-error' : undefined"
            required
            autofocus
            @input="nameError = ''"
          >
          <p v-if="nameError" id="new-application-name-error" class="text-error">{{ nameError }}</p>
        </div>
        <label class="enabled-field">
          <input v-model="enabled" type="checkbox" role="switch" :disabled="pending"> Enabled
        </label>
      </template>
      <p v-if="error" class="text-error" role="alert">{{ error }}</p>
      <p v-if="navigationBlocked" role="status">Wait for IAM to issue the client secret before leaving this page.</p>
      <div class="dialog-actions">
        <button class="button" type="button" :disabled="pending" :autofocus="Boolean(application)" @click="close">Cancel</button>
        <button
          class="button"
          :class="application ? 'button--danger' : 'button--primary'"
          :disabled="pending"
          type="submit"
        >{{ application ? (pending ? 'Rotating…' : 'Rotate secret') : (pending ? 'Creating…' : 'Create application') }}</button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
.credentials-dialog {
  width: min(30rem, calc(100% - 2rem));
  max-height: calc(100% - 2rem);
  margin: auto;
  padding: 0;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-panel);
  background: var(--color-surface);
  color: var(--color-text);
}

.credentials-dialog::backdrop {
  background: var(--color-backdrop);
}

.dialog-content {
  display: grid;
  gap: var(--space-4);
  padding: var(--space-5);
  overflow-wrap: anywhere;
}

h2 {
  font-size: var(--font-size-section-title);
  font-weight: 600;
}

dt {
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
}

.enabled-field,
.secret-actions,
.dialog-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.enabled-field {
  width: fit-content;
}

.enabled-field input {
  accent-color: var(--color-action-background);
}

.dialog-actions {
  justify-content: flex-end;
}
</style>
