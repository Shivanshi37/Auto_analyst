/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_BACKEND_URL?: string
  readonly VITE_API_BASE?: string
  readonly VITE_API_KEY?: string
  /** 'true' when a reverse proxy adds the x-api-key header (Docker build). */
  readonly VITE_KEY_AT_PROXY?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
