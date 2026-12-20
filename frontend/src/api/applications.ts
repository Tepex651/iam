import { mutate, request, type ListResponse } from './client'

const APPLICATIONS = '/applications'

export interface ApplicationSettings {
    client_name: string
    enabled: boolean
}

export interface ApplicationSummary extends ApplicationSettings {
    client_id: string
    created_at: string
}

export interface ApplicationDetail extends ApplicationSummary {
    updated_at: string
}

interface IssuedCredentials {
    client_id: string
    client_secret: string
}

function applicationPath(id: string) {
    return `${APPLICATIONS}/${encodeURIComponent(id)}`
}

export function listApplications(limit: number, offset: number, signal: AbortSignal) {
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) })
    return request<ListResponse<ApplicationSummary>>(`${APPLICATIONS}?${query}`, { signal })
}

export function getApplication(id: string, signal: AbortSignal) {
    return request<ApplicationDetail>(applicationPath(id), { signal })
}

export function createApplication(settings: ApplicationSettings) {
    return mutate<IssuedCredentials>(APPLICATIONS, 'POST', settings)
}

export function updateApplication(id: string, changes: Partial<ApplicationSettings>) {
    return mutate<ApplicationDetail>(applicationPath(id), 'PATCH', changes)
}

export function rotateApplicationSecret(id: string) {
    return mutate<IssuedCredentials & Pick<ApplicationDetail, 'updated_at'>>(`${applicationPath(id)}/rotate-secret`, 'POST')
}

export function validateApplicationName(name: string) {
    if (!name) return 'Enter an application name.'
    if (Array.from(name).length > 100) return 'Use 100 characters or fewer.'
    return ''
}
