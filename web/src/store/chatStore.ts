/**
 * chatStore.ts
 *
 * Conversation state and persistence.
 *
 * The backend keeps no conversation state — /analyze receives the full
 * `messages[]` on every call — so this store is the single source of
 * truth for history, titles, pinning and ordering.
 */

import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'
import type { ChatMessage, Conversation, MessageStatus } from '@/types/chat'
import type { PipelineResult, VerificationMode } from '@/types/api'
import { uid } from '@/utils/id'
import { truncate } from '@/utils/format'
import { StorageKeys } from '@/utils/storage'

export const NEW_CHAT_TITLE = 'New chat'

/** Cap persisted history so localStorage cannot be exhausted. */
const MAX_CONVERSATIONS = 200

interface ChatState {
  conversations: Conversation[]
  activeId: string | null
  searchQuery: string

  // --- conversation lifecycle ---
  createConversation: (activate?: boolean) => string
  deleteConversation: (id: string) => void
  deleteAllConversations: () => void
  renameConversation: (id: string, title: string) => void
  togglePin: (id: string) => void
  setActive: (id: string) => void
  setSearchQuery: (query: string) => void

  // --- messages ---
  appendMessage: (conversationId: string, message: ChatMessage) => void
  updateMessage: (
    conversationId: string,
    messageId: string,
    patch: Partial<ChatMessage>,
  ) => void
  removeMessage: (conversationId: string, messageId: string) => void
  /** Drops the last assistant turn so it can be regenerated. */
  truncateAfter: (conversationId: string, messageId: string) => void

  // --- selectors ---
  getConversation: (id: string | null) => Conversation | undefined
  getActiveConversation: () => Conversation | undefined
}

function now(): number {
  return Date.now()
}

export function createEmptyConversation(): Conversation {
  const timestamp = now()
  return {
    id: uid('conv'),
    title: NEW_CHAT_TITLE,
    messages: [],
    createdAt: timestamp,
    updatedAt: timestamp,
    pinned: false,
  }
}

export function createMessage(
  role: ChatMessage['role'],
  content: string,
  status: MessageStatus = 'complete',
): ChatMessage {
  return {
    id: uid('msg'),
    role,
    content,
    createdAt: now(),
    status,
  }
}

