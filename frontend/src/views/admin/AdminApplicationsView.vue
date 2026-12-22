<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { listApplications, type ApplicationSummary } from '@/api/applications'
import { getErrorMessage, isAccessDenied, type ListResponse } from '@/api/client'
import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'
import AdminPagination from '@/components/admin/AdminPagination.vue'
import AdminStatusBadge from '@/components/admin/AdminStatusBadge.vue'
import AdminTable from '@/components/admin/AdminTable.vue'
import ApplicationCredentialsDialog from '@/components/admin/ApplicationCredentialsDialog.vue'

const props = defineProps<{ sessionError?: string }>()
const route = useRoute()
const router = useRouter()
const pageSize = 20
const dateFormatter = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

const page = computed(() => {
  const query = route.query.page
  const number = typeof query === 'string' && /^\d+$/.test(query) ? Number(query) : 1
  return number >= 1 && Number.isSafeInteger(number * pageSize) ? number : 1
})
const loaded = ref<(ListResponse<ApplicationSummary> & { page: number })>()
const offset = computed(() => ((loaded.value?.page ?? page.value) - 1) * pageSize)
const loading = ref(true)
const error = ref('')
const reload = ref(0)
const creating = ref(false)

function listLocation(number: number) {
  return { name: 'admin-applications', query: { page: number > 1 ? String(number) : undefined } }
}

function detailsLocation(id: string) {
  return {
    name: 'admin-application-details',
    params: { clientId: id },
    query: listLocation(loaded.value?.page ?? page.value).query,
  }
}

async function retry() {
  const path = route.fullPath
  const failure = await router.replace({ path: route.path, query: route.query, hash: route.hash, force: true })
  if (!failure && route.fullPath === path) reload.value++
}

async function closeCreateDialog(id?: string) {
  creating.value = false
  if (!id) return
  const failure = await router.push(detailsLocation(id))
  if (failure && route.name === 'admin-applications') reload.value++
}

watch([page, () => props.sessionError, reload], async ([number, sessionError], _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  const { signal } = controller
  error.value = ''
  loading.value = !sessionError
  if (sessionError) {
    loaded.value = undefined
    creating.value = false
    return
  }

  try {
    const result = await listApplications(pageSize, (number - 1) * pageSize, signal)
    if (!signal.aborted) loaded.value = { ...result, page: number }
  } catch (cause) {
    if (!signal.aborted) {
      if (isAccessDenied(cause)) {
        loaded.value = undefined
        creating.value = false
      }
      error.value = getErrorMessage(cause, 'Unable to load applications.')
    }
  } finally {
    if (!signal.aborted) loading.value = false
  }
}, { immediate: true })
</script>

<template>
  <div>
    <AdminPageHeading title="Applications">
      <template v-if="loaded && !error && !sessionError" #actions>
        <button class="button button--primary" type="button" @click="creating = true">Create application</button>
      </template>
    </AdminPageHeading>

    <AdminTable
      label="Application list"
      :loading="loading"
      :empty="!loaded?.data.length"
      :error="sessionError || error"
      loading-message="Loading applications…"
      :empty-message="loaded?.count ? 'No applications on this page.' : 'No applications yet.'"
      @retry="retry"
    >
      <template v-if="loaded?.page && loaded.page > 1" #empty-actions>
        <RouterLink :to="listLocation(1)">Back to first page</RouterLink>
      </template>
      <thead>
        <tr>
          <th scope="col">Application</th>
          <th scope="col">Status</th>
          <th scope="col">Created</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="application in loaded?.data" :key="application.client_id">
          <th scope="row">
            <RouterLink class="application-link" :to="detailsLocation(application.client_id)">
              {{ application.client_name }}
            </RouterLink>
          </th>
          <td>
            <AdminStatusBadge :positive="application.enabled">{{ application.enabled ? 'Enabled' : 'Disabled' }}</AdminStatusBadge>
          </td>
          <td><time :datetime="application.created_at">{{ dateFormatter.format(new Date(application.created_at)) }}</time></td>
        </tr>
      </tbody>
      <template #pagination>
        <AdminPagination
          v-if="loaded"
          label="Application pages"
          :first="offset + 1"
          :last="offset + loaded.data.length"
          :total="loaded.count"
        >
          <RouterLink v-if="loaded.page > 1" class="button" :to="listLocation(loaded.page - 1)">Previous</RouterLink>
          <button v-else type="button" class="button" disabled>Previous</button>
          <RouterLink v-if="offset + loaded.data.length < loaded.count" class="button" :to="listLocation(loaded.page + 1)">Next</RouterLink>
          <button v-else type="button" class="button" disabled>Next</button>
        </AdminPagination>
      </template>
    </AdminTable>

    <ApplicationCredentialsDialog v-if="creating" @close="closeCreateDialog" />
  </div>
</template>

<style scoped>
.application-link {
  color: var(--color-info);
  font-weight: 600;
  overflow-wrap: anywhere;
}

time {
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
}
</style>
