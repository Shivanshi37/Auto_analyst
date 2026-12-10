/**
 * analyzeService.ts
 *
 * Wraps POST /api/v1/analyze.
 *
 * The backend accepts exactly three fields (edge/gateway.py ->
 * AnalyzeRequest): query, verification_mode, messages. Nothing else is
 * sent, because anything else would be silently dropped by pydantic.
 */

import { request } from './apiClient'
import { coerceMode } from '@/config/verificationModes'
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  ApiChatMessage,
  VerificationMode,
} from '@/types/api'

/** Mirrors the pydantic constraint `min_length=3, max_length=1000`. */
export const QUERY_MIN_LENGTH = 3
export const QUERY_MAX_LENGTH = 1000

export interface AnalyzeParams {
  query: string
  verificationMode: VerificationMode
  /** Prior turns, already trimmed to the configured history depth. */
  messages: ApiChatMessage[]
  apiKey: string
  signal?: AbortSignal
}

/** Local pre-flight so obvious mistakes never consume a rate-limit slot. */
export function validateQuery(query: string): string | null {
  const trimmed = query.trim()
  if (trimmed.length < QUERY_MIN_LENGTH) {
    return `Query must be at least ${QUERY_MIN_LENGTH} characters.`
  }
  if (trimmed.length > QUERY_MAX_LENGTH) {
    return `Query must be at most ${QUERY_MAX_LENGTH} characters (currently ${trimmed.length}).`
  }
  return null
}

/**
 * Normalise history into the exact ChatMessage shape the backend
 * expects, dropping anything empty or with an unsupported role.
 */
export function toApiMessages(
  messages: Array<{ role: string; content: string }>,
): ApiChatMessage[] {
  return messages
    .filter((m) => typeof m.content === 'string' && m.content.trim().length > 0)
    .filter((m) => m.role === 'user' || m.role === 'assistant' || m.role === 'system')
    .map((m) => ({
      role: m.role as ApiChatMessage['role'],
      content: m.content,
    }))
}

export async function analyze(params: AnalyzeParams): Promise<AnalyzeResponse> {
  const body: AnalyzeRequest = {
    query: params.query.trim(),
    // Last line of defence: the input guard rejects any mode outside
    // ALLOWED_MODES with a 400 before the pipeline runs, so coerce
    // rather than let a bad value reach the wire.
    verification_mode: coerceMode(params.verificationMode),
    messages: params.messages,
  }

  const options: Parameters<typeof request>[1] = {
    method: 'POST',
    body,
    apiKey: params.apiKey,
  }
  if (params.signal) options.signal = params.signal

  return request<AnalyzeResponse>('/analyze', options)
}
