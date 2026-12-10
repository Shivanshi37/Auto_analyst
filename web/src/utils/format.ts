/**
 * format.ts — presentation helpers.
 *
 * Every function tolerates undefined/null/NaN because the backend
 * omits fields on the failure branch.
 */

/** True when the value is a usable, finite number. */
export function isNum(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

/**
 * Render a 0..1 score as a percentage.
 * Returns the em-dash placeholder when the value is unavailable.
 */
export function toPercent(value: unknown, digits = 0): string {
  if (!isNum(value)) return '—'
  return `${(clamp01(value) * 100).toFixed(digits)}%`
}

/** Render a raw 0..1 score, e.g. "0.82". */
export function toScore(value: unknown, digits = 2): string {
  if (!isNum(value)) return '—'
  return value.toFixed(digits)
}

export function clamp01(value: number): number {
  if (!Number.isFinite(value)) return 0
  return Math.min(1, Math.max(0, value))
}

/** Seconds -> "820ms" | "1.24s" | "1m 04s". */
export function formatDuration(seconds: unknown): string {
  if (!isNum(seconds) || seconds < 0) return '—'
  if (seconds < 1) return `${Math.round(seconds * 1000)}ms`
  if (seconds < 60) return `${seconds.toFixed(2)}s`
  // Round first, so 119.6 s is "2m 00s" and never "1m 60s".
  const total = Math.round(seconds)
  const mins = Math.floor(total / 60)
  const rest = total % 60
  return `${mins}m ${String(rest).padStart(2, '0')}s`
}

/** Epoch ms -> locale time, e.g. "14:32". */
export function formatTime(epochMs: number): string {
  try {
    return new Date(epochMs).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return ''
  }
}

/** Epoch ms -> full locale date-time, used in tooltips. */
export function formatDateTime(epochMs: number): string {
  try {
    return new Date(epochMs).toLocaleString()
  } catch {
    return ''
  }
}

/** Epoch ms -> "just now" | "5m ago" | "3d ago" | date. */
export function formatRelative(epochMs: number, now = Date.now()): string {
  const diff = now - epochMs
  if (!Number.isFinite(diff)) return ''
  if (diff < 60_000) return 'just now'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)}m ago`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)}h ago`
  if (diff < 604_800_000) return `${Math.floor(diff / 86_400_000)}d ago`
  try {
    return new Date(epochMs).toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
    })
  } catch {
    return ''
  }
}

/** Bytes -> "1.4 MB". */
export function formatBytes(bytes: number): string {
  if (!isNum(bytes) || bytes < 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB']
  let value = bytes / 1024
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit += 1
  }
  return `${value.toFixed(1)} ${units[unit]}`
}

/** snake_case / kebab-case -> "Title Case". */
export function humanize(key: string): string {
  return key
    .replace(/[_-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

/** Truncate on a word boundary where possible. */
export function truncate(text: string, max: number): string {
  if (text.length <= max) return text
  const cut = text.slice(0, max)
  const lastSpace = cut.lastIndexOf(' ')
  return `${(lastSpace > max * 0.6 ? cut.slice(0, lastSpace) : cut).trimEnd()}…`
}

/** Stable, readable JSON for the developer panel. */
export function prettyJson(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}
