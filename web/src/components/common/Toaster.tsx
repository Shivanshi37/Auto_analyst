/**
 * Toaster.tsx — renders the toast queue.
 */

import { createPortal } from 'react-dom'
import { useToastStore, type ToastVariant } from '@/store/toastStore'
import {
  AlertIcon,
  CheckCircleIcon,
  CloseIcon,
  InfoIcon,
  XCircleIcon,
} from './Icons'
import './common.css'

function VariantIcon({ variant }: { variant: ToastVariant }) {
  switch (variant) {
    case 'success':
      return <CheckCircleIcon size={17} />
    case 'error':
      return <XCircleIcon size={17} />
    case 'warning':
      return <AlertIcon size={17} />
    default:
      return <InfoIcon size={17} />
  }
}

export function Toaster() {
  const toasts = useToastStore((state) => state.toasts)
  const dismiss = useToastStore((state) => state.dismiss)

  if (toasts.length === 0) return null

  return createPortal(
    <div
      className="toast-viewport"
      // Announced politely so toasts never interrupt the reader mid-sentence.
      role="status"
      aria-live="polite"
      aria-atomic="false"
    >
      {toasts.map((item) => (
        <div key={item.id} className={`toast toast--${item.variant}`}>
          <span className="toast__icon">
            <VariantIcon variant={item.variant} />
          </span>

          <div className="toast__content">
            <p className="toast__title">{item.title}</p>
            {item.description && (
              <p className="toast__description">{item.description}</p>
            )}
            {item.action && (
              <button
                className="toast__action"
                onClick={() => {
                  item.action?.onClick()
                  dismiss(item.id)
                }}
              >
                {item.action.label}
              </button>
            )}
          </div>

          <button
            className="icon-btn icon-btn--sm toast__close"
            onClick={() => dismiss(item.id)}
            aria-label="Dismiss notification"
          >
            <CloseIcon size={14} />
          </button>
        </div>
      ))}
    </div>,
    document.body,
  )
}
