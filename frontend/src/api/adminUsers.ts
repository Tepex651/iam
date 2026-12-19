import type { UserProfile } from './auth'
import { mutate, request, type ListResponse } from './client'

const USERS = '/users'

type UserResponse = Omit<UserProfile, 'is_admin'>

export interface AdminUser extends UserResponse {
    active: boolean
    role: string | null
}

export const adminUserSortFields = ['email', 'active', 'last_login_at', 'created_at'] as const
export type AdminUserSortField = (typeof adminUserSortFields)[number]
export type SortOrder = 'asc' | 'desc'
export const assignableRoles = ['admin', 'user'] as const
export type AssignableRole = (typeof assignableRoles)[number]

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

export function updateAdminUserRole(id: string, role: AssignableRole) {
    return mutate<UserResponse>(`${USERS}/${encodeURIComponent(id)}/role`, 'PATCH', { role })
}

export function updateAdminUserActive(id: string, active: boolean) {
    return mutate<UserResponse>(`${USERS}/${encodeURIComponent(id)}/active`, 'PATCH', { active })
}
