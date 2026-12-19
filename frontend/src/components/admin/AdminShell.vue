<script setup lang="ts">
import '@fontsource-variable/inter'
import '@/assets/admin.css'

import { computed, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { logout } from '@/api/auth'
import { getErrorMessage } from '@/api/client'
import AdminNavigation from './AdminNavigation.vue'

type Theme = 'light' | 'dark'

const themeKey = 'auth-service:admin-theme'
const systemTheme = window.matchMedia('(prefers-color-scheme: dark)')
const desktop = window.matchMedia('(min-width: 48rem)')

function savedTheme(): Theme | undefined {
  try {
    const value = localStorage.getItem(themeKey)
    if (value === 'light' || value === 'dark') return value
  } catch {
    // Theme switching also works when browser storage is unavailable.
  }
}

const preference = ref(savedTheme())
const systemDark = ref(systemTheme.matches)
const theme = computed(() => preference.value ?? (systemDark.value ? 'dark' : 'light'))

function setTheme(value: Theme) {
  preference.value = value
  try {
    localStorage.setItem(themeKey, value)
  } catch {
    // Keep the selected theme for the current console visit.
  }
}

const route = useRoute()
const router = useRouter()
const profile = computed(() => route.meta.profile)
const drawer = ref<HTMLDialogElement>()
const drawerOpen = ref(false)
const account = ref<HTMLElement>()
const content = ref<HTMLElement>()
const signingOut = ref(false)
const signOutError = ref('')

function openDrawer() {
  const dialog = drawer.value
  if (!dialog || dialog.open) return
  dialog.showModal()
  drawerOpen.value = true
}

function closeDrawer() {
  drawer.value?.close()
  drawerOpen.value = false
}

function closeOnCurrentLink(event: MouseEvent) {
  if (event.target instanceof HTMLAnchorElement && event.target.href === window.location.href) {
    closeDrawer()
  }
}

function onSystemThemeChange(event: MediaQueryListEvent) {
  systemDark.value = event.matches
}

function onDesktop(event: MediaQueryListEvent) {
  if (event.matches && drawerOpen.value) {
    closeDrawer()
    content.value?.focus()
  }
}

watch(() => route.fullPath, () => {
  if (drawerOpen.value) {
    closeDrawer()
    content.value?.focus()
  }
  account.value?.hidePopover()
}, { flush: 'post' })

systemTheme.addEventListener('change', onSystemThemeChange)
desktop.addEventListener('change', onDesktop)
onUnmounted(() => {
  systemTheme.removeEventListener('change', onSystemThemeChange)
  desktop.removeEventListener('change', onDesktop)
})

async function signOut() {
  if (signingOut.value) return
  signingOut.value = true
  signOutError.value = ''
  try {
    await logout()
    await router.replace({ name: 'login' })
  } catch (error) {
    signOutError.value = getErrorMessage(error, 'Unable to sign out.')
  } finally {
    signingOut.value = false
  }
}
</script>

<template>
  <div class="admin-shell" :data-theme="theme">
    <a class="skip-link" href="#admin-content" @click.prevent="content?.focus()">Skip to content</a>
    <aside class="admin-sidebar">
      <div class="admin-brand">IAM Console</div>
      <AdminNavigation v-if="profile?.is_admin" />
    </aside>

    <div class="admin-workspace">
      <header class="admin-toolbar">
        <button
          v-if="profile?.is_admin"
          class="button drawer-trigger"
          aria-controls="admin-drawer"
          :aria-expanded="drawerOpen"
          type="button"
          @click="openDrawer"
        >Menu</button>

        <div class="toolbar-actions">
          <div class="theme-control" role="group" aria-label="Color theme">
            <button type="button" :aria-pressed="theme === 'light'" @click="setTheme('light')">Light</button>
            <button type="button" :aria-pressed="theme === 'dark'" @click="setTheme('dark')">Dark</button>
          </div>
          <template v-if="profile">
            <button class="button account-trigger" type="button" popovertarget="admin-account">
              <span class="account-initial" aria-hidden="true">{{ (profile.username || profile.email).slice(0, 1) }}</span>
              Account
            </button>
            <div id="admin-account" ref="account" class="account-popover" popover aria-label="Account">
              <div class="account-identity">
                <p>{{ profile.username }}</p>
                <p>{{ profile.email }}</p>
              </div>
              <RouterLink :to="{ name: 'me' }">Your profile</RouterLink>
              <button class="button button--text" type="button" :disabled="signingOut" @click="signOut">
                {{ signingOut ? 'Signing out…' : 'Sign out' }}
              </button>
              <p v-if="signOutError" class="text-error" role="alert">{{ signOutError }}</p>
            </div>
          </template>
        </div>
      </header>

      <main id="admin-content" ref="content" class="admin-content" tabindex="-1">
        <RouterView />
      </main>
    </div>

    <dialog
      v-if="profile?.is_admin"
      id="admin-drawer"
      ref="drawer"
      class="admin-drawer"
      aria-labelledby="admin-drawer-title"
      @close="drawerOpen = drawer?.open ?? false"
      @click.self="closeDrawer"
    >
      <div class="drawer-content">
        <div class="drawer-heading">
          <h2 id="admin-drawer-title" class="admin-brand">IAM Console</h2>
          <button class="button" type="button" autofocus @click="closeDrawer">Close</button>
        </div>
        <AdminNavigation @click="closeOnCurrentLink" />
      </div>
    </dialog>
  </div>
</template>

<style scoped>
.admin-shell {
  display: grid;
  grid-template-columns: 14.5rem minmax(0, 1fr);
  min-height: 100dvh;
  --toolbar-height: 4rem;
}

.admin-sidebar {
  position: sticky;
  top: 0;
  height: 100dvh;
  overflow-y: auto;
  padding: var(--space-4);
  background: var(--color-surface);
  border-inline-end: 1px solid var(--color-border);
}

.admin-brand {
  display: flex;
  align-items: center;
  min-height: var(--control-height);
  margin-bottom: var(--space-6);
  padding-inline: var(--space-3);
  color: var(--color-heading);
  font-size: 1rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.admin-toolbar {
  position: sticky;
  top: 0;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  column-gap: var(--space-2);
  min-height: var(--toolbar-height);
  padding-inline: var(--page-padding);
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface);
}

.toolbar-actions,
.theme-control,
.account-trigger,
.drawer-heading {
  display: flex;
  align-items: center;
}

.toolbar-actions {
  gap: var(--space-3);
  margin-inline-start: auto;
}

.theme-control {
  height: var(--control-height);
  gap: var(--space-1);
  padding: var(--space-1);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-control);
  background: var(--color-background-soft);
}

