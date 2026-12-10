/**
 * Sidebar.tsx
 *
 * Conversation history: new chat, search, grouped list, pin/rename/
 * delete, backend status and the theme/settings controls.
 */

import { useMemo, useState } from 'react'
import {
  filterConversations,
  groupConversations,
  sortConversations,
  useChatStore,
} from '@/store/chatStore'
import { useTheme } from '@/hooks/useTheme'
import type { HealthCheckResult } from '@/services/healthService'
import type { Conversation } from '@/types/chat'
import { Button, IconButton } from '@/components/common/Button'
import { ConfirmDialog } from '@/components/common/Modal'
import {
  CloseIcon,
  MoonIcon,
  PlusIcon,
  SearchIcon,
  SettingsIcon,
  SparkIcon,
  SunIcon,
  UploadIcon,
} from '@/components/common/Icons'
import { ConversationItem } from './ConversationItem'
import { toast } from '@/store/toastStore'
import { cn } from '@/utils/cn'
import './Sidebar.css'

interface SidebarProps {
  collapsed: boolean
  onOpenSettings: () => void
  onOpenUploads: () => void
  health: HealthCheckResult
  onRefreshHealth: () => void
  /** Closes the drawer after a selection on mobile. */
  onNavigate?: () => void
}

export function Sidebar({
  collapsed,
  onOpenSettings,
  onOpenUploads,
  health,
  onRefreshHealth,
  onNavigate,
}: SidebarProps) {
  const conversations = useChatStore((state) => state.conversations)
  const activeId = useChatStore((state) => state.activeId)
  const searchQuery = useChatStore((state) => state.searchQuery)
  const setSearchQuery = useChatStore((state) => state.setSearchQuery)
  const createConversation = useChatStore((state) => state.createConversation)
  const setActive = useChatStore((state) => state.setActive)
  const renameConversation = useChatStore((state) => state.renameConversation)
  const togglePin = useChatStore((state) => state.togglePin)
  const deleteConversation = useChatStore((state) => state.deleteConversation)

  const { resolvedTheme, toggleTheme } = useTheme()

  const [pendingDelete, setPendingDelete] = useState<Conversation | null>(null)

  const groups = useMemo(() => {
    const filtered = filterConversations(conversations, searchQuery)
    return groupConversations(sortConversations(filtered))
  }, [conversations, searchQuery])

  const handleNewChat = () => {
    const active = conversations.find((c) => c.id === activeId)
    // Avoid stacking up empty conversations if the user clicks twice.
    if (active && active.messages.length === 0) {
      onNavigate?.()
      return
    }
    createConversation(true)
    setSearchQuery('')
    onNavigate?.()
  }

  const handleSelect = (id: string) => {
    setActive(id)
    onNavigate?.()
  }

  const confirmDelete = () => {
    if (!pendingDelete) return
    deleteConversation(pendingDelete.id)
    toast.success('Conversation deleted')
    setPendingDelete(null)
  }

  const hasAnyConversations = conversations.length > 0
  const hasResults = groups.length > 0

  return (
    <>
      <aside
        className={cn('sidebar', collapsed && 'sidebar--collapsed')}
        aria-label="Conversation history"
        aria-hidden={collapsed || undefined}
      >
        <div className="sidebar__header">
          <div className="sidebar__brand">
            <span className="sidebar__brand-mark">
              <SparkIcon size={15} />
            </span>
            <span className="sidebar__brand-text">
              <span className="sidebar__brand-title">Auto-Analyst</span>
              <span className="sidebar__brand-sub">Decision Intelligence</span>
            </span>
          </div>

          <Button
            variant="secondary"
            block
            leftIcon={<PlusIcon size={15} />}
            onClick={handleNewChat}
          >
            New chat
          </Button>

          <div className="sidebar__search">
            <span className="sidebar__search-icon">
              <SearchIcon size={15} />
            </span>
            <input
              className="sidebar__search-input"
              type="search"
              placeholder="Search chats"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              aria-label="Search conversations"
            />
            {searchQuery && (
              <span className="sidebar__search-clear">
                <IconButton
                  size="sm"
                  label="Clear search"
                  onClick={() => setSearchQuery('')}
                >
                  <CloseIcon size={13} />
                </IconButton>
              </span>
            )}
          </div>
        </div>

        <nav className="sidebar__list">
          {!hasAnyConversations && (
            <p className="sidebar__empty">
              No conversations yet.
              <br />
              Start one to see it here.
            </p>
          )}

          {hasAnyConversations && !hasResults && (
            <p className="sidebar__empty">
              No chats match “{searchQuery}”.
            </p>
          )}

          {groups.map((group) => (
            <div key={group.label}>
              <h3 className="sidebar__group-label">{group.label}</h3>
              {group.items.map((conversation) => (
                <ConversationItem
                  key={conversation.id}
                  conversation={conversation}
                  isActive={conversation.id === activeId}
                  onSelect={handleSelect}
                  onRename={renameConversation}
                  onTogglePin={togglePin}
                  onDelete={setPendingDelete}
                />
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar__footer">
          <button
            className="sidebar__status"
            onClick={onRefreshHealth}
            title={`${health.detail} — click to re-check`}
            type="button"
          >
            <span
              className={cn(
                'sidebar__status-dot',
                `sidebar__status-dot--${health.state}`,
              )}
            />
            <span className="sidebar__status-text">
              {health.state === 'online' && `Backend online${health.version ? ` · v${health.version}` : ''}`}
              {health.state === 'checking' && 'Checking backend…'}
              {health.state === 'offline' && 'Backend unreachable'}
              {health.state === 'unauthorized' && 'API key required'}
              {health.state === 'unknown' && 'Status unknown'}
            </span>
          </button>

          <div className="sidebar__footer-row">
            <IconButton label="Documents" onClick={onOpenUploads}>
              <UploadIcon size={16} />
            </IconButton>

            <IconButton
              label={
                resolvedTheme === 'dark'
                  ? 'Switch to light mode'
                  : 'Switch to dark mode'
              }
              onClick={toggleTheme}
            >
              {resolvedTheme === 'dark' ? <SunIcon size={16} /> : <MoonIcon size={16} />}
            </IconButton>

            <IconButton label="Settings" onClick={onOpenSettings}>
              <SettingsIcon size={16} />
            </IconButton>
          </div>
        </div>
      </aside>

      <ConfirmDialog
        open={pendingDelete !== null}
        title="Delete conversation"
        message={`“${pendingDelete?.title ?? ''}” and its ${pendingDelete?.messages.length ?? 0} message(s) will be permanently removed from this browser. This cannot be undone.`}
        confirmLabel="Delete"
        destructive
        onConfirm={confirmDelete}
        onCancel={() => setPendingDelete(null)}
      />
    </>
  )
}
