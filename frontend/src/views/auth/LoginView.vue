<script setup lang="ts">
    import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
    import { useRoute, useRouter } from 'vue-router'
    import { getLoginProviders, login, verifyMfa, type LoginProvider } from '@/api/auth'
    import { ApiError, getErrorMessage } from '@/api/client'
    import AccountLayout from '@/components/AccountLayout.vue'

    const PROVIDERS_TIMEOUT_MS = 10_000

    const router = useRouter()
    const route = useRoute()
    const identifier = ref('')
    const password = ref('')
    const providers = ref<LoginProvider[]>([])
    const providerId = ref('')
    const providersStatus = ref<'loading' | 'ready' | 'error' | 'retrying'>('loading')
    const providerSelect = ref<HTMLSelectElement | null>(null)
    const retryButton = ref<HTMLButtonElement | null>(null)
    const identifierInput = ref<HTMLInputElement | null>(null)
    let providersRequest: AbortController | undefined
    const loginAttribute = computed(() => providers.value.find(item => item.id === providerId.value)?.login_attribute ?? 'mail')
    const loginLabels = { mail: 'Email', uid: 'Username', userPrincipalName: 'User principal name', sAMAccountName: 'Username' }
    const challengeToken = ref(route.meta.refreshChallenge ?? route.redirectedFrom?.meta.refreshChallenge ?? null)
    const code = ref('')
    const codeInput = ref<HTMLInputElement | null>(null)

    const isLoading = ref(false)
    const errorMessage = ref(route.meta.signInError ?? route.redirectedFrom?.meta.signInError ?? '')

    onMounted(() => {
        codeInput.value?.focus()
        void loadLoginProviders()
    })
    onUnmounted(() => {
        const request = providersRequest
        providersRequest = undefined
        request?.abort()
    })

    async function loadLoginProviders() {
        if (providersRequest) return

        const request = new AbortController()
        providersRequest = request
        providersStatus.value = providersStatus.value === 'error' ? 'retrying' : 'loading'
        const timeout = window.setTimeout(() => request.abort(), PROVIDERS_TIMEOUT_MS)

        try {
            const response = await getLoginProviders(request.signal)
            request.signal.throwIfAborted()
            if (!Array.isArray(response?.data)) throw new Error('Invalid login providers response')

            const restoreFocus = retryButton.value === document.activeElement
            providers.value = response.data
            providersStatus.value = 'ready'
            if (restoreFocus) {
                await nextTick()
                if (document.activeElement === document.body) {
                    const target = isLoading.value ? identifierInput.value : providerSelect.value ?? identifierInput.value
                    target?.focus()
                }
            }
        } catch {
            if (providersRequest === request) providersStatus.value = 'error'
        } finally {
            window.clearTimeout(timeout)
            if (providersRequest === request) providersRequest = undefined
        }
    }

    function changeProvider() {
        identifier.value = ''
        password.value = ''
        errorMessage.value = ''
    }

    async function handleSubmit() {
        if (isLoading.value) return

        isLoading.value = true
        errorMessage.value = ''

        try {
            if (challengeToken.value) {
                await verifyMfa(challengeToken.value, code.value)
            } else {
                const result = await login(identifier.value, password.value, providerId.value || undefined)
                password.value = ''

                if (result?.challenge_token) {
                    challengeToken.value = result.challenge_token
                    await nextTick()
                    codeInput.value?.focus()
                    return
                }
            }

            challengeToken.value = null
            code.value = ''
            const destination = route.meta.signInDestination ?? route.redirectedFrom
            await router.replace(destination?.meta.requiresAuth
                ? { path: destination.path, query: destination.query, hash: destination.hash }
                : '/me')
        } catch (error) {
            if (challengeToken.value && error instanceof ApiError
                && (error.status === 401 || error.code === 'account_disabled')) {
                backToSignIn()
            }
            errorMessage.value = getErrorMessage(error, 'Unable to sign in.')
        } finally {
            isLoading.value = false
        }
    }

    function backToSignIn() {
        challengeToken.value = null
        code.value = ''
        errorMessage.value = ''
        void nextTick(() => identifierInput.value?.focus())
    }

    function pasteCode(event: ClipboardEvent) {
        const pasted = event.clipboardData?.getData('text').replace(/\s/g, '')
        if (pasted && /^[0-9]{6}$/.test(pasted)) {
            event.preventDefault()
            code.value = pasted
        }
    }
</script>

