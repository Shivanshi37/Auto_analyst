/**
 * toastStore.ts
 *
 * Minimal toast queue.
 *
 * Implemented in-house rather than pulling a dependency: the surface
 * needed is small and this keeps full control over styling, stacking
 * and the reduced-motion behaviour.
 */

import { create } from 'zustand'
import { uid } from '@/utils/id'

export type ToastVariant = 'success' | 'error' | 'info' | 'warning'

export interface Toast {
  id: string
  variant: ToastVariant
  title: string
  description?: string
  /** Milliseconds. 0 keeps the toast until dismissed. */
  duration: number
  action?: { label: string; onClick: () => void }
}

interface ToastState {
  toasts: Toast[]
  push: (toast: Omit<Toast, 'id' | 'duration'> & { duration?: number }) => string
  dismiss: (id: string) => void
  clear: () => void
}

const DEFAULT_DURATION = 5000
/** Prevents a runaway loop from filling the screen. */
const MAX_VISIBLE = 4

export const useToastStore = create<ToastState>((set) => ({
  toasts: [],

  push: (toast) => {
    const id = uid('toast')
    const entry: Toast = {
      id,
      variant: toast.variant,
      title: toast.title,
      duration: toast.duration ?? DEFAULT_DURATION,
      ...(toast.description !== undefined ? { description: toast.description } : {}),
      ...(toast.action !== undefined ? { action: toast.action } : {}),
    }

    set((state) => ({ toasts: [...state.toasts, entry].slice(-MAX_VISIBLE) }))

    if (entry.duration > 0) {
      window.setTimeout(() => {
        set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) }))
      }, entry.duration)
    }

    return id
  },

  dismiss: (id) =>
    set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) })),

  clear: () => set({ toasts: [] }),
}))

/**
 * Imperative helper so services and event handlers can raise toasts
 * without being React components.
 */
export const toast = {
  success: (title: string, description?: string) =>
    useToastStore.getState().push({ variant: 'success', title, description }),
  error: (title: string, description?: string) =>
    // Errors persist longer: they usually carry an action to take.
    useToastStore.getState().push({ variant: 'error', title, description, duration: 8000 }),
  info: (title: string, description?: string) =>
    useToastStore.getState().push({ variant: 'info', title, description }),
  warning: (title: string, description?: string) =>
    useToastStore.getState().push({ variant: 'warning', title, description, duration: 7000 }),
}
