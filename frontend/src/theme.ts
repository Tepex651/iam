import { computed, onMounted, onUnmounted, ref } from 'vue'

export type Theme = 'light' | 'dark'

// Retain the preference already saved by the admin console.
const themeKey = 'auth-service:admin-theme'

function readPreference(): Theme | undefined {
  try {
    const value = localStorage.getItem(themeKey)
    if (value === 'light' || value === 'dark') return value
  } catch {
    // The theme can still be selected for this visit.
  }
}

const preference = ref(readPreference())

export function useTheme() {
  const system = window.matchMedia('(prefers-color-scheme: dark)')
  const systemDark = ref(system.matches)
  const theme = computed(() => preference.value ?? (systemDark.value ? 'dark' : 'light'))

  function syncSystemTheme() {
    systemDark.value = system.matches
  }

  function setTheme(value: Theme) {
    preference.value = value
    try {
      localStorage.setItem(themeKey, value)
    } catch {
      // The in-memory preference remains available during navigation.
    }
  }

  onMounted(() => {
    system.addEventListener('change', syncSystemTheme)
    syncSystemTheme()
  })
  onUnmounted(() => system.removeEventListener('change', syncSystemTheme))

  return { theme, setTheme }
}
