/**
 * Composer.tsx
 *
 * Message input: auto-growing textarea, send/stop, live character and
 * token counters, verification-mode switch, and drag-and-drop upload.
 */

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type KeyboardEvent,
} from 'react'
import { QUERY_MAX_LENGTH, QUERY_MIN_LENGTH } from '@/services/analyzeService'
import { useSettingsStore } from '@/store/settingsStore'
import { useUpload } from '@/hooks/useUpload'
import { Segmented, type SegmentOption } from '@/components/common/Controls'
import { VERIFICATION_MODES } from '@/config/verificationModes'
import { IconButton } from '@/components/common/Button'
import { SendIcon, StopIcon, UploadIcon } from '@/components/common/Icons'
import { ACCEPT_ATTRIBUTE } from '@/services/uploadService'
import { estimateTokens } from '@/utils/tokens'
import type { VerificationMode } from '@/types/api'
import { cn } from '@/utils/cn'
import './Chat.css'

interface ComposerProps {
  onSend: (query: string) => void
  onStop: () => void
  isRunning: boolean
  /**
   * Text pushed in from outside (a suggestion card). `presetNonce`
   * changes on every push so selecting the same suggestion twice still
   * refills the box after the user has edited it.
   */
  preset?: string
  presetNonce?: number
}

/**
 * Only the modes the input guard actually accepts are offered here.
 * The full list, including the ones the backend blocks, is shown in
 * Settings where there is room to explain why.
 */
const MODE_OPTIONS: Array<SegmentOption<VerificationMode>> = VERIFICATION_MODES.filter(
  (mode) => mode.accepted,
).map((mode) => ({
  value: mode.value,
  label: mode.label,
  title: `${mode.description}\n\nSent as verification_mode="${mode.value}"`,
}))

export function Composer({
  onSend,
  onStop,
  isRunning,
  preset,
  presetNonce = 0,
}: ComposerProps) {
  const [value, setValue] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  /** Nested dragenter/dragleave events would otherwise flicker the state. */
  const dragDepth = useRef(0)

  const verificationMode = useSettingsStore((state) => state.verificationMode)
  const sendOnEnter = useSettingsStore((state) => state.sendOnEnter)
  const update = useSettingsStore((state) => state.update)

  const { uploadFiles } = useUpload()

  // Auto-grow the textarea up to the CSS max-height.
  const resize = useCallback(() => {
    const element = textareaRef.current
    if (!element) return
    element.style.height = 'auto'
    element.style.height = `${Math.min(element.scrollHeight, 220)}px`
  }, [])

  useEffect(resize, [value, resize])

  // Return focus once a run finishes so the next question can be typed.
  useEffect(() => {
    if (!isRunning) textareaRef.current?.focus()
  }, [isRunning])

  // Accept a suggestion pushed in from the empty state, then put the
  // caret at the end so the user can keep typing.
  useEffect(() => {
    if (presetNonce === 0 || preset === undefined) return
    setValue(preset)
    requestAnimationFrame(() => {
      const element = textareaRef.current
      if (!element) return
      element.focus()
      element.setSelectionRange(preset.length, preset.length)
    })
    // Intentionally keyed on the nonce alone.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [presetNonce])

  const trimmedLength = value.trim().length
  const canSend =
    !isRunning &&
    trimmedLength >= QUERY_MIN_LENGTH &&
    trimmedLength <= QUERY_MAX_LENGTH

  const submit = () => {
    if (!canSend) return
    onSend(value)
    setValue('')
    // Collapse back to one row immediately.
    requestAnimationFrame(resize)
  }

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    // Ctrl/Cmd+Enter always sends, regardless of the Enter preference.
    if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
      event.preventDefault()
      submit()
      return
    }

    if (event.key === 'Enter' && !event.shiftKey && sendOnEnter) {
      event.preventDefault()
      submit()
    }
  }

  const onDragEnter = (event: DragEvent) => {
    event.preventDefault()
    if (!event.dataTransfer.types.includes('Files')) return
    dragDepth.current += 1
    setIsDragging(true)
  }

  const onDragLeave = (event: DragEvent) => {
    event.preventDefault()
    dragDepth.current -= 1
    if (dragDepth.current <= 0) {
      dragDepth.current = 0
      setIsDragging(false)
    }
  }

  const onDrop = (event: DragEvent) => {
    event.preventDefault()
    dragDepth.current = 0
    setIsDragging(false)
    const files = Array.from(event.dataTransfer.files)
    if (files.length > 0) void uploadFiles(files)
  }

  const onPickFiles = (event: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? [])
    if (files.length > 0) void uploadFiles(files)
    // Reset so re-picking the same file fires change again.
    event.target.value = ''
  }

  const overLimit = trimmedLength > QUERY_MAX_LENGTH
  const nearLimit = trimmedLength > QUERY_MAX_LENGTH * 0.9

  return (
    <div className="composer">
      <div className="composer__inner">
        <div
          className={cn(
            'composer__box',
            isDragging && 'composer__box--dragging',
          )}
          onDragEnter={onDragEnter}
          onDragOver={(event) => event.preventDefault()}
          onDragLeave={onDragLeave}
          onDrop={onDrop}
        >
          {isDragging && (
            <div className="composer__drop-hint">
              Drop PDF, DOCX or TXT to index it
            </div>
          )}

          <textarea
            ref={textareaRef}
            className="composer__textarea"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Ask a research question…"
            rows={1}
            aria-label="Message"
            disabled={isRunning}
            spellCheck
          />

          <div className="composer__actions">
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept={ACCEPT_ATTRIBUTE}
              onChange={onPickFiles}
              style={{ display: 'none' }}
              tabIndex={-1}
            />

            <IconButton
              label="Upload a document"
              onClick={() => fileInputRef.current?.click()}
              disabled={isRunning}
            >
              <UploadIcon size={17} />
            </IconButton>

            {isRunning ? (
              <button
                className="composer__stop"
                onClick={onStop}
                aria-label="Stop generation"
                title="Stop generation"
                type="button"
              >
                <StopIcon size={13} />
              </button>
            ) : (
              <button
                className="composer__send"
                onClick={submit}
                disabled={!canSend}
                aria-label="Send message"
                title={
                  trimmedLength < QUERY_MIN_LENGTH
                    ? `Enter at least ${QUERY_MIN_LENGTH} characters`
                    : 'Send message'
                }
                type="button"
              >
                <SendIcon size={16} />
              </button>
            )}
          </div>
        </div>

        <div className="composer__footer">
          <Segmented
            value={verificationMode}
            options={MODE_OPTIONS}
            onChange={(mode) => update('verificationMode', mode)}
            ariaLabel="Verification mode"
          />

          <span className="composer__spacer" />

          {trimmedLength > 0 && (
            <span
              className={cn(
                'composer__counter',
                overLimit
                  ? 'composer__counter--over'
                  : nearLimit && 'composer__counter--warn',
              )}
            >
              {trimmedLength.toLocaleString()}/{QUERY_MAX_LENGTH.toLocaleString()} ·
              ~{estimateTokens(value)} tokens
            </span>
          )}

          <span className="composer__hint">
            <kbd>{sendOnEnter ? 'Enter' : 'Ctrl+Enter'}</kbd> to send
            {sendOnEnter && (
              <>
                {' · '}
                <kbd>Shift+Enter</kbd> for newline
              </>
            )}
          </span>
        </div>
      </div>
    </div>
  )
}
