import type { UserProfile as UserResponse } from './auth'
import { mutate, request, type ListResponse } from './client'

const USERS = '/users'

export interface AdminUser extends UserResponse {
    active: boolean
    role: string | null
}

export const adminUserSortFields = ['email', 'active', 'last_login_at', 'created_at'] as const
export type AdminUserSortField = (typeof adminUserSortFields)[number]
export type SortOrder = 'asc' | 'desc'

interface UserListQuery {
    offset: number
    limit: number
    sortBy: AdminUserSortField
    sortOrder: SortOrder
}

export function listAdminUsers({ offset, limit, sortBy, sortOrder }: UserListQuery, signal?: AbortSignal) {
    const query = new URLSearchParams({
        offset: String(offset),
        limit: String(limit),
        sort_by: sortBy,
        sort_order: sortOrder,
    })
    return request<ListResponse<AdminUser>>(`${USERS}?${query}`, { signal })
}

export function getAdminUser(id: string, signal?: AbortSignal) {
    return request<AdminUser>(`${USERS}/${encodeURIComponent(id)}`, { signal })
}

export function listAssignableRoles(signal?: AbortSignal) {
    return request<string[]>(`${USERS}/assignable-roles`, { signal })
}

export function updateAdminUserRole(id: string, role: string) {
    return mutate<UserResponse>(`${USERS}/${encodeURIComponent(id)}/role`, 'PATCH', { role })
}

export function updateAdminUserActive(id: string, active: boolean) {
    return mutate<UserResponse>(`${USERS}/${encodeURIComponent(id)}/active`, 'PATCH', { active })
}
