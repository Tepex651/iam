<script setup lang="ts">
    import { computed, ref, watch } from 'vue'
    import { useRoute, useRouter } from 'vue-router'

    import {
        adminUserSortFields, listAdminUsers, type AdminUser, type AdminUserSortField, type SortOrder,
    } from '@/api/adminUsers'
    import { getErrorMessage, isAccessDenied, type ListResponse } from '@/api/client'
    import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'
    import AdminPagination from '@/components/admin/AdminPagination.vue'
    import AdminStatusBadge from '@/components/admin/AdminStatusBadge.vue'
    import AdminTable from '@/components/admin/AdminTable.vue'

    const props = defineProps<{ sessionError?: string }>()
    const route = useRoute()
    const router = useRouter()
    const pageSize = 20
    const dateFormatter = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

    const columns: { label: string; field?: AdminUserSortField }[] = [
        { label: 'User', field: 'email' },
        { label: 'Role' },
        { label: 'Status', field: 'active' },
        { label: 'Last login', field: 'last_login_at' },
        { label: 'Created', field: 'created_at' },
        { label: 'Actions' },
    ]

    interface PageRequest {
        page: number
        sortBy: AdminUserSortField
        sortOrder: SortOrder
    }

    const page = computed(() => {
        const query = route.query.page
        const number = typeof query === 'string' && /^\d+$/.test(query) ? Number(query) : 1
        return number >= 1 && Number.isSafeInteger(number * pageSize) ? number : 1
    })
    const sortBy = computed(() => adminUserSortFields.find(field => field === route.query.sort_by) ?? 'email')
    const sortOrder = computed<SortOrder>(() => route.query.sort_order === 'desc' ? 'desc' : 'asc')
    const loaded = ref<(ListResponse<AdminUser> & PageRequest) | null>(null)
    const users = computed(() => loaded.value?.data ?? [])
    const displayedPage = computed(() => loaded.value?.page ?? page.value)
    const displayedOffset = computed(() => (displayedPage.value - 1) * pageSize)
    const loading = ref(true)
    const error = ref('')
    const reload = ref(0)

    function listLocation(pageNumber: number, field = sortBy.value, order = sortOrder.value) {
        return {
            name: 'admin-users',
            query: {
                page: pageNumber > 1 ? String(pageNumber) : undefined,
                sort_by: field === 'email' ? undefined : field,
                sort_order: order === 'asc' ? undefined : order,
            },
        }
    }

    function currentPageLocation(pageNumber: number) {
        return listLocation(pageNumber, loaded.value?.sortBy, loaded.value?.sortOrder)
    }

    function sortLocation(field: AdminUserSortField) {
        const order = field === sortBy.value && sortOrder.value === 'asc' ? 'desc' : 'asc'
        return listLocation(1, field, order)
    }

    function ariaSort(field?: AdminUserSortField) {
        if (!field || loaded.value?.sortBy !== field) return undefined
        return loaded.value.sortOrder === 'asc' ? 'ascending' : 'descending'
    }

    function profileLocation(id: string) {
        return {
            name: 'admin-user-details',
            params: { userId: id },
            query: currentPageLocation(displayedPage.value).query,
        }
    }

    function formatDate(value: string) {
        return dateFormatter.format(new Date(value))
    }

    async function retry() {
        const path = route.fullPath
        const failure = await router.replace({ path: route.path, query: route.query, hash: route.hash, force: true })
        if (!failure && route.fullPath === path) reload.value++
    }

    watch(
        [page, sortBy, sortOrder, () => props.sessionError, reload],
        async ([pageNumber, field, order, sessionError], _, onCleanup) => {
            const controller = new AbortController()
            onCleanup(() => controller.abort())
            const { signal } = controller
            error.value = ''
            loading.value = !sessionError
            if (sessionError) {
                loaded.value = null
                return
            }

            try {
                const result = await listAdminUsers({
                    offset: (pageNumber - 1) * pageSize,
                    limit: pageSize,
                    sortBy: field,
                    sortOrder: order,
                }, signal)
                if (!signal.aborted) loaded.value = { ...result, page: pageNumber, sortBy: field, sortOrder: order }
            } catch (cause) {
                if (!signal.aborted) {
                    if (isAccessDenied(cause)) loaded.value = null
                    error.value = getErrorMessage(cause, 'Unable to load users.')
                }
            } finally {
                if (!signal.aborted) loading.value = false
            }
        },
        { immediate: true },
    )