/** First user message becomes the title, as in ChatGPT/Claude. */
function deriveTitle(message: ChatMessage): string {
  const firstLine = message.content.trim().split('\n')[0] ?? ''
  const cleaned = firstLine.replace(/^#+\s*/, '').trim()
  return cleaned ? truncate(cleaned, 48) : NEW_CHAT_TITLE
}

export const useChatStore = create<ChatState>()(
  persist(
    (set, get) => ({
      conversations: [],
      activeId: null,
      searchQuery: '',

      createConversation: (activate = true) => {
        const conversation = createEmptyConversation()
        set((state) => ({
          conversations: [conversation, ...state.conversations].slice(
            0,
            MAX_CONVERSATIONS,
          ),
          activeId: activate ? conversation.id : state.activeId,
        }))
        return conversation.id
      },

      deleteConversation: (id) =>
        set((state) => {
          const remaining = state.conversations.filter((c) => c.id !== id)
          let activeId = state.activeId

          if (activeId === id) {
            // Fall back to the neighbour that took its place.
            const index = state.conversations.findIndex((c) => c.id === id)
            const next = remaining[index] ?? remaining[index - 1] ?? remaining[0]
            activeId = next ? next.id : null
          }

          return { conversations: remaining, activeId }
        }),

      deleteAllConversations: () =>
        set({ conversations: [], activeId: null, searchQuery: '' }),

      renameConversation: (id, title) =>
        set((state) => ({
          conversations: state.conversations.map((c) =>
            c.id === id
              ? {
                  ...c,
                  title: title.trim() || NEW_CHAT_TITLE,
                  updatedAt: now(),
                }
              : c,
          ),
        })),

      togglePin: (id) =>
        set((state) => ({
          conversations: state.conversations.map((c) =>
            c.id === id ? { ...c, pinned: !c.pinned } : c,
          ),
        })),

      setActive: (id) => set({ activeId: id }),

      setSearchQuery: (query) => set({ searchQuery: query }),

      appendMessage: (conversationId, message) =>
        set((state) => ({
          conversations: state.conversations.map((c) => {
            if (c.id !== conversationId) return c

            const isFirstUserMessage =
              message.role === 'user' &&
              !c.messages.some((m) => m.role === 'user')

            return {
              ...c,
              messages: [...c.messages, message],
              updatedAt: now(),
              title:
                isFirstUserMessage && c.title === NEW_CHAT_TITLE
                  ? deriveTitle(message)
                  : c.title,
            }
          }),
        })),

      updateMessage: (conversationId, messageId, patch) =>
        set((state) => ({
          conversations: state.conversations.map((c) =>
            c.id === conversationId
              ? {
                  ...c,
                  messages: c.messages.map((m) =>
                    m.id === messageId ? { ...m, ...patch } : m,
                  ),
                  updatedAt: now(),
                }
              : c,
          ),
        })),

      removeMessage: (conversationId, messageId) =>
        set((state) => ({
          conversations: state.conversations.map((c) =>
            c.id === conversationId
              ? {
                  ...c,
                  messages: c.messages.filter((m) => m.id !== messageId),
                  updatedAt: now(),
                }
              : c,
          ),
        })),

      truncateAfter: (conversationId, messageId) =>
        set((state) => ({
          conversations: state.conversations.map((c) => {
            if (c.id !== conversationId) return c
            const index = c.messages.findIndex((m) => m.id === messageId)
            if (index === -1) return c
            return {
              ...c,
              messages: c.messages.slice(0, index),
              updatedAt: now(),
            }
          }),
        })),

      getConversation: (id) =>
        id ? get().conversations.find((c) => c.id === id) : undefined,

      getActiveConversation: () => {
        const { conversations, activeId } = get()
        return conversations.find((c) => c.id === activeId)
      },
    }),
    {
      name: StorageKeys.chat,
      storage: createJSONStorage(() => localStorage),
      version: 1,
      // `searchQuery` is transient UI state and must not persist.
      partialize: (state) => ({
        conversations: state.conversations,
        activeId: state.activeId,
      }),
      /**
       * A request in flight when the tab closed would otherwise rehydrate
       * as a permanently spinning message. Settle those on load.
       */
      onRehydrateStorage: () => (state) => {
        if (!state) return
        state.conversations = state.conversations.map((c) => ({
          ...c,
          messages: c.messages.map((m) =>
            m.status === 'pending' || m.status === 'streaming'
              ? {
                  ...m,
                  status: m.content ? ('complete' as const) : ('error' as const),
                  error: m.content
                    ? undefined
                    : 'Interrupted — the page was reloaded before the response arrived.',
                }
              : m,
          ),
        }))
      },
    },
  ),
)

// ===================================================================
// Derived selectors
// ===================================================================

/**
 * Sorted for the sidebar: pinned first, then most recently updated.
 */
export function sortConversations(conversations: Conversation[]): Conversation[] {
  return [...conversations].sort((a, b) => {
    if (a.pinned !== b.pinned) return a.pinned ? -1 : 1
    return b.updatedAt - a.updatedAt
  })
}

/**
 * Search across titles and message bodies so a conversation is findable
 * by something said inside it, not just by its title.
 */
export function filterConversations(
  conversations: Conversation[],
  query: string,
): Conversation[] {
  const term = query.trim().toLowerCase()
  if (!term) return conversations
  return conversations.filter((c) => {
    if (c.title.toLowerCase().includes(term)) return true
    return c.messages.some((m) => m.content.toLowerCase().includes(term))
  })
}

/** Groups for the sidebar's date headers. */
export function groupConversations(conversations: Conversation[]): Array<{
  label: string
  items: Conversation[]
}> {
  const pinned: Conversation[] = []
  const today: Conversation[] = []
  const week: Conversation[] = []
  const older: Conversation[] = []

  const nowMs = Date.now()
  const dayMs = 86_400_000

  for (const conversation of conversations) {
    if (conversation.pinned) {
      pinned.push(conversation)
      continue
    }
    const age = nowMs - conversation.updatedAt
    if (age < dayMs) today.push(conversation)
    else if (age < dayMs * 7) week.push(conversation)
    else older.push(conversation)
  }

  return [
    { label: 'Pinned', items: pinned },
    { label: 'Today', items: today },
    { label: 'Previous 7 days', items: week },
    { label: 'Older', items: older },
  ].filter((group) => group.items.length > 0)
}

/** Convenience helper used by useAnalyze when a response lands. */
export function applyPipelineResult(
  conversationId: string,
  messageId: string,
  pipeline: PipelineResult,
  content: string,
  gatewayQueryId: string,
  processingTimeSeconds: number,
  verificationMode: VerificationMode,
): void {
  useChatStore.getState().updateMessage(conversationId, messageId, {
    content,
    pipeline,
    gatewayQueryId,
    processingTimeSeconds,
    verificationMode,
  })
}
