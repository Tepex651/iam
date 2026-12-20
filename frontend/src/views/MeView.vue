<script setup lang="ts">
    import { computed, nextTick, onUnmounted, ref, type PropType } from 'vue'
    import { useRoute, useRouter } from 'vue-router'
    import { changePassword, logout, type UserProfile } from '@/api/auth'
    import { ApiError, formErrors, getErrorMessage } from '@/api/client'
    import AccountLayout from '@/components/AccountLayout.vue'

    const props = defineProps({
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
    const passwordOpen = ref(false)
    const passwordTrigger = ref<HTMLButtonElement>()
    const currentPasswordInput = ref<HTMLInputElement>()
    const dates = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
    const initials = computed(() => (props.profile?.username.trim() || props.profile?.email || '')
        .split(/\s+/).slice(0, 2).map(part => Array.from(part)[0]).join('').toUpperCase())

    async function togglePasswordForm() {
        if (changingPassword.value) return
        passwordOpen.value = !passwordOpen.value
        if (!passwordOpen.value) {
            currentPassword.value = ''
            newPassword.value = ''
            confirmPassword.value = ''
            passwordFieldErrors.value = {}
            passwordError.value = ''
            passwordSuccess.value = ''
        }
        await nextTick()
        if (passwordOpen.value) currentPasswordInput.value?.focus()
        else passwordTrigger.value?.focus()
    }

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
  <AccountLayout>
    <template #actions>
      <RouterLink v-if="profile?.is_admin" class="administration-link" :to="{ name: 'admin-overview' }">
        Administration
      </RouterLink>
      <button v-if="profile" class="button" type="button" :disabled="signingOut || changingPassword" @click="signOut">
        {{ signingOut ? 'Signing out…' : 'Sign out' }}
      </button>
    </template>

    <h1>Your account</h1>
    <p v-if="errorMessage || sessionError" class="text-error account-error" role="alert">{{ errorMessage || sessionError }}</p>
    <div v-if="profile" class="profile-layout">
      <section class="account-panel" aria-labelledby="profile-title">
        <h2 id="profile-title">Profile</h2>
        <div class="profile-identity">
          <span class="initials" aria-hidden="true">{{ initials }}</span>
          <div class="identity-copy">
            <p class="username">{{ profile.username }}</p>
            <p class="profile-email">{{ profile.email }}</p>
          </div>
          <span v-if="profile.is_admin" class="admin-badge">Administrator</span>
        </div>
        <dl class="profile-dates">
          <div>
            <dt>Account created</dt>
            <dd><time :datetime="profile.created_at">{{ dates.format(new Date(profile.created_at)) }}</time></dd>
          </div>
          <div>
            <dt>Last sign-in</dt>
            <dd>
              <time v-if="profile.last_login_at" :datetime="profile.last_login_at">
                {{ dates.format(new Date(profile.last_login_at)) }}
              </time>
              <template v-else>No sign-in recorded</template>
            </dd>
          </div>
        </dl>
      </section>

      <section class="account-panel" aria-labelledby="password-title">
        <h2 id="password-title">IAM password</h2>
        <p id="password-help" class="password-help">Requires your current IAM password.</p>
        <button
          ref="passwordTrigger"
          class="button"
          type="button"
          aria-controls="password-form"
          aria-describedby="password-help"
          :aria-expanded="passwordOpen"
          :disabled="changingPassword || signingOut"
          @click="togglePasswordForm"
        >Change IAM password</button>
        <div id="password-form">
          <form
            v-if="passwordOpen"
            class="password-form"
            aria-labelledby="password-title"
            @submit.prevent="submitPasswordChange"
          >
            <div class="form-field">
              <label for="current-password">Current password</label>
              <input
                id="current-password"
                ref="currentPasswordInput"
                v-model="currentPassword"
                type="password"
                autocomplete="current-password"
                :aria-invalid="passwordFieldErrors.old_password ? true : undefined"
                :aria-describedby="passwordFieldErrors.old_password ? 'current-password-error' : undefined"
                :disabled="changingPassword"
                required
                @input="passwordFieldErrors.old_password = undefined"
              />
              <p v-if="passwordFieldErrors.old_password" id="current-password-error" class="text-error" role="alert">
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
              <p v-if="passwordFieldErrors.new_password" id="new-password-error" class="text-error" role="alert">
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
            <p v-if="passwordError" class="text-error" role="alert">{{ passwordError }}</p>
            <p v-if="passwordSuccess" class="password-success" role="status">{{ passwordSuccess }}</p>
            <div class="password-actions">
              <button class="button button--primary" type="submit" :disabled="changingPassword || signingOut">
                {{ changingPassword ? 'Saving…' : 'Save password' }}
              </button>
              <button class="button" type="button" :disabled="changingPassword" @click="togglePasswordForm">Cancel</button>
            </div>
          </form>
        </div>
      </section>
    </div>
  </AccountLayout>
</template>

<style scoped>
.administration-link {
  padding: var(--space-2);
  font-weight: 500;
}

h1 {
  margin-bottom: var(--space-6);
  color: var(--color-heading);
  font-size: var(--font-size-page-title);
  font-weight: 650;
  line-height: 1.25;
  letter-spacing: -0.02em;
}

.profile-layout {
  display: grid;
  align-items: start;
  gap: var(--space-4);
}

.account-panel {
  min-width: 0;
  padding: var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-panel);
  background: var(--color-surface);
}

.account-panel h2 {
  margin-bottom: var(--space-3);
  font-size: var(--font-size-section-title);
  font-weight: 600;
}

.profile-identity {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  padding-block: var(--space-2) var(--space-5);
  border-bottom: 1px solid var(--color-border);
}

.initials {
  display: grid;
  flex: none;
  width: 2.75rem;
  height: 2.75rem;
  place-items: center;
  border-radius: 50%;
  background: var(--color-info-background);
  color: var(--color-info);
  font-weight: 650;
}

.identity-copy {
  flex: 1 1 9rem;
  min-width: 0;
  overflow-wrap: anywhere;
}

.username {
  font-size: 1rem;
  font-weight: 650;
}

.profile-email,
.profile-dates dt,
.password-help {
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
}

.admin-badge {
  padding: var(--space-1) var(--space-2);
  border-radius: var(--radius-control);
  background: var(--color-info-background);
  color: var(--color-info);
  font-size: var(--font-size-label);
  font-weight: 600;
}

.profile-dates {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 9rem), 1fr));
  gap: var(--space-3);
  padding-top: var(--space-4);
}

.profile-dates dd {
  margin-top: var(--space-1);
  font-weight: 500;
}

.password-help,
.account-error {
  margin-bottom: var(--space-4);
}

.password-form {
  display: grid;
  gap: var(--space-3);
  margin-top: var(--space-4);
  padding-top: var(--space-4);
  border-top: 1px solid var(--color-border);
}

.password-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.password-success {
  color: var(--color-success);
}

@media (width >= 48rem) {
  .profile-layout {
    grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
  }
}
</style>
