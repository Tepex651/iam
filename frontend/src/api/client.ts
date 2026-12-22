const API_BASE = '/api/v1'

export interface ListResponse<T> {
    data: T[]
    count: number
}

interface ErrorDetail {
    message: string
    field?: string
}

function errorDetails(value: unknown): ErrorDetail[] {
    if (!Array.isArray(value)) return []

    return value.flatMap((detail: unknown) => {
        if (!detail || typeof detail !== 'object' || !('message' in detail)
            || typeof detail.message !== 'string' || !detail.message) {
            return []
        }
        const field = 'field' in detail && typeof detail.field === 'string' ? detail.field : undefined
        return [{ message: detail.message, field }]
    })
}

export class ApiError extends Error {
    readonly status: number
    readonly code: string | undefined
    readonly details: ErrorDetail[]

    constructor(status: number, payload: unknown) {
        const data = payload && typeof payload === 'object' ? payload as Record<string, unknown> : undefined
        const details = errorDetails(data?.details)
        const fallback = status === 401 ? 'Please sign in again.'
            : status === 403 ? 'Permission denied.'
            : 'The request failed. Please try again.'
        const message = typeof data?.message === 'string' && data.message ? data.message : fallback

        super(details.length ? details.map(detail => detail.message).join(' ') : message)
        this.name = 'ApiError'
        this.status = status
        this.code = typeof data?.error === 'string' ? data.error : undefined
        this.details = details
    }
}

export function getErrorMessage(error: unknown, fallback: string): string {
    if (isAccessDenied(error)) return 'You do not have access to this operation.'
    return error instanceof Error && error.message ? error.message : fallback
}

export function formErrors<Field extends string>(error: unknown, fields: readonly Field[], fallback: string) {
    const fieldErrors: Partial<Record<Field, string>> = {}
    if (!(error instanceof ApiError) || error.status !== 422 || error.details.length === 0) {
        return { fields: fieldErrors, message: getErrorMessage(error, fallback) }
    }

    const formMessages: string[] = []
    for (const detail of error.details) {
        const field = fields.find(name => name === detail.field)
        if (field === undefined) {
            formMessages.push(detail.message)
            continue
        }
        const previous = fieldErrors[field]
        fieldErrors[field] = previous ? `${previous} ${detail.message}` : detail.message
    }
    return { fields: fieldErrors, message: formMessages.join(' ') }
}

export function isInvalidSession(error: unknown): boolean {
    return error instanceof ApiError && error.status === 401 && error.code === 'invalid_session'
}

export function isAccountUnavailable(error: unknown): boolean {
    return error instanceof ApiError && error.status === 403
        && (error.code === 'account_disabled' || error.code === 'email_not_verified')
}

export function isAccessDenied(error: unknown): boolean {
    return error instanceof ApiError && error.status === 403 && error.code === 'forbidden'
}

type AccessRecovery = (error: unknown, canRefresh: boolean, signal?: AbortSignal | null) => Promise<boolean>
let recoverAccess: AccessRecovery | undefined

export function setAccessRecovery(handler: AccessRecovery) {
    recoverAccess = handler
}

export async function withAccessRecovery<T>(
    operation: () => Promise<T>,
    retryRead: boolean,
    signal?: AbortSignal | null,
): Promise<T> {
    try {
        return await operation()
    } catch (error) {
        signal?.throwIfAborted()
        if (!recoverAccess || (!isInvalidSession(error) && !isAccountUnavailable(error))) throw error
        if (!await recoverAccess(error, true, signal)) throw error
        signal?.throwIfAborted()
        if (!retryRead) throw new Error('Session restored. Review and submit the change again.')
        try {
            return await operation()
        } catch (retryError) {
            if (!signal?.aborted && (isInvalidSession(retryError) || isAccountUnavailable(retryError))) {
                await recoverAccess(retryError, false, signal)
            }
            throw retryError
        }
    }
}

export function request<T>(
    path: string,
    { recoverSession = !path.startsWith('/auth/'), ...options }: RequestInit & { recoverSession?: boolean } = {},
): Promise<T> {
    const send = () => sendRequest<T>(path, options)
    return recoverSession ? withAccessRecovery(send, !options.method || options.method === 'GET', options.signal) : send()
}

async function sendRequest<T>(path: string, options: RequestInit): Promise<T> {
    const { signal } = options
    signal?.throwIfAborted()
    let response: Response
    try {
        response = await fetch(`${API_BASE}${path}`, { ...options, credentials: 'include' })
    } catch (cause) {
        signal?.throwIfAborted()
        throw new Error('Unable to reach the server. Please try again.', { cause })
    }

    let data: unknown = null
    if (response.status !== 204) {
        try {
            data = await response.json()
        } catch (cause) {
            signal?.throwIfAborted()
            if (response.ok) throw new Error('The server returned an invalid response. Please try again.', { cause })
        }
    }
    signal?.throwIfAborted()
    if (!response.ok) throw new ApiError(response.status, data)
    return data as T
}

let csrfRequest: Promise<string> | undefined

function getCsrfToken() {
    csrfRequest ??= request<{ csrf_token: string }>('/auth/csrf').then(result => {
        if (typeof result?.csrf_token !== 'string' || !result.csrf_token) {
            throw new Error('The server did not provide a CSRF token. Please try again.')
        }
        return result.csrf_token
    }).catch(error => {
        csrfRequest = undefined
        throw error
    })
    return csrfRequest
}

export async function mutate<T>(
    path: string,
    method: 'POST' | 'PUT' | 'PATCH' | 'DELETE',
    data?: object,
    recoverSession?: boolean,
): Promise<T> {
    const body = data === undefined ? undefined : JSON.stringify(data)
    function send(token: string) {
        const headers = new Headers({ 'X-CSRF-Token': token })
        if (body !== undefined) headers.set('Content-Type', 'application/json')
        return request<T>(path, { method, headers, body, recoverSession })
    }

    const submitted = getCsrfToken()
    const token = await submitted
    try {
        return await send(token)
    } catch (error) {
        if (!(error instanceof ApiError) || error.code !== 'invalid_csrf_token') throw error
        if (csrfRequest === submitted) csrfRequest = undefined
        return send(await getCsrfToken())
    }
}
