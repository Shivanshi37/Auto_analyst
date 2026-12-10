/**
 * ChatPage.tsx
 *
 * Application shell: sidebar + transcript, plus the settings and
 * documents overlays.
 */

import { useCallback, useEffect, useState } from 'react'
import { useChatStore } from '@/store/chatStore'
import { useHealth } from '@/hooks/useHealth'
import { useIsMobile } from '@/hooks/useMediaQuery'
import { Sidebar } from '@/components/Sidebar/Sidebar'
import { ChatWindow } from '@/components/Chat/ChatWindow'
import { SettingsModal } from '@/components/Settings/SettingsModal'
import { UploadPanel } from '@/components/Upload/UploadPanel'
import { ErrorBoundary } from '@/components/common/ErrorBoundary'
import './ChatPage.css'

export function ChatPage() {
  const conversations = useChatStore((state) => state.conversations)
  const activeId = useChatStore((state) => state.activeId)
  const createConversation = useChatStore((state) => state.createConversation)
  const setActive = useChatStore((state) => state.setActive)

  const isMobile = useIsMobile()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [uploadsOpen, setUploadsOpen] = useState(false)

  const { health, refresh } = useHealth()

  // Start collapsed on mobile, expanded on desktop.
  useEffect(() => {
    setSidebarCollapsed(isMobile)
  }, [isMobile])

  /**
   * Guarantee exactly one valid active conversation. Runs after
   * rehydration, so a persisted-but-deleted activeId self-heals.
   */
  useEffect(() => {
    if (conversations.length === 0) {
      createConversation(true)
      return
    }
    if (!activeId || !conversations.some((c) => c.id === activeId)) {
      setActive(conversations[0]!.id)
    }
  }, [conversations, activeId, createConversation, setActive])

  // Global shortcuts.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const meta = event.metaKey || event.ctrlKey
      if (!meta) return

      // Cmd/Ctrl+K -> new chat
      if (event.key.toLowerCase() === 'k') {
        event.preventDefault()
        createConversation(true)
        return
      }

      // Cmd/Ctrl+B -> toggle sidebar
      if (event.key.toLowerCase() === 'b') {
        event.preventDefault()
        setSidebarCollapsed((current) => !current)
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [createConversation])

  const closeDrawerOnMobile = useCallback(() => {
    if (isMobile) setSidebarCollapsed(true)
  }, [isMobile])

  return (
    <div className="app">
      <ErrorBoundary label="the sidebar">
        <Sidebar
          collapsed={sidebarCollapsed}
          onOpenSettings={() => setSettingsOpen(true)}
          onOpenUploads={() => setUploadsOpen(true)}
          health={health}
          onRefreshHealth={() => void refresh()}
          onNavigate={closeDrawerOnMobile}
        />
      </ErrorBoundary>

      {/* Tapping outside the drawer closes it on mobile. */}
      {isMobile && !sidebarCollapsed && (
        <div
          className="sidebar-backdrop"
          onClick={() => setSidebarCollapsed(true)}
          aria-hidden="true"
        />
      )}

      <ErrorBoundary label="the chat window">
        <ChatWindow
          onToggleSidebar={() => setSidebarCollapsed((current) => !current)}
          sidebarCollapsed={sidebarCollapsed}
          onOpenUploads={() => setUploadsOpen(true)}
        />
      </ErrorBoundary>

      <SettingsModal open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <UploadPanel open={uploadsOpen} onClose={() => setUploadsOpen(false)} />
    </div>
  )
}