</script>

<template>
  <div>
    <AdminPageHeading title="Users">
      <template v-if="loaded && !error" #actions>
        <p class="total">{{ loaded.count }} {{ loaded.count === 1 ? 'user' : 'users' }} total</p>
      </template>
    </AdminPageHeading>

    <AdminTable
      class="users-table"
      label="User list"
      :loading="loading"
      :empty="users.length === 0"
      :error="sessionError || error"
      loading-message="Loading users…"
      :empty-message="loaded?.count ? 'No users on this page.' : 'No users yet.'"
      @retry="retry"
    >
      <template v-if="loaded?.count" #empty-actions>
        <RouterLink :to="currentPageLocation(1)">Back to first page</RouterLink>
      </template>
      <thead>
        <tr>
          <th v-for="column in columns" :key="column.label" scope="col" :aria-sort="ariaSort(column.field)">
            <RouterLink
              v-if="column.field"
              class="sort-link"
              :to="sortLocation(column.field)"
              :aria-label="column.field === 'email' ? 'User, sort by email' : undefined"
            >
              {{ column.label }}
              <span class="sort-indicator" aria-hidden="true"></span>
            </RouterLink>
            <template v-else>{{ column.label }}</template>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="user in users" :key="user.id">
          <th scope="row">
            <RouterLink class="user-link" :to="profileLocation(user.id)">{{ user.username }}</RouterLink>
            <span class="user-email">{{ user.email }}</span>
          </th>
          <td>{{ user.role ?? 'Unassigned' }}</td>
          <td><AdminStatusBadge :positive="user.active">{{ user.active ? 'Active' : 'Inactive' }}</AdminStatusBadge></td>
          <td>
            <time v-if="user.last_login_at" :datetime="user.last_login_at">{{ formatDate(user.last_login_at) }}</time>
            <template v-else>Never</template>
          </td>
          <td><time :datetime="user.created_at">{{ formatDate(user.created_at) }}</time></td>
          <td>
            <RouterLink class="profile-link" :to="profileLocation(user.id)" :aria-label="`View profile for ${user.username}`">
              View profile
            </RouterLink>
          </td>
        </tr>
      </tbody>
      <template #pagination>
        <AdminPagination
          v-if="loaded && loaded.count > pageSize"
          label="User pages"
          :first="displayedOffset + 1"
          :last="displayedOffset + users.length"
          :total="loaded.count"
        >
          <RouterLink v-if="displayedPage > 1" class="button" :to="currentPageLocation(displayedPage - 1)">Previous</RouterLink>
          <RouterLink
            v-if="displayedOffset + users.length < loaded.count"
            class="button"
            :to="currentPageLocation(displayedPage + 1)"
          >Next</RouterLink>
        </AdminPagination>
      </template>
    </AdminTable>
  </div>
</template>

<style scoped>
.users-table {
  --admin-table-min-width: 46rem;
}

.total,
.user-email {
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
}

.sort-link,
.user-link,
.profile-link {
  padding: 0;
}

.sort-link {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  font-weight: 600;
  text-decoration: none;
}

.sort-link:hover {
  text-decoration: underline;
}

.sort-indicator {
  display: grid;
  gap: 2px;
  color: var(--color-text-muted);
}

.sort-indicator::before,
.sort-indicator::after {
  content: '';
  border-inline: 3px solid transparent;
}

.sort-indicator::before {
  border-bottom: 4px solid currentColor;
}

.sort-indicator::after {
  border-top: 4px solid currentColor;
}

[aria-sort] .sort-indicator {
  color: var(--color-info);
}

[aria-sort='ascending'] .sort-indicator::after,
[aria-sort='descending'] .sort-indicator::before {
  visibility: hidden;
}

.user-link {
  font-weight: 600;
  overflow-wrap: anywhere;
}

.user-email {
  display: block;
  overflow-wrap: anywhere;
}

time,
.profile-link {
  white-space: nowrap;
}
</style>
