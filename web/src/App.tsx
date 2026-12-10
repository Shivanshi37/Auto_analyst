/**
 * App.tsx — root component.
 */

import { useEffect } from 'react'
import { ChatPage } from '@/pages/ChatPage'
import { Toaster } from '@/components/common/Toaster'
import { ErrorBoundary } from '@/components/common/ErrorBoundary'
import { useTheme } from '@/hooks/useTheme'
import { useSettingsStore } from '@/store/settingsStore'
import { canCallApi } from '@/types/settings'
import { toast } from '@/store/toastStore'

export default function App() {
  // Binds the persisted theme to <html data-theme>.
  useTheme()

  const apiKey = useSettingsStore((state) => state.apiKey)

  // One-time nudge when no credential is configured: every /api/v1
  // route rejects requests without it, so the app is inert until set.
  useEffect(() => {
    if (canCallApi(apiKey)) return
    const timer = window.setTimeout(() => {
      toast.warning(
        'API key not configured',
        'Open Settings and add your AUTO_ANALYST_API_KEY to start querying.',
      )
    }, 700)
    return () => window.clearTimeout(timer)
    // Intentionally on mount only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <ErrorBoundary label="the application">
      <ChatPage />
      <Toaster />
    </ErrorBoundary>
  )
}
