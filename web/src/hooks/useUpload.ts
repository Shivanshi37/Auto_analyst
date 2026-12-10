/**
 * useUpload.ts
 *
 * Drives document upload against POST /api/v1/upload.
 */

import { useCallback, useRef, useState } from 'react'
import { uploadDocument, validateFile } from '@/services/uploadService'
import { ApiError } from '@/services/apiClient'
import { useUploadStore } from '@/store/uploadStore'
import { useSettingsStore } from '@/store/settingsStore'
import { canCallApi } from '@/types/settings'
import { toast } from '@/store/toastStore'

export function useUpload() {
  const [isUploading, setIsUploading] = useState(false)
  const controllersRef = useRef<Map<string, AbortController>>(new Map())

  const uploadFiles = useCallback(async (files: File[]) => {
    const settings = useSettingsStore.getState()

    if (!canCallApi(settings.apiKey)) {
      toast.error('API key required', 'The upload endpoint requires x-api-key.')
      return
    }

    const store = useUploadStore.getState()
    const accepted: Array<{ id: string; file: File }> = []

    for (const file of files) {
      const error = validateFile(file)
      if (error) {
        toast.warning(`Skipped ${file.name}`, error)
        continue
      }
      accepted.push({ id: store.add(file), file })
    }

    if (accepted.length === 0) return

    setIsUploading(true)

    // Sequential rather than parallel: ingestion embeds the whole
    // document, and the endpoint shares the 20 req/min gateway limit.
    for (const { id, file } of accepted) {
      const controller = new AbortController()
      controllersRef.current.set(id, controller)

      try {
        useUploadStore.getState().setStatus(id, 'uploading')

        const response = await uploadDocument({
          file,
          apiKey: settings.apiKey,
          signal: controller.signal,
          onProgress: (percent) =>
            useUploadStore.getState().setProgress(id, percent),
        })

        useUploadStore
          .getState()
          .succeed(id, response.file_path, response.ingestion ?? {})

        toast.success(
          `Indexed ${response.file_name}`,
          'The document is now searchable by the retriever.',
        )
      } catch (error) {
        const message =
          error instanceof ApiError
            ? error.friendlyMessage
            : error instanceof Error
              ? error.message
              : 'Upload failed.'

        useUploadStore.getState().fail(id, message)
        toast.error(`Failed to upload ${file.name}`, message)
      } finally {
        controllersRef.current.delete(id)
      }
    }

    setIsUploading(false)
  }, [])

  const cancelUpload = useCallback((id: string) => {
    controllersRef.current.get(id)?.abort()
  }, [])

  return { isUploading, uploadFiles, cancelUpload }
}
