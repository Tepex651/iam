import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

import { getMe, refreshSession, type UserProfile } from '@/api/auth'
import { ApiError, getErrorMessage } from '@/api/client'
import ConfirmEmailView from '@/views/auth/ConfirmEmailView.vue'
import ConfirmResetPasswordView from '@/views/auth/ConfirmResetPasswordView.vue'
import LoginView from '@/views/auth/LoginView.vue'
import MeView from '@/views/MeView.vue'
import RegisterView from '@/views/auth/RegisterView.vue'
import ResetPasswordView from '@/views/auth/ResetPasswordView.vue'

declare module 'vue-router' {
    interface RouteMeta {
        requiresAuth?: boolean
        requiresAdmin?: boolean
        profile?: UserProfile
        refreshChallenge?: string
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
        meta: { requiresAuth: true, requiresAdmin: true },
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

async function checkSession(signal: AbortSignal) {
    try {
        return { profile: await getMe(signal) }
    } catch (error) {
        if (!(error instanceof ApiError) || error.code !== 'invalid_session' || signal.aborted) throw error
    }

    const result = await refreshSession()
    signal.throwIfAborted()
    if (result.challenge_token) {
        return { refreshChallenge: result.challenge_token }
    }
    return { profile: await getMe(signal) }
}

let sessionCheck: AbortController | undefined

router.beforeEach(async to => {
    sessionCheck?.abort()
    if (!to.meta.requiresAuth) return

    const controller = new AbortController()
    sessionCheck = controller
    const { signal } = controller
    const signIn = { name: 'login', replace: true }
    try {
        const session = await checkSession(signal)
        if (signal.aborted) return false
        if (session.refreshChallenge) {
            // The sign-in view reads this from redirectedFrom, outside the URL and history state.
            to.meta.refreshChallenge = session.refreshChallenge
            return signIn
        }
        to.meta.profile = session.profile
        if (to.meta.requiresAdmin && !session.profile?.is_admin) return { name: 'me', replace: true }
    } catch (error) {
        if (signal.aborted) return false
        if (error instanceof ApiError && (
            error.status === 401 || error.code === 'account_disabled'
            || (error.status === 403 && (!error.code || error.code === 'forbidden'))
        )) {
            return signIn
        }
        to.meta.sessionError = getErrorMessage(error, 'Unable to check your session.')
    } finally {
        if (sessionCheck === controller) sessionCheck = undefined
    }
})

export default router
