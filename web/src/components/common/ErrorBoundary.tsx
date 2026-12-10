/**
 * ErrorBoundary.tsx
 *
 * Prevents a render error in one panel (a malformed pipeline payload,
 * for example) from blanking the whole application.
 */

import { Component, type ErrorInfo, type ReactNode } from 'react'
import { Button } from './Button'
import { AlertIcon } from './Icons'

interface Props {
  children: ReactNode
  /** Shown instead of the default panel when provided. */
  fallback?: ReactNode
  /** Identifies the failing region in the console log. */
  label?: string
}

interface State {
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error(
      `[Auto-Analyst] Render error in ${this.props.label ?? 'component'}:`,
      error,
      info.componentStack,
    )
  }

  private reset = () => this.setState({ error: null })

  render() {
    const { error } = this.state

    if (!error) return this.props.children
    if (this.props.fallback) return this.props.fallback

    return (
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'flex-start',
          gap: 'var(--space-3)',
          padding: 'var(--space-5)',
          margin: 'var(--space-4) 0',
          background: 'var(--danger-soft)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-md)',
        }}
        role="alert"
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 'var(--space-2)',
            color: 'var(--danger)',
            fontWeight: 600,
            fontSize: 'var(--text-sm)',
          }}
        >
          <AlertIcon size={16} />
          Something went wrong rendering {this.props.label ?? 'this section'}
        </div>

        <p
          style={{
            fontSize: 'var(--text-xs)',
            color: 'var(--text-secondary)',
            fontFamily: 'var(--font-mono)',
            wordBreak: 'break-word',
          }}
        >
          {error.message}
        </p>

        <Button size="sm" onClick={this.reset}>
          Try again
        </Button>
      </div>
    )
  }
}
