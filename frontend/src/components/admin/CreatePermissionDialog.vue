<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'

import { createPermission, listPermissionResources, listPermissions, type Permission } from '@/api/accessManagement'
import { ApiError, formErrors, getErrorMessage } from '@/api/client'

const props = defineProps<{ forRole?: boolean }>()
const emit = defineEmits<{ close: [permission?: Permission, created?: boolean] }>()
const dialog = ref<HTMLDialogElement>()
const resource = ref('')
const action = ref('')
const description = ref('')
const resources = ref<string[]>([])
const error = ref('')
const fieldErrors = ref<Partial<Record<'resource' | 'action' | 'description', string>>>({})
const pending = ref(false)
const existing = ref<Permission>()
const code = computed(() => resource.value.trim() && action.value.trim() ? `${resource.value.trim()}:${action.value.trim()}` : '')
const dirty = computed(() => Boolean(resource.value || action.value || description.value))
const controller = new AbortController()

onMounted(() => {
  dialog.value?.showModal()
  void listPermissionResources(controller.signal).then(items => {
    resources.value = items
  }).catch(() => {
    // Resource suggestions are optional. The text field still accepts a resource.
  })
})
onUnmounted(() => controller.abort())

function canClose() {
  return !pending.value && (!dirty.value || window.confirm('Discard this permission draft?'))
}
onBeforeRouteLeave(canClose)
onBeforeRouteUpdate(canClose)

watch([resource, action, description], () => {
  existing.value = undefined
  error.value = ''
  fieldErrors.value = {}
})

function close(permission?: Permission, created = false) {
  dialog.value?.close()
  emit('close', permission, created)
}

function cancel() {
  if (canClose()) close()
}

async function submit() {
  if (pending.value || existing.value) return
  const body = { resource: resource.value.trim(), action: action.value.trim(), description: description.value.trim() }
  error.value = ''
  fieldErrors.value = {}
  for (const field of ['resource', 'action'] as const) {
    if (!body[field]) fieldErrors.value[field] = `Enter an ${field === 'resource' ? 'existing or new resource' : 'action'}.`
    else if (/[:\s]/u.test(body[field])) fieldErrors.value[field] = 'Use a single value without spaces or colons.'
  }
  if (Object.keys(fieldErrors.value).length) return

  pending.value = true
  try {
    const permission = await createPermission(body)
    close(permission, true)
  } catch (cause) {
    if (cause instanceof ApiError && cause.code === 'permission_already_exists') {
      error.value = 'This permission already exists.'
      try {
        const { data } = await listPermissions({ limit: 1, offset: 0, resource: body.resource, action: body.action })
        existing.value = data[0]
      } catch (lookupError) {
        error.value += ` ${getErrorMessage(lookupError, 'Unable to load the existing permission.')}`
      }
    } else {
      const errors = formErrors(cause, ['resource', 'action', 'description'], 'Unable to create the permission.')
      fieldErrors.value = errors.fields
      error.value = errors.message
    }
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <dialog ref="dialog" class="permission-dialog" aria-labelledby="permission-dialog-title" @cancel.prevent="cancel">
    <form class="dialog-content" @submit.prevent="submit">
      <header>
        <h2 id="permission-dialog-title">Create permission</h2>
        <button class="button button--text close-button" type="button" aria-label="Close" :disabled="pending" @click="cancel">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
            <path d="m6 6 12 12M18 6 6 18" />
          </svg>
        </button>
      </header>
      <p v-if="props.forRole" class="secondary">This permission will be saved to the catalogue and selected for this role.</p>
      <div class="form-field">
        <label for="permission-resource">Resource</label>
        <input id="permission-resource" v-model="resource" list="permission-resource-options" required maxlength="50"
          autofocus spellcheck="false" :disabled="pending" :aria-invalid="Boolean(fieldErrors.resource)"
          :aria-describedby="fieldErrors.resource ? 'permission-resource-error' : undefined">
        <datalist id="permission-resource-options">
          <option v-for="item in resources" :key="item" :value="item" />
        </datalist>
        <p v-if="fieldErrors.resource" id="permission-resource-error" class="text-error">{{ fieldErrors.resource }}</p>
      </div>
      <div class="form-field">
        <label for="permission-action">Action</label>
        <input id="permission-action" v-model="action" required maxlength="50" spellcheck="false"
          :disabled="pending" :aria-invalid="Boolean(fieldErrors.action)"
          :aria-describedby="fieldErrors.action ? 'permission-action-error' : undefined">
        <p v-if="fieldErrors.action" id="permission-action-error" class="text-error">{{ fieldErrors.action }}</p>
      </div>
      <div class="code-preview">
        <span id="permission-code-label">Permission code</span>
        <output for="permission-resource permission-action" aria-labelledby="permission-code-label">{{ code || '—' }}</output>
      </div>
      <div class="form-field">
        <label for="permission-description">Description <span class="secondary">(optional)</span></label>
        <input id="permission-description" v-model="description" maxlength="255" :disabled="pending"
          :aria-invalid="Boolean(fieldErrors.description)"
          :aria-describedby="fieldErrors.description ? 'permission-description-error' : undefined">
        <p v-if="fieldErrors.description" id="permission-description-error" class="text-error">{{ fieldErrors.description }}</p>
      </div>
      <p v-if="error" class="text-error" role="alert">{{ error }}</p>
      <div class="dialog-actions">
        <button class="button" type="button" :disabled="pending" @click="cancel">Cancel</button>
        <button v-if="existing" class="button button--primary" type="button" @click="close(existing)">
          {{ props.forRole ? 'Use existing permission' : 'View existing permission' }}
        </button>
        <button v-else class="button button--primary" type="submit" :disabled="pending">
          {{ pending ? 'Creating…' : 'Create permission' }}
        </button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
.permission-dialog {
  width: min(30rem, calc(100% - 2rem));
  max-height: calc(100% - 2rem);
  margin: auto;
  padding: 0;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-panel);
  background: var(--color-surface);
  color: var(--color-text);
}

.permission-dialog::backdrop {
  background: var(--color-backdrop);
}

.dialog-content {
  display: grid;
  gap: var(--space-4);
  padding: var(--space-5);
  overflow-wrap: anywhere;
}

header,
.dialog-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

header { justify-content: space-between; }
.dialog-actions { justify-content: flex-end; }
.close-button { padding-inline: var(--space-2); }

h2 {
  font-size: var(--font-size-section-title);
  font-weight: 650;
}

.secondary {
  color: var(--color-text-muted);
}

.code-preview {
  display: grid;
  gap: var(--space-1);
}

.code-preview span {
  font-size: var(--font-size-secondary);
  font-weight: 600;
}
</style>
