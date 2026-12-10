/**
 * Dropzone.tsx — drag-and-drop / click-to-browse file target.
 */

import { useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import { ACCEPT_ATTRIBUTE, ACCEPTED_EXTENSIONS, MAX_FILE_BYTES } from '@/services/uploadService'
import { UploadIcon } from '@/components/common/Icons'
import { cn } from '@/utils/cn'
import './Upload.css'

interface DropzoneProps {
  onFiles: (files: File[]) => void
  disabled?: boolean
}

export function Dropzone({ onFiles, disabled = false }: DropzoneProps) {
  const [isActive, setIsActive] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const dragDepth = useRef(0)

  const handleDrop = (event: DragEvent) => {
    event.preventDefault()
    dragDepth.current = 0
    setIsActive(false)
    if (disabled) return

    const files = Array.from(event.dataTransfer.files)
    if (files.length > 0) onFiles(files)
  }

  const handleChange = (event: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? [])
    if (files.length > 0) onFiles(files)
    event.target.value = ''
  }

  return (
    <div
      className={cn('dropzone', isActive && 'dropzone--active')}
      onDragEnter={(event) => {
        event.preventDefault()
        if (!event.dataTransfer.types.includes('Files')) return
        dragDepth.current += 1
        setIsActive(true)
      }}
      onDragOver={(event) => event.preventDefault()}
      onDragLeave={(event) => {
        event.preventDefault()
        dragDepth.current -= 1
        if (dragDepth.current <= 0) {
          dragDepth.current = 0
          setIsActive(false)
        }
      }}
      onDrop={handleDrop}
      onClick={() => !disabled && inputRef.current?.click()}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          if (!disabled) inputRef.current?.click()
        }
      }}
      role="button"
      tabIndex={0}
      aria-label="Upload documents"
      aria-disabled={disabled}
      style={disabled ? { opacity: 0.6, cursor: 'not-allowed' } : undefined}
    >
      <input
        ref={inputRef}
        type="file"
        multiple
        accept={ACCEPT_ATTRIBUTE}
        onChange={handleChange}
        style={{ display: 'none' }}
        tabIndex={-1}
      />

      <span className="dropzone__icon">
        <UploadIcon size={26} />
      </span>

      <span className="dropzone__title">
        Drop files here, or click to browse
      </span>

      <span className="dropzone__hint">
        {ACCEPTED_EXTENSIONS.join(', ')} · up to{' '}
        {Math.round(MAX_FILE_BYTES / 1024 / 1024)} MB each
      </span>
    </div>
  )
}
