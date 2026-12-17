import { request, type ListResponse, type UserProfile } from './auth'

const USERS = '/api/v1/users'

export interface AdminUser extends Omit<UserProfile, 'is_admin'> {
    active: boolean
    role: string | null
}

export function listAdminUsers(offset: number, limit: number, signal?: AbortSignal) {
    const query = new URLSearchParams({ offset: String(offset), limit: String(limit), sort_by: 'email' })
    return request<ListResponse<AdminUser>>(`${USERS}?${query}`, { signal })
}

export function getAdminUser(id: string, signal?: AbortSignal) {
    return request<AdminUser>(`${USERS}/${encodeURIComponent(id)}`, { signal })
}
