/**
 * healthService.ts
 *
 * Wraps GET /api/v1/health.
 *
 * Note: /health sits behind the same router-level dependencies as
 * /analyze (app/main.py attaches check_rate_limit and verify_api_key to
 * the whole gateway router), so it requires a valid API key. A 401/403
 * here is therefore a useful signal that the configured key is wrong,
 * which is exactly what the connection indicator reports.
 */

import { ApiError, request } from './apiClient'
import type { HealthResponse } from '@/types/api'

export type ConnectionState = 'unknown' | 'checking' | 'online' | 'unauthorized' | 'offline'

export interface HealthCheckResult {
  state: ConnectionState
  detail: string
  service?: string
  version?: string
}

export async function checkHealth(apiKey: string): Promise<HealthCheckResult> {
  try {
    const response = await request<HealthResponse>('/health', {
      apiKey,
      // A health probe should fail fast rather than hang.
      timeoutMs: 10_000,
    })
    return {
      state: 'online',
      detail: 'Backend reachable and authenticated.',
      service: response.service,
      version: response.version,
    }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401 || error.status === 403) {
        return { state: 'unauthorized', detail: error.friendlyMessage }
      }
      // Rate limiting still proves the server is up.
      if (error.status === 429) {
        return { state: 'online', detail: 'Backend reachable (rate limited).' }
      }
      return { state: 'offline', detail: error.friendlyMessage }
    }
    return { state: 'offline', detail: 'Backend unreachable.' }
  }
}
