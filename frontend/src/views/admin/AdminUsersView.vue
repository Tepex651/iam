<script setup lang="ts">
    import { computed, ref, watch } from 'vue'
    import { useRoute, useRouter } from 'vue-router'

    import { getAdminUser, listAdminUsers, type AdminUser } from '@/api/adminUsers'
    import { getErrorMessage } from '@/api/client'
    import AdminFeedback from '@/components/admin/AdminFeedback.vue'
    import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'
    import AdminPagination from '@/components/admin/AdminPagination.vue'
    import AdminStatusBadge from '@/components/admin/AdminStatusBadge.vue'
    import AdminTable from '@/components/admin/AdminTable.vue'

    const props = defineProps<{ userId?: string; sessionError?: string }>()
    const route = useRoute()
    const router = useRouter()
    const pageSize = 20
    const dateFormatter = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

    const page = computed(() => {
        const query = route.query.page
        const number = typeof query === 'string' && /^\d+$/.test(query) ? Number(query) : 1
        return number >= 1 && Number.isSafeInteger(number * pageSize) ? number : 1
    })
    const offset = computed(() => (page.value - 1) * pageSize)
    const users = ref<AdminUser[]>([])
    const selected = ref<AdminUser | null>(null)
    const total = ref(0)
    const loading = ref(true)
    const error = ref('')
    const reload = ref(0)

    function listLocation(pageNumber: number) {
        return { name: 'admin-users', query: pageNumber > 1 ? { page: String(pageNumber) } : {} }
    }

    function formatDate(value: string) {
        return dateFormatter.format(new Date(value))
    }

    async function retry() {
        const path = route.fullPath
        const failure = await router.replace({ path: route.path, query: route.query, force: true })
        if (!failure && route.fullPath === path) reload.value++
    }

    watch([() => props.userId, () => props.sessionError, offset, reload], async ([id, sessionError, start], _, onCleanup) => {
        const controller = new AbortController()
        onCleanup(() => controller.abort())
        const { signal } = controller

        selected.value = null
        users.value = []
        total.value = 0
        error.value = ''
        loading.value = !sessionError
        if (sessionError) return

        try {
            if (id) {
                const user = await getAdminUser(id, signal)
                if (!signal.aborted) selected.value = user
            } else {
                const result = await listAdminUsers(start, pageSize, signal)
                if (!signal.aborted) {
                    users.value = result.data
                    total.value = result.count
                }
            }
        } catch (cause) {
            if (!signal.aborted) error.value = getErrorMessage(cause, 'Unable to load user data.')
        } finally {
            if (!signal.aborted) loading.value = false
        }
    }, { immediate: true })
</script>

<template>
  <div>
    <AdminPageHeading :title="userId ? (selected?.username ?? 'User details') : 'Users'">
      <template v-if="userId" #back>
        <RouterLink class="back-link" :to="listLocation(page)">Back to users</RouterLink>
      </template>
    </AdminPageHeading>

    <section v-if="userId" class="admin-panel">
      <AdminFeedback v-if="sessionError || error" state="error" :message="sessionError || error">
        <template #actions>
          <button class="button" type="button" @click="retry">Retry</button>
        </template>
      </AdminFeedback>
      <AdminFeedback v-else-if="loading" state="loading" message="Loading user…" />
      <dl v-else-if="selected" class="user-details">
        <div><dt>Email</dt><dd>{{ selected.email }}</dd></div>
        <div>
          <dt>Status</dt>
          <dd><AdminStatusBadge :positive="selected.active">{{ selected.active ? 'Active' : 'Inactive' }}</AdminStatusBadge></dd>
        </div>
        <div><dt>Role</dt><dd>{{ selected.role ?? 'Unassigned' }}</dd></div>
        <div>
          <dt>Last login</dt>
          <dd>
            <time v-if="selected.last_login_at" :datetime="selected.last_login_at">{{ formatDate(selected.last_login_at) }}</time>
            <template v-else>Never</template>
          </dd>
        </div>
        <div><dt>Created</dt><dd><time :datetime="selected.created_at">{{ formatDate(selected.created_at) }}</time></dd></div>
        <div><dt>User ID</dt><dd>{{ selected.id }}</dd></div>
      </dl>
    </section>
    <AdminTable
      v-else
      class="users-table"
      label="User list"
      :loading="loading"
      :empty="users.length === 0"
      :error="sessionError || error"
      loading-message="Loading users…"
      :empty-message="total ? 'No users on this page.' : 'No users yet.'"
      @retry="retry"
    >
      <template v-if="total" #empty-actions>
        <RouterLink :to="listLocation(1)">Back to first page</RouterLink>
      </template>
      <thead>
        <tr><th scope="col">User</th><th scope="col">Status</th><th scope="col">Role</th><th scope="col">Last login</th></tr>
      </thead>
      <tbody>
        <tr v-for="user in users" :key="user.id">
          <th scope="row">
            <RouterLink class="user-link" :to="{ name: 'admin-user-details', params: { userId: user.id }, query: listLocation(page).query }">
              {{ user.username }}
            </RouterLink>
            <span class="user-email">{{ user.email }}</span>
          </th>
          <td><AdminStatusBadge :positive="user.active">{{ user.active ? 'Active' : 'Inactive' }}</AdminStatusBadge></td>
          <td>{{ user.role ?? 'Unassigned' }}</td>
          <td>
            <time v-if="user.last_login_at" :datetime="user.last_login_at">{{ formatDate(user.last_login_at) }}</time>
            <template v-else>Never</template>
          </td>
        </tr>
      </tbody>
      <template #pagination>
        <AdminPagination
          v-if="total > pageSize"
          label="User pages"
          :first="offset + 1"
          :last="offset + users.length"
          :total="total"
        >
          <RouterLink v-if="page > 1" class="button" :to="listLocation(page - 1)">Previous</RouterLink>
          <RouterLink v-if="offset + users.length < total" class="button" :to="listLocation(page + 1)">Next</RouterLink>
        </AdminPagination>
      </template>
    </AdminTable>
  </div>
</template>

<style scoped>
.back-link,
.user-link {
  padding: 0;
}

.back-link {
  display: inline-block;
  margin-bottom: var(--space-2);
  font-size: var(--font-size-secondary);
}

.users-table {
  --admin-table-min-width: 22rem;
}

.user-link {
  font-weight: 600;
  overflow-wrap: anywhere;
}

.user-email {
  display: block;
  font-size: 0.85rem;
  overflow-wrap: anywhere;
}

.user-details {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr));
  gap: 1.25rem;
  padding: var(--space-5);
}

.user-details dt {
  font-size: 0.85rem;
  font-weight: 600;
}

.user-details dd {
  margin: 0.25rem 0 0;
  overflow-wrap: anywhere;
}

</style>
