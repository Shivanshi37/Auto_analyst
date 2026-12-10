/**
 * MessageBubble.tsx
 *
 * One turn in the transcript: the body, its verification report, the
 * pipeline view and the developer panel.
 */

import { useMemo } from 'react'
import type { ChatMessage } from '@/types/chat'
import { useSettingsStore } from '@/store/settingsStore'
import { useTypewriter } from '@/hooks/useTypewriter'
import { usePipelineProgress } from '@/hooks/usePipelineProgress'
import { useCopy } from '@/hooks/useCopy'
import { useChatStore } from '@/store/chatStore'
import { toast } from '@/store/toastStore'
import { Markdown } from './Markdown'
import { MetricsPanel } from '@/components/Metrics/MetricsPanel'
import { PipelineView } from '@/components/Pipeline/PipelineView'
import { DeveloperPanel } from '@/components/Developer/DeveloperPanel'
import { ErrorBoundary } from '@/components/common/ErrorBoundary'
import { Badge } from '@/components/common/Controls'
import { IconButton } from '@/components/common/Button'
import { SkeletonText } from '@/components/common/Skeleton'
import {
  AlertIcon,
  CheckIcon,
  ClockIcon,
  CopyIcon,
  RefreshIcon,
  TrashIcon,
} from '@/components/common/Icons'
import { formatDateTime, formatDuration, formatTime } from '@/utils/format'
import { estimateTokens, wordCount } from '@/utils/tokens'
import { cn } from '@/utils/cn'
import './Chat.css'

interface MessageBubbleProps {
  message: ChatMessage
  conversationId: string
  /** True while this specific message is being produced. */
  isActive: boolean
  onRegenerate: (messageId: string) => void
}

