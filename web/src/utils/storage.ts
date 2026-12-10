/**
 * storage.ts — namespaced, failure-tolerant localStorage.
 *
 * Access is wrapped because localStorage throws in private-browsing
 * modes and when the origin has storage disabled. A storage failure
 * must never take down the app.
 */

const NAMESPACE = 'auto-analyst'

export const StorageKeys = {
  chat: `${NAMESPACE}:chat`,
  settings: `${NAMESPACE}:settings`,
  uploads: `${NAMESPACE}:uploads`,
  theme: `${NAMESPACE}:theme`,
} as const

function safeStorage(): Storage | null {
  try {
    const probe = '__aa_probe__'
    window.localStorage.setItem(probe, '1')
    window.localStorage.removeItem(probe)
    return window.localStorage
  } catch {
    return null
  }
}

const store = typeof window !== 'undefined' ? safeStorage() : null

export function readJson<T>(key: string, fallback: T): T {
  if (!store) return fallback
  try {
    const raw = store.getItem(key)
    if (raw === null) return fallback
    return JSON.parse(raw) as T
  } catch {
    return fallback
  }
}

export function writeJson(key: string, value: unknown): boolean {
  if (!store) return false
  try {
    store.setItem(key, JSON.stringify(value))
    return true
  } catch {
    // Most likely QuotaExceededError from a very long history.
    return false
  }
}

export function readRaw(key: string): string | null {
  if (!store) return null
  try {
    return store.getItem(key)
  } catch {
    return null
  }
}

export function writeRaw(key: string, value: string): boolean {
  if (!store) return false
  try {
    store.setItem(key, value)
    return true
  } catch {
    return false
  }
}

export function remove(key: string): void {
  if (!store) return
  try {
    store.removeItem(key)
  } catch {
    /* ignore */
  }
}

/** Exposed so the UI can warn when persistence is unavailable. */
export const isStorageAvailable = store !== null
