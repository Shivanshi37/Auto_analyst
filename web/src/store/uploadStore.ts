/**
 * uploadStore.ts
 *
 * Tracks documents uploaded from this browser.
 *
 * SCOPE NOTE — the backend exposes only POST /api/v1/upload. There is
 * no list, delete or fetch endpoint. Consequently:
 *
 *   - This list reflects uploads made from THIS browser only. Documents
 *     ingested by other clients, or by scripts/ingest_documents.py, are
 *     in ChromaDB but cannot be enumerated here.
 *   - `remove` deletes the local record only. The file in data/uploads
 *     and its embeddings in ChromaDB are untouched. The UI says so.
 *
 * The File object is kept in memory (not persisted) purely to power the
 * local .txt preview; it is unavailable after a reload, which the
 * preview UI handles.
 */

import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'
import type { IngestionResult } from '@/types/api'
import { uid } from '@/utils/id'
import { StorageKeys } from '@/utils/storage'

export type UploadStatus = 'queued' | 'uploading' | 'ingesting' | 'done' | 'error'

export interface UploadRecord {
  id: string
  name: string
  size: number
  type: string
  status: UploadStatus
  /** 0..100 for the byte-transfer phase. */
  progress: number
  uploadedAt: number
  /** Server-side path returned by the upload endpoint. */
  filePath?: string
  ingestion?: IngestionResult
  error?: string
}

interface UploadState {
  uploads: UploadRecord[]
  /** Not persisted — used for local text preview only. */
  files: Record<string, File>

  add: (file: File) => string
  setStatus: (id: string, status: UploadStatus) => void
  setProgress: (id: string, progress: number) => void
  succeed: (id: string, filePath: string, ingestion: IngestionResult) => void
  fail: (id: string, error: string) => void
  remove: (id: string) => void
  clearAll: () => void
  getFile: (id: string) => File | undefined
}

export const useUploadStore = create<UploadState>()(
  persist(
    (set, get) => ({
      uploads: [],
      files: {},

      add: (file) => {
        const id = uid('upl')
        const record: UploadRecord = {
          id,
          name: file.name,
          size: file.size,
          type: file.type || 'application/octet-stream',
          status: 'queued',
          progress: 0,
          uploadedAt: Date.now(),
        }
        set((state) => ({
          uploads: [record, ...state.uploads],
          files: { ...state.files, [id]: file },
        }))
        return id
      },

      setStatus: (id, status) =>
        set((state) => ({
          uploads: state.uploads.map((u) => (u.id === id ? { ...u, status } : u)),
        })),

      setProgress: (id, progress) =>
        set((state) => ({
          uploads: state.uploads.map((u) =>
            u.id === id
              ? {
                  ...u,
                  progress,
                  // Bytes delivered; the server is now parsing/embedding.
                  status: progress >= 100 ? 'ingesting' : 'uploading',
                }
              : u,
          ),
        })),

      succeed: (id, filePath, ingestion) =>
        set((state) => ({
          uploads: state.uploads.map((u) =>
            u.id === id
              ? { ...u, status: 'done', progress: 100, filePath, ingestion, error: undefined }
              : u,
          ),
        })),

      fail: (id, error) =>
        set((state) => ({
          uploads: state.uploads.map((u) =>
            u.id === id ? { ...u, status: 'error', error } : u,
          ),
        })),

      remove: (id) =>
        set((state) => {
          const files = { ...state.files }
          delete files[id]
          return { uploads: state.uploads.filter((u) => u.id !== id), files }
        }),

      clearAll: () => set({ uploads: [], files: {} }),

      getFile: (id) => get().files[id],
    }),
    {
      name: StorageKeys.uploads,
      storage: createJSONStorage(() => localStorage),
      version: 1,
      // File objects are not serialisable and must not be persisted.
      partialize: (state) => ({ uploads: state.uploads }),
      /** Settle uploads that were interrupted by a reload. */
      onRehydrateStorage: () => (state) => {
        if (!state) return
        state.files = {}
        state.uploads = state.uploads.map((u) =>
          u.status === 'uploading' || u.status === 'queued' || u.status === 'ingesting'
            ? {
                ...u,
                status: 'error' as const,
                error: 'Interrupted — the page was reloaded during upload.',
              }
            : u,
        )
      },
    },
  ),
)
