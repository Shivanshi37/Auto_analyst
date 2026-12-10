/**
 * ConversationItem.tsx
 *
 * A single row in the conversation list: select, rename in place, pin
 * and delete.
 */

import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import type { Conversation } from '@/types/chat'
import { IconButton } from '@/components/common/Button'
import {
  EditIcon,
  PinFilledIcon,
  PinIcon,
  TrashIcon,
} from '@/components/common/Icons'
import { formatRelative } from '@/utils/format'
import { cn } from '@/utils/cn'
import './Sidebar.css'

interface ConversationItemProps {
  conversation: Conversation
  isActive: boolean
  onSelect: (id: string) => void
  onRename: (id: string, title: string) => void
  onTogglePin: (id: string) => void
  onDelete: (conversation: Conversation) => void
}

export function ConversationItem({
  conversation,
  isActive,
  onSelect,
  onRename,
  onTogglePin,
  onDelete,
}: ConversationItemProps) {
  const [isRenaming, setIsRenaming] = useState(false)
  const [draft, setDraft] = useState(conversation.title)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (isRenaming) {
      inputRef.current?.focus()
      inputRef.current?.select()
    }
  }, [isRenaming])

  // Keep the draft aligned when the title changes elsewhere (e.g. the
  // first user message auto-titles the conversation).
  useEffect(() => {
    if (!isRenaming) setDraft(conversation.title)
  }, [conversation.title, isRenaming])

  const commit = () => {
    const next = draft.trim()
    if (next && next !== conversation.title) onRename(conversation.id, next)
    else setDraft(conversation.title)
    setIsRenaming(false)
  }

  const cancel = () => {
    setDraft(conversation.title)
    setIsRenaming(false)
  }

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      event.preventDefault()
      commit()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      cancel()
    }
  }

  const messageCount = conversation.messages.length

  if (isRenaming) {
    return (
      <div className={cn('conversation', isActive && 'conversation--active')}>
        <input
          ref={inputRef}
          className="conversation__rename-input"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          onBlur={commit}
          maxLength={120}
          aria-label="Conversation title"
        />
      </div>
    )
  }

  return (
    <div
      className={cn(
        'conversation',
        isActive && 'conversation--active',
        conversation.pinned && 'conversation--pinned',
      )}
    >
      <button
        className="conversation__body"
        onClick={() => onSelect(conversation.id)}
        // Double-click to rename mirrors the desktop convention.
        onDoubleClick={() => setIsRenaming(true)}
        aria-current={isActive ? 'true' : undefined}
        title={conversation.title}
      >
        <div className="conversation__title">{conversation.title}</div>
        <div className="conversation__meta">
          <span>{formatRelative(conversation.updatedAt)}</span>
          {messageCount > 0 && (
            <>
              <span aria-hidden="true">·</span>
              <span>
                {messageCount} {messageCount === 1 ? 'message' : 'messages'}
              </span>
            </>
          )}
        </div>
      </button>

      <div className="conversation__actions">
        <IconButton
          size="sm"
          label={conversation.pinned ? 'Unpin conversation' : 'Pin conversation'}
          onClick={() => onTogglePin(conversation.id)}
        >
          {conversation.pinned ? (
            <span className="conversation__pin-mark">
              <PinFilledIcon size={13} />
            </span>
          ) : (
            <PinIcon size={13} />
          )}
        </IconButton>

        <IconButton
          size="sm"
          label="Rename conversation"
          onClick={() => setIsRenaming(true)}
        >
          <EditIcon size={13} />
        </IconButton>

        <IconButton
          size="sm"
          label="Delete conversation"
          onClick={() => onDelete(conversation)}
        >
          <TrashIcon size={13} />
        </IconButton>
      </div>
    </div>
  )
}
