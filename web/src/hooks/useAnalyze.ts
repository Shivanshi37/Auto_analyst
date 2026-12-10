/**
 * useAnalyze.ts
 *
 * Orchestrates a full turn: validate -> append user message -> call the
 * gateway -> attach the pipeline result -> handle stop/regenerate.
 *
 * Cancellation is real. `stop()` aborts the in-flight fetch through an
 * AbortController, so the browser tears the connection down rather than
 * merely hiding the result. Note the backend has no cancellation
 * mechanism of its own, so the pipeline continues server-side until it
 * finishes; the UI says "stopped by user" rather than pretending the
 * work was halted.
 */

import { useCallback, useRef, useState } from 'react'
import {
  analyze,
  toApiMessages,
  validateQuery,
} from '@/services/analyzeService'
import { AbortedError, ApiError } from '@/services/apiClient'
import { createMessage, useChatStore } from '@/store/chatStore'
import { useSettingsStore } from '@/store/settingsStore'
import { canCallApi } from '@/types/settings'
import { toast } from '@/store/toastStore'
import type { ChatMessage } from '@/types/chat'
import { extractAnswer } from '@/utils/metrics'

export interface UseAnalyzeResult {
  isRunning: boolean
  /** Id of the assistant message currently being produced. */
  activeMessageId: string | null
  send: (query: string) => Promise<void>
  regenerate: (assistantMessageId: string) => Promise<void>
  stop: () => void
}

export function useAnalyze(): UseAnalyzeResult {
  const [isRunning, setIsRunning] = useState(false)
  const [activeMessageId, setActiveMessageId] = useState<string | null>(null)
  const controllerRef = useRef<AbortController | null>(null)

  /**
   * Shared execution path for both a fresh send and a regenerate.
   *
   * `history` is the conversation as it stood BEFORE the turn being
   * produced, already trimmed to the configured depth.
   */
  const run = useCallback(
    async (
      conversationId: string,
      query: string,
      history: ChatMessage[],
      assistantMessageId: string,
    ) => {
      const settings = useSettingsStore.getState()
      const store = useChatStore.getState()

      const controller = new AbortController()
      controllerRef.current = controller
      setIsRunning(true)
      setActiveMessageId(assistantMessageId)

      try {
        const response = await analyze({
          query,
          verificationMode: settings.verificationMode,
          // historyDepth counts prior messages, not characters.
          messages: toApiMessages(history.slice(-settings.historyDepth)),
          apiKey: settings.apiKey,
          signal: controller.signal,
        })

        const pipeline = response.pipeline_result ?? {}
        const answer = extractAnswer(pipeline)
        const failed = pipeline.status === 'failed'

        store.updateMessage(conversationId, assistantMessageId, {
          content:
            answer ||
            'The pipeline returned no answer text.',
          pipeline,
          gatewayQueryId: response.gateway_query_id,
          processingTimeSeconds: response.processing_time_seconds,
          verificationMode: settings.verificationMode,
          // A failed pipeline is a real, well-formed response describing
          // a failure — rendered as content, flagged via status.
          status: failed ? 'error' : 'streaming',
          ...(failed
            ? { error: pipeline.last_error ?? pipeline.message ?? 'Pipeline failed.' }
            : { error: undefined }),
        })

        if (failed) {
          toast.warning(
            'Pipeline did not converge',
            pipeline.message ?? 'The orchestrator exhausted its retries.',
          )
        }
      } catch (error) {
        if (error instanceof AbortedError) {
          const current = store
            .getConversation(conversationId)
            ?.messages.find((m) => m.id === assistantMessageId)

          store.updateMessage(conversationId, assistantMessageId, {
            status: 'stopped',
            content:
              current?.content ||
              '_Generation stopped before a response was received._',
          })
          toast.info('Generation stopped')
          return
        }

        const message =
          error instanceof ApiError
            ? error.friendlyMessage
            : error instanceof Error
              ? error.message
              : 'Unexpected error.'

        store.updateMessage(conversationId, assistantMessageId, {
          status: 'error',
          content: '',
          error: message,
        })

        toast.error('Request failed', message)
      } finally {
        controllerRef.current = null
        setIsRunning(false)
        setActiveMessageId(null)
      }
    },
    [],
  )

  const send = useCallback(
    async (rawQuery: string) => {
      const query = rawQuery.trim()

      const validationError = validateQuery(query)
      if (validationError) {
        toast.warning('Invalid query', validationError)
        return
      }

      const settings = useSettingsStore.getState()
      if (!canCallApi(settings.apiKey)) {
        toast.error(
          'API key required',
          'Every /api/v1 route requires x-api-key. Add it in Settings.',
        )
        return
      }

      const store = useChatStore.getState()

      // Guarantee a conversation exists before writing into it.
      let conversationId = store.activeId
      if (!conversationId || !store.getConversation(conversationId)) {
        conversationId = store.createConversation(true)
      }

      const historyBefore =
        store.getConversation(conversationId)?.messages ?? []

      const userMessage = createMessage('user', query, 'complete')
      store.appendMessage(conversationId, userMessage)

      const assistantMessage = createMessage('assistant', '', 'pending')
      assistantMessage.verificationMode = settings.verificationMode
      store.appendMessage(conversationId, assistantMessage)

      // The prior turns plus the message just sent.
      await run(
        conversationId,
        query,
        [...historyBefore, userMessage],
        assistantMessage.id,
      )
    },
    [run],
  )

  const regenerate = useCallback(
    async (assistantMessageId: string) => {
      const store = useChatStore.getState()
      const conversation = store.getActiveConversation()
      if (!conversation) return

      const index = conversation.messages.findIndex(
        (m) => m.id === assistantMessageId,
      )
      if (index === -1) return

      // The user turn this assistant message was answering.
      const userMessage = [...conversation.messages.slice(0, index)]
        .reverse()
        .find((m) => m.role === 'user')

      if (!userMessage) {
        toast.warning('Nothing to regenerate', 'No preceding user message found.')
        return
      }

      const settings = useSettingsStore.getState()
      if (!canCallApi(settings.apiKey)) {
        toast.error('API key required', 'Add your API key in Settings.')
        return
      }

      // History excludes the message being replaced and everything after.
      const history = conversation.messages.slice(0, index)

      store.updateMessage(conversation.id, assistantMessageId, {
        content: '',
        status: 'pending',
        error: undefined,
        pipeline: undefined,
        gatewayQueryId: undefined,
        processingTimeSeconds: undefined,
      })

      await run(
        conversation.id,
        userMessage.content,
        history,
        assistantMessageId,
      )
    },
    [run],
  )

  const stop = useCallback(() => {
    controllerRef.current?.abort()
  }, [])

  return { isRunning, activeMessageId, send, regenerate, stop }
}
