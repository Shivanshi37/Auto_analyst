/**
 * tokens.ts — token estimation.
 *
 * The backend does NOT return a real token count. In
 * Orchestrator._success it computes `token_count=len(response.split())`,
 * i.e. a whitespace word count, and feeds that into throughput. No
 * tokenizer output is exposed on /analyze.
 *
 * Everything here is therefore an ESTIMATE and the UI labels it as
 * such. Never present these numbers as billing-accurate.
 */

/** Whitespace word count — matches the backend's own `.split()`. */
export function wordCount(text: string): number {
  const trimmed = text.trim()
  if (!trimmed) return 0
  return trimmed.split(/\s+/).length
}

/**
 * Rough token estimate.
 *
 * ~4 characters per token is the widely used heuristic for English
 * text on BPE tokenizers. We take the max against word count because
 * token count is never below word count in practice.
 */
export function estimateTokens(text: string): number {
  if (!text) return 0
  const byChars = Math.ceil(text.length / 4)
  return Math.max(byChars, wordCount(text))
}

/** Estimated tokens across a set of message bodies. */
export function estimateConversationTokens(
  messages: Array<{ content: string }>,
): number {
  return messages.reduce((sum, m) => sum + estimateTokens(m.content), 0)
}