.theme-control button {
  align-self: stretch;
  min-width: 2.8rem;
  padding-inline: var(--space-2);
  border: 1px solid transparent;
  border-radius: calc(var(--radius-control) - var(--space-1));
  background: transparent;
  color: var(--color-text-muted);
  font: inherit;
  font-size: var(--font-size-secondary);
  cursor: pointer;
}

.theme-control button:hover {
  color: var(--color-heading);
}

.theme-control button[aria-pressed="true"] {
  border-color: var(--color-border);
  background: var(--color-surface);
  color: var(--color-heading);
  font-weight: 600;
}

.account-trigger {
  gap: var(--space-2);
}

.account-initial {
  display: grid;
  place-items: center;
  width: 1.5rem;
  height: 1.5rem;
  border-radius: 50%;
  color: var(--color-info);
  background: var(--color-info-background);
  font-weight: 650;
  text-transform: uppercase;
}

.account-popover {
  position: fixed;
  inset: calc(var(--toolbar-height) - var(--space-1)) var(--page-padding) auto auto;
  width: min(17rem, calc(100% - 2 * var(--page-padding)));
  margin: 0;
  padding: var(--space-2);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-panel);
  background: var(--color-surface);
  color: var(--color-text);
  overflow-wrap: anywhere;
}

.account-identity {
  margin-bottom: var(--space-1);
  padding: var(--space-2);
  border-bottom: 1px solid var(--color-border);
}

.account-identity p:first-child {
  font-weight: 600;
}

.account-identity p + p {
  color: var(--color-text-muted);
  font-size: var(--font-size-secondary);
}

.account-popover :is(a, button) {
  display: flex;
  align-items: center;
  width: 100%;
  padding-inline: var(--space-2);
  border-radius: var(--radius-control);
  text-decoration: none;
}

.account-popover a {
  min-height: var(--control-height);
}

.account-popover .text-error {
  padding: var(--space-2);
}

.skip-link {
  position: fixed;
  z-index: 2;
  top: var(--space-2);
  left: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-control);
  background: var(--color-surface);
  transform: translateY(-150%);
}

.skip-link:focus {
  transform: none;
}

.admin-content {
  width: 100%;
  max-width: 88rem;
  min-width: 0;
  margin-inline: auto;
  padding: var(--page-padding);
  scroll-margin-top: var(--toolbar-height);
  container: admin-content / inline-size;
}

.admin-drawer,
.drawer-trigger {
  display: none;
}

@media (width < 48rem) {
  .admin-shell {
    grid-template-columns: minmax(0, 1fr);
  }

  .admin-sidebar {
    display: none;
  }

  .drawer-trigger {
    display: inline-block;
  }

  .admin-drawer[open] {
    display: block;
    position: fixed;
    inset: 0 auto 0 0;
    width: min(19rem, calc(100% - 2rem));
    max-width: none;
    max-height: none;
    height: 100dvh;
    padding: 0;
    border: 0;
    border-inline-end: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-text);
  }

  .admin-drawer::backdrop {
    background: var(--color-backdrop);
  }

  .drawer-content {
    min-height: 100%;
    padding: var(--space-4);
  }

  .drawer-heading {
    justify-content: space-between;
    gap: var(--space-2);
    margin-bottom: var(--space-6);
  }

  .drawer-heading .admin-brand {
    margin-bottom: 0;
  }
}

@media (width < 24rem) {
  .account-initial {
    display: none;
  }
}

@media (prefers-reduced-motion: no-preference) {
  .admin-drawer[open] {
    animation: reveal-drawer 180ms ease-out;
  }
}

@keyframes reveal-drawer {
  from { transform: translateX(-100%); }
  to { transform: translateX(0); }
}
</style>
