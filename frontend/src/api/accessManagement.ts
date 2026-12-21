import { mutate, request, type ListResponse } from './client'

export interface Permission {
    id: number
    code: string
    description: string | null
}

interface PermissionInput {
    resource: string
    action: string
    description: string | null
}

export interface RoleSettings {
    name: string
    description: string | null
    permissions: string[]
}

export interface Role extends RoleSettings {
    id: number
    editable: boolean
}

interface PageOptions {
    limit: number
    offset: number
    search?: string
    signal?: AbortSignal
}

function pageQuery({ limit, offset, search }: PageOptions) {
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) })
    if (search) query.set('search', search)
    return query
}

export function listPermissions(options: PageOptions & { resource?: string; action?: string }) {
    const query = pageQuery(options)
    if (options.resource) query.set('resource', options.resource)
    if (options.action) query.set('action', options.action)
    return request<ListResponse<Permission>>(`/permissions?${query}`, { signal: options.signal })
}

export function listPermissionResources(signal: AbortSignal) {
    return request<string[]>('/permissions/resources', { signal })
}

export function createPermission(body: PermissionInput) {
    return mutate<Permission>('/permissions', 'POST', body)
}

export function listRoles(options: PageOptions) {
    return request<ListResponse<Role>>(`/roles?${pageQuery(options)}`, { signal: options.signal })
}

export function getRole(id: string, signal: AbortSignal) {
    return request<Role>(`/roles/${encodeURIComponent(id)}`, { signal })
}

export function saveRole(id: string | undefined, body: RoleSettings) {
    if (id) return mutate<Role>(`/roles/${encodeURIComponent(id)}`, 'PUT', body)
    return mutate<Role>('/roles', 'POST', body)
}
