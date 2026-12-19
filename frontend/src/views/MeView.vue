<script setup lang="ts">
    import { onUnmounted, ref, type PropType } from 'vue'
    import { useRoute, useRouter } from 'vue-router'
    import { changePassword, logout, type UserProfile } from '@/api/auth'
    import { ApiError, formErrors, getErrorMessage } from '@/api/client'
    import AuthLayout from '@/components/AuthLayout.vue'

    defineProps({
        profile: { type: Object as PropType<UserProfile | null>, default: null },
        sessionError: { type: String, default: '' },
    })

    const router = useRouter()
    const route = useRoute()
    const errorMessage = ref('')
    const signingOut = ref(false)
    let unmounted = false
    const currentPassword = ref('')
    const newPassword = ref('')
    const confirmPassword = ref('')
    const changingPassword = ref(false)
    const passwordFields = ['old_password', 'new_password'] as const
    const passwordFieldErrors = ref<Partial<Record<(typeof passwordFields)[number], string>>>({})
    const passwordError = ref('')
    const passwordSuccess = ref('')

    async function submitPasswordChange() {
        if (changingPassword.value || signingOut.value) return

        passwordError.value = ''
        passwordFieldErrors.value = {}
        passwordSuccess.value = ''
        if (newPassword.value !== confirmPassword.value) {
            passwordError.value = 'New passwords do not match.'
            return
        }

        changingPassword.value = true
        const submit = () => changePassword(currentPassword.value, newPassword.value)
        try {
            let result
            try {
                result = await submit()
            } catch (error) {
                if (!(error instanceof ApiError) || error.code !== 'invalid_session') throw error
                if (unmounted) return
                // Re-enter the guard even when the current URL stays the same.
                const failure = await router.replace({ path: route.path, query: route.query, hash: route.hash, force: true })
                if (failure || unmounted || !route.meta.profile) return
                result = await submit()
            }
            currentPassword.value = ''
            newPassword.value = ''
            confirmPassword.value = ''
            passwordSuccess.value = result.message
        } catch (error) {
            const feedback = formErrors(error, passwordFields, 'Unable to change your password.')
            passwordError.value = feedback.message
            passwordFieldErrors.value = feedback.fields
        } finally {
            changingPassword.value = false
        }
    }

    async function signOut() {
        signingOut.value = true
        errorMessage.value = ''
        try {
            await logout()
            await router.replace('/login')
        } catch (error) {
            errorMessage.value = getErrorMessage(error, 'Unable to sign out.')
        } finally {
            signingOut.value = false
        }
    }

    onUnmounted(() => { unmounted = true })
</script>

<template>
  <AuthLayout>
    <header class="auth-header">
      <h1>Your profile</h1>
    </header>

    <template v-if="profile">
      <dl>
        <dt>Username</dt>
        <dd>{{ profile.username }}</dd>
        <dt>Email</dt>
        <dd>{{ profile.email }}</dd>
      </dl>
      <nav v-if="profile.is_admin" class="profile-navigation" aria-label="Administration">
        <RouterLink :to="{ name: 'admin-overview' }">Overview</RouterLink>
        <RouterLink :to="{ name: 'admin-users' }">Users</RouterLink>
        <RouterLink :to="{ name: 'identity-providers' }">Identity providers</RouterLink>
      </nav>
      <form
        class="auth-form password-form"
        aria-labelledby="change-password-title"
        @submit.prevent="submitPasswordChange"
      >
        <h2 id="change-password-title">Change password</h2>
        <div class="form-field">
          <label for="current-password">Current password</label>
          <input
            id="current-password"
            v-model="currentPassword"
            type="password"
            autocomplete="current-password"
            :aria-invalid="passwordFieldErrors.old_password ? true : undefined"
            :aria-describedby="passwordFieldErrors.old_password ? 'current-password-error' : undefined"
            :disabled="changingPassword"
            required
            @input="passwordFieldErrors.old_password = undefined"
          />
          <p v-if="passwordFieldErrors.old_password" id="current-password-error" class="form-error" role="alert">
            {{ passwordFieldErrors.old_password }}
          </p>
        </div>
        <div class="form-field">
          <label for="new-password">New password</label>
          <input
            id="new-password"
            v-model="newPassword"
            type="password"
            autocomplete="new-password"
            :aria-invalid="passwordFieldErrors.new_password ? true : undefined"
            :aria-describedby="passwordFieldErrors.new_password ? 'new-password-error' : undefined"
            :disabled="changingPassword"
            required
            @input="passwordFieldErrors.new_password = undefined"
          />
          <p v-if="passwordFieldErrors.new_password" id="new-password-error" class="form-error" role="alert">
            {{ passwordFieldErrors.new_password }}
          </p>
        </div>
        <div class="form-field">
          <label for="confirm-password">Confirm new password</label>
          <input
            id="confirm-password"
            v-model="confirmPassword"
            type="password"
            autocomplete="new-password"
            :disabled="changingPassword"
            required
          />
        </div>
        <p v-if="passwordError" class="form-error" role="alert">{{ passwordError }}</p>
        <p v-if="passwordSuccess" role="status">{{ passwordSuccess }}</p>
        <button type="submit" :disabled="changingPassword || signingOut">
          {{ changingPassword ? 'Changing password…' : 'Change password' }}
        </button>
      </form>
      <button class="button" type="button" :disabled="signingOut || changingPassword" @click="signOut">Sign out</button>
    </template>
    <p v-if="errorMessage || sessionError" class="form-error" role="alert">{{ errorMessage || sessionError }}</p>
  </AuthLayout>
</template>

<style scoped>
.profile-navigation {
  margin-top: 1rem;
}

.password-form {
  margin-block: 1rem;
}

.form-error {
  color: var(--color-error);
}
</style>
