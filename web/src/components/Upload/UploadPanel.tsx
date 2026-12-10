/**
 * UploadPanel.tsx
 *
 * Document ingestion surface.
 *
 * Backed by the real POST /api/v1/upload endpoint, which saves the file
 * to data/uploads and runs DocumentIngestionService.ingest on it. The
 * ingestion result the backend returns is displayed verbatim.
 *
 * The list itself is local bookkeeping — see uploadStore.ts for why —
 * and the UI states that plainly instead of implying a server-side
 * delete that does not exist.
 */

import { useState } from 'react'
import { useUploadStore, type UploadRecord } from '@/store/uploadStore'
import { useUpload } from '@/hooks/useUpload'
import { readTextPreview } from '@/services/uploadService'
import { Modal, ConfirmDialog } from '@/components/common/Modal'
import { IconButton } from '@/components/common/Button'
import {
  AlertIcon,
  CheckCircleIcon,
  EyeIcon,
  FileIcon,
  InfoIcon,
  TrashIcon,
} from '@/components/common/Icons'
import { Dropzone } from './Dropzone'
import { formatBytes, formatRelative, prettyJson } from '@/utils/format'
import { toast } from '@/store/toastStore'
import { cn } from '@/utils/cn'
import './Upload.css'

interface UploadPanelProps {
  open: boolean
  onClose: () => void
}

export function UploadPanel({ open, onClose }: UploadPanelProps) {
  const uploads = useUploadStore((state) => state.uploads)
  const removeUpload = useUploadStore((state) => state.remove)
  const getFile = useUploadStore((state) => state.getFile)

  const { isUploading, uploadFiles } = useUpload()

  const [previewOf, setPreviewOf] = useState<UploadRecord | null>(null)
  const [previewText, setPreviewText] = useState<string | null>(null)
  const [previewError, setPreviewError] = useState<string | null>(null)
  const [pendingRemove, setPendingRemove] = useState<UploadRecord | null>(null)

  const openPreview = async (record: UploadRecord) => {
    setPreviewOf(record)
    setPreviewText(null)
    setPreviewError(null)

    const file = getFile(record.id)

    if (!file) {
      setPreviewError(
        'The file contents are no longer in memory. Local preview is only available in the session where the file was uploaded — the backend exposes no endpoint to fetch a stored document back.',
      )
      return
    }

    const isText =
      record.name.toLowerCase().endsWith('.txt') || record.type.startsWith('text/')

    if (!isText) {
      setPreviewError(
        'Only .txt files can be previewed in the browser. PDF and DOCX are binary, and there is no backend endpoint that returns extracted text.',
      )
      return
    }

    try {
      setPreviewText(await readTextPreview(file))
    } catch (error) {
      setPreviewError(
        error instanceof Error ? error.message : 'Could not read the file.',
      )
    }
  }

  const confirmRemove = () => {
    if (!pendingRemove) return
    removeUpload(pendingRemove.id)
    toast.info(
      'Removed from list',
      'The document remains indexed on the server.',
    )
    setPendingRemove(null)
  }

  return (
    <>
      <Modal
        open={open}
        onClose={onClose}
        title="Documents"
        subtitle="Upload PDF, DOCX or TXT to index them into the vector store"
        width="wide"
      >
        <Dropzone onFiles={(files) => void uploadFiles(files)} disabled={isUploading} />

        <div className="uploads">
          {uploads.length === 0 ? (
            <p className="uploads__empty">
              Nothing uploaded from this browser yet.
            </p>
          ) : (
            <>
              <div className="uploads__header">
                <span className="uploads__title">
                  Uploaded from this browser ({uploads.length})
                </span>
              </div>

              {uploads.map((record) => (
                <UploadItem
                  key={record.id}
                  record={record}
                  onPreview={() => void openPreview(record)}
                  onRemove={() => setPendingRemove(record)}
                />
              ))}
            </>
          )}
        </div>

        <div className="notice notice--info" style={{ marginTop: 'var(--space-4)' }}>
          <span className="notice__icon">
            <InfoIcon size={14} />
          </span>
          <span>
            The API provides upload and indexing only — there is no endpoint to
            list or delete stored documents. This list therefore shows what{' '}
            <strong>this browser</strong> uploaded, and removing an entry clears
            it from the list without deleting the file in{' '}
            <code>data/uploads</code> or its embeddings in ChromaDB. Documents
            indexed elsewhere are still searchable by the retriever even though
            they do not appear here.
          </span>
        </div>
      </Modal>

      {/* --- preview --- */}
      <Modal
        open={previewOf !== null}
        onClose={() => setPreviewOf(null)}
        title={previewOf?.name ?? 'Preview'}
        subtitle="File details and ingestion result"
      >
        {previewOf && (
          <>
            <table className="upload-meta-table">
              <tbody>
                <tr>
                  <td>Size</td>
                  <td>{formatBytes(previewOf.size)}</td>
                </tr>
                <tr>
                  <td>Type</td>
                  <td>{previewOf.type}</td>
                </tr>
                <tr>
                  <td>Uploaded</td>
                  <td>{formatRelative(previewOf.uploadedAt)}</td>
                </tr>
                {previewOf.filePath && (
                  <tr>
                    <td>Server path</td>
                    <td>{previewOf.filePath}</td>
                  </tr>
                )}
                <tr>
                  <td>Status</td>
                  <td>{previewOf.status}</td>
                </tr>
              </tbody>
            </table>

            {previewOf.ingestion && (
              <>
                <h4 className="uploads__title" style={{ marginBottom: 'var(--space-2)' }}>
                  Ingestion result
                </h4>
                <div className="upload-preview" style={{ marginBottom: 'var(--space-4)' }}>
                  {prettyJson(previewOf.ingestion)}
                </div>
              </>
            )}

            <h4 className="uploads__title" style={{ marginBottom: 'var(--space-2)' }}>
              Content preview
            </h4>

            {previewError && (
              <div className="notice notice--warning">
                <span className="notice__icon">
                  <AlertIcon size={14} />
                </span>
                <span>{previewError}</span>
              </div>
            )}

            {previewText !== null && (
              <div className="upload-preview">{previewText}</div>
            )}

            {previewText === null && !previewError && (
              <p className="uploads__empty">Reading file…</p>
            )}
          </>
        )}
      </Modal>

      <ConfirmDialog
        open={pendingRemove !== null}
        title="Remove from list"
        message={`“${pendingRemove?.name ?? ''}” will be removed from this list only. The file stays in data/uploads and its embeddings remain in ChromaDB — the backend has no delete endpoint.`}
        confirmLabel="Remove"
        destructive
        onConfirm={confirmRemove}
        onCancel={() => setPendingRemove(null)}
      />
    </>
  )
}

