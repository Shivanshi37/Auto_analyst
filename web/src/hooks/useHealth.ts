/**
 * useHealth.ts
 *
 * Polls the backend health endpoint so the header can show a real
 * connection state rather than assuming the backend is up.
 */

import { useCallback, useEffect, useState } from 'react'
import { checkHealth, type HealthCheckResult } from '@/services/healthService'
import { useSettingsStore } from '@/store/settingsStore'
import { canCallApi } from '@/types/settings'

/**
 * Deliberately infrequent: /health shares the 20 req/min gateway rate
 * limit with /analyze, so polling must not consume the user's budget.
 */
const POLL_INTERVAL_MS = 60_000

export function useHealth() {
  const apiKey = useSettingsStore((state) => state.apiKey)
  const [health, setHealth] = useState<HealthCheckResult>({
    state: 'unknown',
    detail: 'Not checked yet.',
  })

  const refresh = useCallback(async () => {
    if (!canCallApi(apiKey)) {
      setHealth({
        state: 'unauthorized',
        detail: 'No API key configured. Add one in Settings.',
      })
      return
    }

    setHealth((current) => ({ ...current, state: 'checking' }))
    setHealth(await checkHealth(apiKey))
  }, [apiKey])

  useEffect(() => {
    let cancelled = false

    const tick = async () => {
      const result = canCallApi(apiKey)
        ? await checkHealth(apiKey)
        : {
            state: 'unauthorized' as const,
            detail: 'No API key configured. Add one in Settings.',
          }
      if (!cancelled) setHealth(result)
    }

    void tick()
    const interval = window.setInterval(tick, POLL_INTERVAL_MS)

    return () => {
      cancelled = true
      window.clearInterval(interval)
    }
  }, [apiKey])

  return { health, refresh }
}