export function MessageBubble({
  message,
  conversationId,
  isActive,
  onRegenerate,
}: MessageBubbleProps) {
  const {
    typewriterSpeed,
    showMetrics,
    showPipeline,
    showDeveloperPanel,
  } = useSettingsStore()

  const updateMessage = useChatStore((state) => state.updateMessage)
  const removeMessage = useChatStore((state) => state.removeMessage)
  const { copied, copy } = useCopy()

  const isUser = message.role === 'user'
  const isPending = message.status === 'pending'
  const isRevealing = message.status === 'streaming'

  // Reveal only for a freshly received answer; persisted messages and
  // user turns render immediately.
  const { text, isAnimating } = useTypewriter(message.content, {
    charsPerSecond: typewriterSpeed,
    enabled: isRevealing,
    onComplete: () => {
      if (message.status === 'streaming') {
        updateMessage(conversationId, message.id, { status: 'complete' })
      }
    },
  })

  const displayText = isRevealing ? text : message.content

  const { stages, progress, isEstimated } = usePipelineProgress({
    isLive: isPending && isActive,
    result: message.pipeline,
  })

  const tokenInfo = useMemo(
    () => ({
      words: wordCount(message.content),
      tokens: estimateTokens(message.content),
    }),
    [message.content],
  )

  const handleCopy = async () => {
    const ok = await copy(message.content)
    if (ok) toast.success('Copied to clipboard')
    else toast.error('Copy failed', 'The clipboard is unavailable in this context.')
  }

  const handleDelete = () => {
    removeMessage(conversationId, message.id)
    toast.success('Message deleted')
  }

  return (
    <article
      className={cn('message', isUser ? 'message--user' : 'message--assistant')}
      aria-busy={isPending || undefined}
    >
      <header className="message__head">
        <span
          className={cn(
            'message__avatar',
            isUser ? 'message__avatar--user' : 'message__avatar--assistant',
          )}
          aria-hidden="true"
        >
          {isUser ? 'You' : 'A'}
        </span>

        <span className="message__author">{isUser ? 'You' : 'Auto-Analyst'}</span>

        <time
          className="message__time"
          dateTime={new Date(message.createdAt).toISOString()}
          title={formatDateTime(message.createdAt)}
        >
          {formatTime(message.createdAt)}
        </time>

        <span className="message__badges">
          {message.verificationMode && !isUser && (
            <Badge tone="neutral" title="Verification mode used for this turn">
              {message.verificationMode}
            </Badge>
          )}
          {message.status === 'stopped' && <Badge tone="warn">stopped</Badge>}
        </span>
      </header>

      <div className="message__body">
        {/* ---- pending ---- */}
        {isPending && (
          <>
            <div className="typing">
              <span className="typing__dots">
                <span className="typing__dot" />
                <span className="typing__dot" />
                <span className="typing__dot" />
              </span>
              <span>Running the multi-agent pipeline…</span>
            </div>

            {showPipeline && (
              <div style={{ marginTop: 'var(--space-3)' }}>
                <PipelineView
                  stages={stages}
                  progress={progress}
                  isEstimated={isEstimated}
                  compact
                />
              </div>
            )}

            <div style={{ marginTop: 'var(--space-4)' }}>
              <SkeletonText lines={3} />
            </div>
          </>
        )}

        {/* ---- error ---- */}
        {message.status === 'error' && !message.content && (
          <div className="message__error" role="alert">
            <span className="message__error-icon">
              <AlertIcon size={16} />
            </span>
            <div>
              <p className="message__error-title">Request failed</p>
              <p className="message__error-text">
                {message.error ?? 'An unknown error occurred.'}
              </p>
            </div>
          </div>
        )}

        {/* ---- content ---- */}
        {!isPending && displayText && (
          <>
            <Markdown content={displayText} />
            {isAnimating && <span className="caret" aria-hidden="true" />}
          </>
        )}

        {/* A failed pipeline still returns explanatory text; show the
            reason alongside it rather than replacing it. */}
        {message.status === 'error' && message.content && (
          <div className="message__error" style={{ marginTop: 'var(--space-3)' }}>
            <span className="message__error-icon">
              <AlertIcon size={16} />
            </span>
            <div>
              <p className="message__error-title">Pipeline did not converge</p>
              <p className="message__error-text">{message.error}</p>
            </div>
          </div>
        )}

        {/* ---- actions ---- */}
        {!isPending && (
          <div
            className={cn(
              'message__actions',
              copied && 'message__actions--visible',
            )}
          >
            {message.content && (
              <IconButton
                size="sm"
                label={copied ? 'Copied' : 'Copy message'}
                onClick={handleCopy}
              >
                {copied ? <CheckIcon size={14} /> : <CopyIcon size={14} />}
              </IconButton>
            )}

            {!isUser && (
              <IconButton
                size="sm"
                label="Regenerate response"
                onClick={() => onRegenerate(message.id)}
              >
                <RefreshIcon size={14} />
              </IconButton>
            )}

            <IconButton size="sm" label="Delete message" onClick={handleDelete}>
              <TrashIcon size={14} />
            </IconButton>
          </div>
        )}

        {/* ---- meta row ---- */}
        {!isPending && message.content && (
          <div className="message__meta-row">
            <span className="message__meta-item" title="Estimated — see Developer › Tokens">
              ~{tokenInfo.tokens} tokens
            </span>
            <span className="message__meta-item">{tokenInfo.words} words</span>
            {message.processingTimeSeconds !== undefined && (
              <span
                className="message__meta-item"
                title="Gateway processing time (AnalyzeResponse.processing_time_seconds)"
              >
                <ClockIcon size={11} />
                {formatDuration(message.processingTimeSeconds)}
              </span>
            )}
          </div>
        )}

        {/* ---- panels ---- */}
        {!isUser && message.pipeline && (
          <div className="message__panels">
            {showMetrics && (
              <ErrorBoundary label="the verification report">
                <MetricsPanel
                  pipeline={message.pipeline}
                  gatewayTimeSeconds={message.processingTimeSeconds}
                />
              </ErrorBoundary>
            )}

            {showPipeline && (
              <ErrorBoundary label="the pipeline view">
                <PipelineView
                  stages={stages}
                  progress={progress}
                  isEstimated={false}
                />
              </ErrorBoundary>
            )}

            {showDeveloperPanel && (
              <ErrorBoundary label="the developer panel">
                <DeveloperPanel message={message} />
              </ErrorBoundary>
            )}
          </div>
        )}
      </div>
    </article>
  )
}
