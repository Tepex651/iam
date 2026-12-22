import { nextTick, ref } from 'vue'
import { createRouter, createWebHistory, type RouteLocationNormalized, type RouteRecordRaw } from 'vue-router'

import { getMe, refreshSession, type UserProfile } from '@/api/auth'
import { ApiError, getErrorMessage, isAccountUnavailable, isInvalidSession, setAccessRecovery } from '@/api/client'
import ConfirmEmailView from '@/views/auth/ConfirmEmailView.vue'
import ConfirmResetPasswordView from '@/views/auth/ConfirmResetPasswordView.vue'
import LoginView from '@/views/auth/LoginView.vue'
import MeView from '@/views/MeView.vue'
import RegisterView from '@/views/auth/RegisterView.vue'
import ResetPasswordView from '@/views/auth/ResetPasswordView.vue'

declare module 'vue-router' {
    interface RouteMeta {
        requiresAuth?: boolean
        profile?: UserProfile
        refreshChallenge?: string
        signInDestination?: RouteLocationNormalized
        signInError?: string
        sessionError?: string
    }
}

const AdminUsersView = () => import('@/views/admin/AdminUsersView.vue')
const AdminAccessManagementView = () => import('@/views/admin/AdminAccessManagementView.vue')
const AdminRoleEditorView = () => import('@/views/admin/AdminRoleEditorView.vue')

const routes: RouteRecordRaw[] = [
    { path: '/login', name: 'login', component: LoginView },
    {
        path: '/me',
        name: 'me',
        component: MeView,
        meta: { requiresAuth: true },
        props: route => ({ profile: route.meta.profile, sessionError: route.meta.sessionError }),
    },
    {
        path: '/admin',
        component: () => import('@/components/admin/AdminShell.vue'),
        meta: { requiresAuth: true },
        children: [
            {
                path: 'overview',
                alias: '',
                name: 'admin-overview',
                component: () => import('@/views/admin/AdminOverviewView.vue'),
                props: route => ({ sessionError: route.meta.sessionError }),
            },
            {
                path: 'identity-providers',
                name: 'identity-providers',
                component: () => import('@/views/admin/IdentityProvidersView.vue'),
                props: route => ({ sessionError: route.meta.sessionError }),
            },
            {
                path: 'users',
                name: 'admin-users',
                component: AdminUsersView,
                props: route => ({ sessionError: route.meta.sessionError }),
            },
            {
                path: 'users/:userId',
                name: 'admin-user-details',
                component: () => import('@/views/admin/AdminUserProfileView.vue'),
                props: route => ({
                    userId: route.params.userId,
                    viewerId: route.meta.profile?.id,
                    sessionError: route.meta.sessionError,
                }),
            },
            {
                path: 'applications',
                name: 'admin-applications',
                component: () => import('@/views/admin/AdminApplicationsView.vue'),
                props: route => ({ sessionError: route.meta.sessionError }),
            },
            {
                path: 'applications/:clientId',
                name: 'admin-application-details',
                component: () => import('@/views/admin/AdminApplicationDetailView.vue'),
                props: route => ({ clientId: route.params.clientId, sessionError: route.meta.sessionError }),
            },
            {
                path: 'roles',
                name: 'admin-roles',
                component: AdminAccessManagementView,
                props: route => ({ tab: 'roles', sessionError: route.meta.sessionError }),
            },
            {
                path: 'permissions',
                name: 'admin-permissions',
                component: AdminAccessManagementView,
                props: route => ({ tab: 'permissions', sessionError: route.meta.sessionError }),
            },
            {
                path: 'roles/new',
                name: 'admin-role-create',
                component: AdminRoleEditorView,
                props: route => ({ sessionError: route.meta.sessionError }),
            },
            {
                path: 'roles/:roleId',
                name: 'admin-role-detail',
                component: AdminRoleEditorView,
                props: route => ({ roleId: route.params.roleId, sessionError: route.meta.sessionError }),
            },
        ],
    },
    { path: '/register', component: RegisterView },
    { path: '/confirm-email', component: ConfirmEmailView },
    { path: '/reset-password', component: ResetPasswordView },
    { path: '/reset-password/confirm', component: ConfirmResetPasswordView },
    {
        path: '/',
        redirect: '/login',
    },
]

const router = createRouter({
    history: createWebHistory(),
    routes,
})

export const protectedViewBlocked = ref(false)
let sessionCheck: AbortController | undefined
let pendingSignIn: Pick<RouteLocationNormalized['meta'], 'refreshChallenge' | 'signInDestination' | 'signInError'> | undefined
let redirectingToSignIn: Promise<unknown> | undefined

const signIn = { name: 'login', replace: true }

function refreshRejected(error: unknown): boolean {
    return isAccountUnavailable(error) || (error instanceof ApiError && error.status === 401)
}

function signInDetails(destination: RouteLocationNormalized, challenge?: string, error?: unknown) {
    return {
        signInDestination: destination,
        refreshChallenge: challenge,
        signInError: isAccountUnavailable(error) ? getErrorMessage(error, 'Unable to access your account.') : undefined,
    }
}

function redirectToSignIn(challenge?: string, error?: unknown) {
    const destination = router.currentRoute.value
    if (!destination.meta.requiresAuth || redirectingToSignIn) return redirectingToSignIn
    protectedViewBlocked.value = true
    pendingSignIn = signInDetails(destination, challenge, error)
    // Unmount protected content before navigating, including editors with leave guards.
    redirectingToSignIn = nextTick().then(() => router.replace(signIn)).finally(() => {
        pendingSignIn = undefined
        redirectingToSignIn = undefined
    })
    return redirectingToSignIn
}

setAccessRecovery(async (error, canRefresh, signal) => {
    if (protectedViewBlocked.value || !router.currentRoute.value.meta.requiresAuth) return false
    if (isAccountUnavailable(error) || !canRefresh) {
        await redirectToSignIn(undefined, error)
        return false
    }
    try {
        const result = await refreshSession()
        signal?.throwIfAborted()
        if (!result.challenge_token) return true
        await redirectToSignIn(result.challenge_token)
    } catch (refreshError) {
        signal?.throwIfAborted()
        if (!refreshRejected(refreshError)) throw refreshError
        await redirectToSignIn(undefined, refreshError)
    }
    return false
})

router.beforeEach(async to => {
    sessionCheck?.abort()
    if (!to.meta.requiresAuth) {
        if (to.name === 'login') Object.assign(to.meta, pendingSignIn)
        return
    }

    const controller = new AbortController()
    sessionCheck = controller
    const { signal } = controller
    try {
        try {
            to.meta.profile = await getMe(signal)
        } catch (error) {
            if (signal.aborted || !isInvalidSession(error)) throw error
            const result = await refreshSession()
            signal.throwIfAborted()
            if (result.challenge_token) {
                to.meta.refreshChallenge = result.challenge_token
                return signIn
            }
            to.meta.profile = await getMe(signal)
        }
    } catch (error) {
        if (signal.aborted) return false
        if (refreshRejected(error)) {
            if (isAccountUnavailable(error)) to.meta.signInError = getErrorMessage(error, 'Unable to access your account.')
            return signIn
        }
        to.meta.sessionError = getErrorMessage(error, 'Unable to check your session.')
    } finally {
        if (sessionCheck === controller) sessionCheck = undefined
    }
})

router.afterEach((to, _from, failure) => {
    if (!failure && (!to.meta.requiresAuth || to.meta.profile)) protectedViewBlocked.value = false
})

export default router
