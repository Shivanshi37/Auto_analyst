/**
 * uploadService.ts
 *
 * Wraps POST /api/v1/upload.
 *
 * The endpoint takes a single multipart field named `file`
 * (edge/gateway.py -> `file: UploadFile = File(...)`), saves it to
 * data/uploads and runs DocumentIngestionService.ingest on it.
 *
 * SCOPE NOTE — there is no backend endpoint to list, delete or fetch an
 * uploaded document. The uploaded-file list in the UI is therefore
 * client-side bookkeeping of what THIS browser uploaded, and "remove"
 * removes it from that list only; the file and its ChromaDB embeddings
 * stay on the server. The UI states this explicitly rather than
 * implying a delete that does not exist.
 */

import { ApiError } from './apiClient'
import type { UploadResponse } from '@/types/api'

export const ACCEPTED_EXTENSIONS = ['.pdf', '.docx', '.txt'] as const

export const ACCEPT_ATTRIBUTE =
  '.pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain'

/** Guards against multi-minute uploads that will fail server-side anyway. */
export const MAX_FILE_BYTES = 25 * 1024 * 1024

export function validateFile(file: File): string | null {
  const name = file.name.toLowerCase()
  const ok = ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext))
  if (!ok) {
    return `Unsupported file type. Accepted: ${ACCEPTED_EXTENSIONS.join(', ')}`
  }
  if (file.size > MAX_FILE_BYTES) {
    return `File exceeds the ${Math.round(MAX_FILE_BYTES / 1024 / 1024)} MB limit.`
  }
  if (file.size === 0) {
    return 'File is empty.'
  }
  return null
}

export interface UploadParams {
  file: File
  apiKey: string
  signal?: AbortSignal
  /** Receives 0..100. Only fires while the body is being sent. */
  onProgress?: (percent: number) => void
}

/**
 * Uploads via XMLHttpRequest rather than fetch.
 *
 * This is deliberate: fetch exposes no upload-progress events, and the
 * spec requires a real progress indicator. The response is normalised
 * into the same ApiError type the rest of the app handles.
 */
export function uploadDocument(params: UploadParams): Promise<UploadResponse> {
  const { file, apiKey, signal, onProgress } = params

  return new Promise<UploadResponse>((resolve, reject) => {
    const form = new FormData()
    form.append('file', file, file.name)

    const xhr = new XMLHttpRequest()
    const base = import.meta.env.VITE_API_BASE ?? '/api/v1'
    xhr.open('POST', `${base}/upload`, true)

    if (apiKey) xhr.setRequestHeader('x-api-key', apiKey)
    xhr.setRequestHeader('Accept', 'application/json')
    // Content-Type is intentionally not set: the browser must generate
    // the multipart boundary itself.

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100))
      }
    }

    // Bytes are sent; ingestion (parsing + embedding) now runs server
    // side and can take a while, so hold at 100 rather than resolving.
    xhr.upload.onload = () => onProgress?.(100)

    xhr.onload = () => {
      let payload: unknown = null
      try {
        payload = xhr.responseText ? JSON.parse(xhr.responseText) : null
      } catch {
        payload = xhr.responseText
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload as UploadResponse)
        return
      }

      // FastAPI puts the reason in `detail`; fall back to the status
      // line, then to a generic message.
      let message = ''
      if (payload && typeof payload === 'object') {
        const detail = (payload as Record<string, unknown>).detail
        if (typeof detail === 'string') message = detail
      }
      if (!message) message = xhr.statusText || 'Upload failed.'

      reject(new ApiError(message, xhr.status, payload))
    }

    xhr.onerror = () =>
      reject(new ApiError('Network error while uploading the document.', 0))

    xhr.ontimeout = () => reject(new ApiError('The upload timed out.', 408))

    xhr.onabort = () => reject(new ApiError('Upload cancelled.', 0))

    // Ingestion of a large PDF is slow; allow ten minutes.
    xhr.timeout = 1000 * 60 * 10

    if (signal) {
      if (signal.aborted) {
        xhr.abort()
        return
      }
      signal.addEventListener('abort', () => xhr.abort(), { once: true })
    }

    xhr.send(form)
  })
}

/**
 * Read a plain-text file locally for preview.
 *
 * Only .txt is previewable in-browser: PDF and DOCX are binary and the
 * backend exposes no render/extract endpoint, so for those we show
 * metadata and the ingestion result instead of a body preview.
 */
export function readTextPreview(file: File, maxChars = 20000): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const text = typeof reader.result === 'string' ? reader.result : ''
      resolve(text.length > maxChars ? `${text.slice(0, maxChars)}\n\n…truncated…` : text)
    }
    reader.onerror = () => reject(new Error('Could not read the file.'))
    reader.readAsText(file)
  })
}
