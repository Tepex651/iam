import { computed, ref, shallowRef, watchEffect } from 'vue'

import { getErrorMessage, type ListResponse } from '@/api/client'

export function useAccessPage<T>(
  load: (limit: number, offset: number, signal: AbortSignal) => Promise<ListResponse<T>> | undefined,
  errorMessage: string,
) {
  const limit = 25
  const page = ref(1)
  const offset = computed(() => (page.value - 1) * limit)
  const loading = ref(false)
  const error = ref('')
  const result = shallowRef<ListResponse<T>>({ data: [], count: 0 })
  const revision = ref(0)

  watchEffect(onCleanup => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    void revision.value
    const pending = load(limit, offset.value, controller.signal)
    loading.value = Boolean(pending)
    error.value = ''
    result.value = { data: [], count: 0 }

    pending?.then(response => {
      if (!controller.signal.aborted) result.value = response
    }).catch(cause => {
      if (!controller.signal.aborted) error.value = getErrorMessage(cause, errorMessage)
    }).finally(() => {
      if (!controller.signal.aborted) loading.value = false
    })
  })

  function reload() {
    revision.value++
  }

  return { page, offset, limit, loading, error, result, reload }
}
