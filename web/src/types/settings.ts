/**
 * settings.ts
 *
 * User-configurable settings.
 *
 * IMPORTANT — which of these actually reach the backend:
 *
 *   verificationMode  -> SENT. It is a real field on AnalyzeRequest and
 *                        is threaded through to VerificationStrategy.
 *   apiKey            -> SENT as the `x-api-key` header (edge/auth.py).
 *
 *   provider          -> NOT SENT. edge/gateway.py constructs
 *                        `Orchestrator(provider="groq")` once at import
 *                        time; /analyze has no provider field.
 *   temperature       -> NOT SENT. Not present on AnalyzeRequest.
 *   topP              -> NOT SENT. Not present on AnalyzeRequest.
 *   maxTokens         -> NOT SENT. Not present on AnalyzeRequest.
 *
 * The four unsent values are persisted so the preference survives, and
 * the Settings UI labels them explicitly rather than implying they take
 * effect. Wiring them would require changing the backend API, which is
 * out of scope.
 */

import type { VerificationMode } from './api'
import { DEFAULT_VERIFICATION_MODE } from '@/config/verificationModes'

export type ThemeMode = 'light' | 'dark' | 'system'

export type LlmProvider = 'groq' | 'openai' | 'together'

export interface Settings {
  // --- effective ---
  verificationMode: VerificationMode
  apiKey: string

  // --- persisted preference only, not accepted by /api/v1/analyze ---
  provider: LlmProvider
  temperature: number
  topP: number
  maxTokens: number

  // --- pure client behaviour ---
  theme: ThemeMode
  /** Characters per second for the reveal animation. 0 disables it. */
  typewriterSpeed: number
  showPipeline: boolean
  showMetrics: boolean
  showDeveloperPanel: boolean
  /** How many prior messages to include in AnalyzeRequest.messages. */
  historyDepth: number
  sendOnEnter: boolean
}

/**
 * True in the Docker build, where nginx adds the x-api-key header to
 * every API request, so the browser holds no key.
 */
export const KEY_AT_PROXY = import.meta.env.VITE_KEY_AT_PROXY === 'true'

/** Whether a request can be sent: a key is set, or the proxy adds it. */
export function canCallApi(apiKey: string): boolean {
  return Boolean(apiKey) || KEY_AT_PROXY
}

export const DEFAULT_SETTINGS: Settings = {
  verificationMode: DEFAULT_VERIFICATION_MODE,
  apiKey: import.meta.env.VITE_API_KEY ?? '',

  provider: 'groq',
  temperature: 0.2,
  topP: 1,
  maxTokens: 1024,

  theme: 'system',
  typewriterSpeed: 900,
  showPipeline: true,
  showMetrics: true,
  showDeveloperPanel: false,
  historyDepth: 10,
  sendOnEnter: true,
}
