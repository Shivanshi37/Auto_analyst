/**
 * chat.ts
 *
 * Client-side conversation model.
 *
 * The backend is stateless with respect to conversations: it accepts a
 * `messages[]` array on every /analyze call and returns a single result.
 * Conversation identity, ordering, titles and persistence are therefore
 * owned entirely by the client.
 */

import type { PipelineResult, VerificationMode } from './api'

export type MessageRole = 'user' | 'assistant'

export type MessageStatus =
  | 'complete'
  /** Request in flight — no response body yet. */
  | 'pending'
  /** Response received; the typewriter is still revealing it. */
  | 'streaming'
  /** Aborted by the user via Stop. */
  | 'stopped'
  | 'error'

export interface ChatMessage {
  id: string
  role: MessageRole
  content: string
  /** Epoch milliseconds. */
  createdAt: number
  status: MessageStatus

  /** Populated for assistant messages once the pipeline returns. */
  pipeline?: PipelineResult
  /** Gateway-level id, distinct from pipeline_result.query_id. */
  gatewayQueryId?: string
  /** Gateway wall-clock time, distinct from pipeline execution time. */
  processingTimeSeconds?: number
  /** Verification mode this message was produced under. */
  verificationMode?: VerificationMode
  /** Human-readable failure reason when status === 'error'. */
  error?: string
}

export interface Conversation {
  id: string
  title: string
  messages: ChatMessage[]
  createdAt: number
  updatedAt: number
  pinned: boolean
}

/** Live pipeline stage state, driven by usePipelineProgress. */
export type StageStatus = 'idle' | 'active' | 'done' | 'failed' | 'skipped'

export interface PipelineStageState {
  key: string
  label: string
  status: StageStatus
  /** Real duration in seconds, once metrics_result arrives. */
  durationSeconds?: number
}
