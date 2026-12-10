/**
 * ChatWindow.tsx
 *
 * The transcript column: top bar, message list, auto-scroll and the
 * composer.
 */

import { useCallback, useState } from 'react'
import { useChatStore } from '@/store/chatStore'
import { useAnalyze } from '@/hooks/useAnalyze'
import { useAutoScroll } from '@/hooks/useAutoScroll'
import { useIsMobile } from '@/hooks/useMediaQuery'
import { MessageBubble } from './MessageBubble'
import { Composer } from './Composer'
import { EmptyState } from './EmptyState'
import { IconButton } from '@/components/common/Button'
import { Badge } from '@/components/common/Controls'
import {
  ArrowDownIcon,
  MenuIcon,
  SidebarIcon,
  UploadIcon,
} from '@/components/common/Icons'
import { estimateConversationTokens } from '@/utils/tokens'
import './Chat.css'

interface ChatWindowProps {
  onToggleSidebar: () => void
  sidebarCollapsed: boolean
  onOpenUploads: () => void
}

export function ChatWindow({
  onToggleSidebar,
  sidebarCollapsed,
  onOpenUploads,
}: ChatWindowProps) {
  const conversations = useChatStore((state) => state.conversations)
  const activeId = useChatStore((state) => state.activeId)
  const conversation = conversations.find((c) => c.id === activeId)

  const { isRunning, activeMessageId, send, regenerate, stop } = useAnalyze()

  const [preset, setPreset] = useState('')
  const [presetNonce, setPresetNonce] = useState(0)

  const isMobile = useIsMobile()

  const messages = conversation?.messages ?? []

  // Re-pin on new messages and on content growth during the reveal.
  const { containerRef, showJumpButton, scrollToBottom } =
    useAutoScroll<HTMLDivElement>([
      messages.length,
      messages[messages.length - 1]?.content,
      messages[messages.length - 1]?.status,
    ])

  const handleSend = useCallback(
    (query: string) => {
      void send(query)
    },
    [send],
  )

  const handleRegenerate = useCallback(
    (messageId: string) => {
      void regenerate(messageId)
    },
    [regenerate],
  )

  const handlePickSuggestion = useCallback((prompt: string) => {
    setPreset(prompt)
    setPresetNonce((current) => current + 1)
  }, [])

  const contextTokens = estimateConversationTokens(messages)

  return (
    <main className="chat">
      <header className="chat__topbar">
        <IconButton
          label={sidebarCollapsed ? 'Show sidebar' : 'Hide sidebar'}
          onClick={onToggleSidebar}
        >
          {isMobile ? <MenuIcon size={18} /> : <SidebarIcon size={17} />}
        </IconButton>

        <h1 className="chat__topbar-title">
          {conversation?.title ?? 'Auto-Analyst'}
        </h1>

        <div className="chat__topbar-actions">
          {messages.length > 0 && (
            <Badge
              tone="neutral"
              title="Estimated tokens held in this conversation. Only the most recent turns are sent, per the history depth setting."
            >
              ~{contextTokens.toLocaleString()} ctx
            </Badge>
          )}

          <IconButton label="Documents" onClick={onOpenUploads}>
            <UploadIcon size={17} />
          </IconButton>
        </div>
      </header>

      <div className="chat__scroll" ref={containerRef}>
        <div className="chat__inner">
          {messages.length === 0 ? (
            <EmptyState onPick={handlePickSuggestion} />
          ) : (
            messages.map((message) => (
              <MessageBubble
                key={message.id}
                message={message}
                conversationId={conversation!.id}
                isActive={message.id === activeMessageId}
                onRegenerate={handleRegenerate}
              />
            ))
          )}
        </div>

        {showJumpButton && (
          <button
            className="chat__jump"
            onClick={() => scrollToBottom()}
            type="button"
          >
            <ArrowDownIcon size={14} />
            Jump to latest
          </button>
        )}
      </div>

      <Composer
        onSend={handleSend}
        onStop={stop}
        isRunning={isRunning}
        preset={preset}
        presetNonce={presetNonce}
      />
    </main>
  )
}