// ===================================================================
// Row
// ===================================================================

interface UploadItemProps {
  record: UploadRecord
  onPreview: () => void
  onRemove: () => void
}

function UploadItem({ record, onPreview, onRemove }: UploadItemProps) {
  const inFlight = record.status === 'uploading' || record.status === 'ingesting'

  /** The ingestion service returns varying key names; probe both. */
  const chunkCount =
    typeof record.ingestion?.chunks === 'number'
      ? record.ingestion.chunks
      : typeof record.ingestion?.chunks_created === 'number'
        ? record.ingestion.chunks_created
        : undefined

  return (
    <div
      className={cn(
        'upload-item',
        record.status === 'done' && 'upload-item--done',
        record.status === 'error' && 'upload-item--error',
      )}
    >
      <span className="upload-item__icon">
        {record.status === 'done' ? (
          <CheckCircleIcon size={16} />
        ) : record.status === 'error' ? (
          <AlertIcon size={16} />
        ) : (
          <FileIcon size={16} />
        )}
      </span>

      <div className="upload-item__body">
        <div className="upload-item__name" title={record.name}>
          {record.name}
        </div>

        <div className="upload-item__meta">
          <span>{formatBytes(record.size)}</span>
          <span aria-hidden="true">·</span>
          <span>
            {record.status === 'uploading' && `Uploading ${record.progress}%`}
            {record.status === 'ingesting' && 'Parsing and embedding…'}
            {record.status === 'queued' && 'Queued'}
            {record.status === 'done' && 'Indexed'}
            {record.status === 'error' && 'Failed'}
          </span>
          {chunkCount !== undefined && (
            <>
              <span aria-hidden="true">·</span>
              <span>{chunkCount} chunks</span>
            </>
          )}
          <span aria-hidden="true">·</span>
          <span>{formatRelative(record.uploadedAt)}</span>
        </div>

        {inFlight && (
          <div className="upload-progress">
            <div
              className={cn(
                'upload-progress__fill',
                record.status === 'ingesting' &&
                  'upload-progress__fill--indeterminate',
              )}
              style={{ width: `${record.progress}%` }}
            />
          </div>
        )}

        {record.error && <p className="upload-item__error">{record.error}</p>}
      </div>

      <div className="upload-item__actions">
        <IconButton size="sm" label="Preview file" onClick={onPreview}>
          <EyeIcon size={14} />
        </IconButton>
        <IconButton
          size="sm"
          label="Remove from list"
          onClick={onRemove}
          disabled={inFlight}
        >
          <TrashIcon size={14} />
        </IconButton>
      </div>
    </div>
  )
}