<template>
  <AccountLayout centered>
    <section class="sign-in-card" aria-labelledby="sign-in-title">
      <header class="sign-in-header">
        <h1 id="sign-in-title">{{ challengeToken ? 'Verify your sign-in' : 'Sign in' }}</h1>
        <p v-if="challengeToken">Enter the six-digit code from your authenticator app.</p>
      </header>

      <p v-if="!challengeToken && route.query.email_confirmation === 'success'" class="feedback success" role="status">
        Email verified. You can now sign in.
      </p>
      <p v-else-if="!challengeToken && route.query.email_confirmation === 'invalid'" class="feedback text-error" role="alert">
        This email verification link is invalid, expired, or already used.
      </p>

      <form class="sign-in-form" aria-labelledby="sign-in-title" @submit.prevent="handleSubmit">
        <div v-if="challengeToken" class="form-field">
          <label for="mfa-code">Authenticator code</label>
          <input
            id="mfa-code"
            ref="codeInput"
            v-model.trim="code"
            class="mfa-code"
            type="text"
            inputmode="numeric"
            autocomplete="one-time-code"
            pattern="[0-9]{6}"
            maxlength="6"
            required
            @paste="pasteCode"
          />
        </div>
        <template v-else>
          <div v-if="providersStatus !== 'ready'" class="provider-feedback">
            <p v-if="providersStatus === 'error'" role="status">
              Directory sign-in is temporarily unavailable. You can still use a local account.
            </p>
            <p v-else role="status">Loading sign-in options…</p>
            <button
              v-if="providersStatus !== 'loading'"
              ref="retryButton"
              class="button button--text"
              type="button"
              :aria-disabled="providersStatus === 'retrying'"
              @click="loadLoginProviders"
            >Retry</button>
          </div>
          <div v-else-if="providers.length" class="form-field">
            <label for="login-provider">Sign in with</label>
            <select id="login-provider" ref="providerSelect" v-model="providerId" :disabled="isLoading" @change="changeProvider">
              <option value="">Local account</option>
              <option v-for="provider in providers" :key="provider.id" :value="provider.id">{{ provider.name }}</option>
            </select>
          </div>
          <div class="form-field">
            <label for="email">{{ loginLabels[loginAttribute] }}</label>
            <input
              id="email"
              ref="identifierInput"
              v-model.trim="identifier"
              :type="loginAttribute === 'mail' ? 'email' : 'text'"
              :autocomplete="loginAttribute === 'mail' ? 'email' : 'username'"
              required
            />
          </div>

          <div class="form-field">
            <div class="password-label">
              <label for="password">Password</label>
              <RouterLink v-if="!providerId" to="/reset-password">Forgot password?</RouterLink>
            </div>
            <input
              id="password"
              v-model="password"
              type="password"
              autocomplete="current-password"
              required
            />
          </div>
        </template>

        <p v-if="errorMessage" class="feedback text-error" role="alert">{{ errorMessage }}</p>
        <button class="button button--primary submit-button" type="submit" :disabled="isLoading">
          <template v-if="challengeToken">{{ isLoading ? 'Verifying…' : 'Verify code' }}</template>
          <template v-else>{{ isLoading ? 'Signing in…' : 'Sign in' }}</template>
        </button>
        <button v-if="challengeToken" class="button button--text back-button" type="button" :disabled="isLoading" @click="backToSignIn">
          Back to sign in
        </button>
      </form>

      <footer v-if="!challengeToken" class="sign-in-footer">
        <RouterLink to="/register">Create account</RouterLink>
      </footer>
    </section>
  </AccountLayout>
</template>

<style scoped>
.sign-in-card {
  width: min(100%, 26.25rem);
  min-width: 0;
  padding: var(--space-6);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-panel);
  background: var(--color-surface);
}

.sign-in-header {
  margin-bottom: var(--space-5);
}

.sign-in-header h1 {
  color: var(--color-heading);
  font-size: var(--font-size-page-title);
  font-weight: 650;
  line-height: 1.25;
  letter-spacing: -0.02em;
}

.sign-in-header p {
  margin-top: var(--space-2);
  color: var(--color-text-muted);
}

.sign-in-form {
  display: grid;
  gap: var(--space-4);
}

.provider-feedback {
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
}

.password-label {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-1) var(--space-2);
}

.password-label a,
.sign-in-footer {
  font-size: var(--font-size-secondary);
}

.password-label a {
  padding: 0;
}

.form-field .mfa-code {
  letter-spacing: 0.14em;
  font-variant-numeric: tabular-nums;
}

.feedback {
  padding: var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-control);
  background: var(--color-background-soft);
  overflow-wrap: anywhere;
}

.sign-in-card > .feedback {
  margin-bottom: var(--space-4);
}

.success {
  color: var(--color-success);
  background: var(--color-success-background);
}

.submit-button {
  width: 100%;
}

.back-button {
  justify-self: center;
}

.sign-in-footer {
  margin-top: var(--space-5);
  padding-top: var(--space-4);
  border-top: 1px solid var(--color-border);
  text-align: center;
}

@media (width < 24rem) {
  .sign-in-card {
    padding: var(--space-5);
  }
}
</style>
