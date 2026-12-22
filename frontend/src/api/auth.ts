import { mutate, request, withAccessRecovery, type ListResponse } from './client'
import type { LDAPLoginAttribute, ProviderProtocol } from './identityProviders'

const AUTH = '/auth'
const ME = '/users/me'
const CHALLENGE_TOKEN_PATTERN = /^[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}$/

export interface UserProfile {
    id: string
    username: string
    email: string
    created_at: string
    last_login_at: string | null
}

interface MessageResponse {
    message: string
}

type LoginResponse = (MessageResponse & { challenge_token?: never }) | { challenge_token: string }

export interface LoginProvider {
    id: string
    name: string
    protocol: ProviderProtocol
    login_attribute: LDAPLoginAttribute | null
}

let refreshRequest: Promise<LoginResponse> | undefined

function post<T>(path: string, data?: object): Promise<T> {
    return mutate<T>(path, 'POST', data)
}

function withSessionLock<T>(callback: () => Promise<T>): Promise<T> {
    const locks = globalThis.navigator?.locks
    return locks ? locks.request('auth-service:session', callback) : callback()
}

export function getLoginProviders(signal?: AbortSignal) {
    return request<ListResponse<LoginProvider>>(`${AUTH}/login-providers`, { signal })
}

export function login(identifier: string, password: string, providerId?: string) {
    const body: Record<string, string> = { login: identifier, password }
    if (providerId) body.provider_id = providerId
    return post<LoginResponse>(`${AUTH}/login`, body)
}

export function verifyMfa(challengeToken: string, code: string) {
    return withSessionLock(() => post<MessageResponse | null>(`${AUTH}/mfa/verify`, {
        challenge_token: challengeToken,
        code,
    }))
}

export function getMe(signal?: AbortSignal) {
    return request<UserProfile>(ME, { signal, recoverSession: false })
}

export function changePassword(currentPassword: string, newPassword: string) {
    return withAccessRecovery(() => withSessionLock(() => mutate<MessageResponse>(`${ME}/password`, 'POST', {
        old_password: currentPassword,
        new_password: newPassword,
    }, false)), false)
}

export function refreshSession() {
    refreshRequest ??= withSessionLock(() => post<LoginResponse>(`${AUTH}/refresh`)).finally(() => {
        refreshRequest = undefined
    })
    return refreshRequest
}

export function logout() {
    return withSessionLock(() => post<null>(`${AUTH}/logout`))
}

export function register(email: string, password: string, username: string) {
    return post<MessageResponse & { email: string }>(`${AUTH}/register`, { email, password, username })
}

export function isChallengeToken(value: unknown) {
    return typeof value === 'string' && CHALLENGE_TOKEN_PATTERN.test(value)
}

export function confirmEmail(token: string, signal?: AbortSignal) {
    return request<null>(`${AUTH}/confirm-email?${new URLSearchParams({ token })}`, { signal })
}

export function initResetPassword(email: string) {
    return post<MessageResponse>(`${AUTH}/reset-password`, { email })
}

export function confirmResetPassword(token: string, newPassword: string, confirmPassword: string) {
    return post<MessageResponse>(`${AUTH}/reset-password/confirm`, {
        token,
        new_password: newPassword,
        confirm_password: confirmPassword,
    })
}
