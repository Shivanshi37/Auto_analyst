/**
 * useTheme.ts
 *
 * Applies the theme to <html data-theme> and keeps it in sync with the
 * OS preference when the mode is 'system'.
 *
 * The initial value is applied by an inline script in index.html to
 * avoid a flash of the wrong theme; this hook takes over afterwards.
 */

import { useCallback, useEffect } from 'react'
import { useSettingsStore } from '@/store/settingsStore'
import { StorageKeys, writeRaw } from '@/utils/storage'
import type { ThemeMode } from '@/types/settings'

const MEDIA_QUERY = '(prefers-color-scheme: dark)'

function resolveTheme(mode: ThemeMode): 'light' | 'dark' {
  if (mode === 'system') {
    return window.matchMedia(MEDIA_QUERY).matches ? 'dark' : 'light'
  }
  return mode
}

export function useTheme() {
  const theme = useSettingsStore((state) => state.theme)
  const update = useSettingsStore((state) => state.update)

  useEffect(() => {
    const apply = () => {
      const resolved = resolveTheme(theme)
      document.documentElement.setAttribute('data-theme', resolved)
      // Mirrored to a standalone key so the pre-paint script in
      // index.html can read it without parsing the whole settings blob.
      writeRaw(StorageKeys.theme, theme)
    }

    apply()

    if (theme !== 'system') return

    const media = window.matchMedia(MEDIA_QUERY)
    media.addEventListener('change', apply)
    return () => media.removeEventListener('change', apply)
  }, [theme])

  const setTheme = useCallback(
    (mode: ThemeMode) => update('theme', mode),
    [update],
  )

  /** Cycles light -> dark -> light, resolving 'system' first. */
  const toggleTheme = useCallback(() => {
    const resolved = resolveTheme(theme)
    update('theme', resolved === 'dark' ? 'light' : 'dark')
  }, [theme, update])

  return {
    theme,
    resolvedTheme: typeof window !== 'undefined' ? resolveTheme(theme) : 'light',
    setTheme,
    toggleTheme,
  }
}
