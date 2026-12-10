/**
 * apiClient.ts
 *
 * Thin fetch wrapper around the Auto-Analyst gateway.
 *
 * Responsibilities:
 *   - attach the `x-api-key` header required by edge/auth.py
 *   - normalise the backend's several error shapes into one error type
 *   - support cancellation via AbortSignal (used by Stop generation)
 *   - never throw a raw network error at the UI layer
 */

export const API_BASE = import.meta.env.VITE_API_BASE ?? '/api/v1'

/** Distinguishes user-initiated cancellation from real failures. */
export class AbortedError extends Error {
  constructor() {
    super('Request cancelled.')
    this.name = 'AbortedError'
  }
}

export class ApiError extends Error {
  readonly status: number
  readonly payload: unknown
  /** Set when the gateway's 500 branch returns a tracking id. */
  readonly gatewayQueryId?: string

  constructor(
    message: string,
    status: number,
    payload?: unknown,
    gatewayQueryId?: string,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.payload = payload
    if (gatewayQueryId) this.gatewayQueryId = gatewayQueryId
  }

  /** Actionable, human-readable guidance per status code. */
  get friendlyMessage(): string {
    switch (this.status) {
      case 0:
        return 'Cannot reach the backend. Confirm the FastAPI server is running and VITE_BACKEND_URL is correct.'
      case 401:
        return 'API key missing. Add your AUTO_ANALYST_API_KEY in Settings.'
      case 403:
        return 'Invalid API key. Check the value against the backend .env file.'
      case 422:
        return 'The request was rejected as malformed. Queries must be 3–10000 characters.'
      case 429:
        return 'Rate limit exceeded (20 requests/minute). Wait a moment and retry.'
      case 500:
        return this.message || 'The backend hit an internal error while running the pipeline.'
      case 503:
        return 'The backend is unavailable.'
      default:
        return this.message || `Request failed with status ${this.status}.`
    }
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST'
  body?: unknown
  signal?: AbortSignal
  apiKey?: string
  /** Set for multipart uploads, where we must not set Content-Type. */
  formData?: FormData
  timeoutMs?: number
}

/**
 * FastAPI's `detail` is either a string, an object (edge/auth.py raises
 * dict details), or a validation-error array. Flatten all three.
 */
function extractMessage(payload: unknown, fallback: string): string {
  if (payload == null) return fallback

  if (typeof payload === 'string') return payload || fallback

  if (typeof payload === 'object') {
    const obj = payload as Record<string, unknown>

    const detail = obj.detail
    if (typeof detail === 'string' && detail) return detail

    if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
      const nested = (detail as Record<string, unknown>).message
      if (typeof nested === 'string' && nested) return nested
    }

    if (Array.isArray(detail)) {
      // Pydantic validation errors: [{loc, msg, type}, ...]
      const msgs = detail
        .map((item) => {
          if (item && typeof item === 'object') {
            const rec = item as Record<string, unknown>
            const loc = Array.isArray(rec.loc) ? rec.loc.join('.') : ''
            const msg = typeof rec.msg === 'string' ? rec.msg : ''
            return loc ? `${loc}: ${msg}` : msg
          }
          return String(item)
        })
        .filter(Boolean)
      if (msgs.length) return msgs.join('; ')
    }

    if (typeof obj.message === 'string' && obj.message) return obj.message
  }

  return fallback
}

function extractGatewayQueryId(payload: unknown): string | undefined {
  if (payload && typeof payload === 'object') {
    const id = (payload as Record<string, unknown>).gateway_query_id
    if (typeof id === 'string') return id
  }
  return undefined
}

/**
 * Core request primitive.
 *
 * Timeout and caller-supplied cancellation are merged so that Stop
 * generation aborts immediately while a hung request still expires.
 */
export async function request<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const {
    method = 'GET',
    body,
    signal,
    apiKey,
    formData,
    // The full pipeline runs up to 4 attempts with several LLM calls
    // each, so the default ceiling is deliberately generous.
    timeoutMs = 1000 * 60 * 10,
  } = options

  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs)

  const onExternalAbort = () => controller.abort()
  if (signal) {
    if (signal.aborted) controller.abort()
    else signal.addEventListener('abort', onExternalAbort, { once: true })
  }

  const headers: Record<string, string> = { Accept: 'application/json' }
  if (apiKey) headers['x-api-key'] = apiKey
  if (!formData) headers['Content-Type'] = 'application/json'

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: formData ?? (body !== undefined ? JSON.stringify(body) : undefined),
      signal: controller.signal,
    })

    const text = await response.text()
    let payload: unknown = null
    if (text) {
      try {
        payload = JSON.parse(text)
      } catch {
        payload = text
      }
    }

    if (!response.ok) {
      throw new ApiError(
        extractMessage(payload, response.statusText),
        response.status,
        payload,
        extractGatewayQueryId(payload),
      )
    }

    return payload as T
  } catch (error) {
    if (error instanceof ApiError) throw error

    // Both the user's Stop and our timeout surface as AbortError. Only
    // the former is a genuine cancellation.
    if (error instanceof DOMException && error.name === 'AbortError') {
      if (signal?.aborted) throw new AbortedError()
      throw new ApiError(
        `The request exceeded the ${Math.round(timeoutMs / 1000)}s timeout.`,
        408,
      )
    }

    // TypeError from fetch means the network never delivered the request.
    throw new ApiError(
      error instanceof Error ? error.message : 'Network request failed.',
      0,
    )
  } finally {
    window.clearTimeout(timeoutId)
    if (signal) signal.removeEventListener('abort', onExternalAbort)
  }
}
