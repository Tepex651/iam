<script setup lang="ts">
    import { computed, ref, watch } from 'vue'
    import { useRoute, useRouter } from 'vue-router'

    import { getAdminUser, listAdminUsers, type AdminUser } from '@/api/adminUsers'
    import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'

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
            if (!signal.aborted) error.value = cause instanceof Error ? cause.message : 'Unable to load user data.'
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

    <section class="users-card" :aria-busy="loading">
      <div v-if="sessionError || error" class="state">
        <p class="text-error" role="alert">{{ sessionError || error }}</p>
        <button class="button" type="button" @click="retry">Retry</button>
      </div>
      <p v-else-if="loading" class="state" role="status">{{ userId ? 'Loading user…' : 'Loading users…' }}</p>
      <dl v-else-if="selected" class="user-details">
        <div><dt>Email</dt><dd>{{ selected.email }}</dd></div>
        <div>
          <dt>Status</dt>
          <dd><span class="status-badge" :class="{ 'status-badge--positive': selected.active }">{{ selected.active ? 'Active' : 'Inactive' }}</span></dd>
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
      <div v-else-if="!users.length" class="state">
        <p>{{ total ? 'No users on this page.' : 'No users yet.' }}</p>
        <RouterLink v-if="total" :to="listLocation(1)">Back to first page</RouterLink>
      </div>
      <template v-else>
        <div class="table-scroll" role="region" aria-label="User list" tabindex="0">
          <table>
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
                <td><span class="status-badge" :class="{ 'status-badge--positive': user.active }">{{ user.active ? 'Active' : 'Inactive' }}</span></td>
                <td>{{ user.role ?? 'Unassigned' }}</td>
                <td>
                  <time v-if="user.last_login_at" :datetime="user.last_login_at">{{ formatDate(user.last_login_at) }}</time>
                  <template v-else>Never</template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <nav v-if="total > pageSize" class="pagination" aria-label="User pages">
          <span>{{ offset + 1 }}–{{ offset + users.length }} of {{ total }}</span>
          <RouterLink v-if="page > 1" class="button" :to="listLocation(page - 1)">Previous</RouterLink>
          <RouterLink v-if="offset + users.length < total" class="button" :to="listLocation(page + 1)">Next</RouterLink>
        </nav>
      </template>
    </section>
  </div>
</template>

<style scoped>
.back-link,
.state a,
.user-link {
  padding: 0;
}

.back-link {
  display: inline-block;
  margin-bottom: var(--space-2);
  font-size: var(--font-size-secondary);
}

.users-card {
  min-width: 0;
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-panel);
  background: var(--color-surface);
}

.table-scroll { overflow-x: auto; }

table {
  width: 100%;
  min-width: 22rem;
  border-collapse: collapse;
  text-align: left;
}

th,
td {
  padding: 0.75rem clamp(0.65rem, 2vw, 1rem);
  border-bottom: 1px solid var(--color-border);
}

thead th {
  background: var(--color-background-soft);
  font-size: 0.85rem;
  font-weight: 600;
  white-space: nowrap;
}

tbody tr:last-child > * { border-bottom: 0; }
tbody tr:focus-within,
tbody tr:hover { background: var(--color-background-soft); }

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

.state { padding: 1rem; }
.state .button { margin-top: 0.75rem; }

.pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 1rem;
  border-top: 1px solid var(--color-border);
}

.pagination span {
  margin-right: auto;
  font-size: 0.85rem;
}

</style>
