/**
 * useCopy.ts
 *
 * Clipboard copy with a transient "copied" state.
 *
 * navigator.clipboard is unavailable on insecure origins (plain http on
 * a LAN IP is a common local-dev case), so a textarea fallback is kept.
 */

import { useCallback, useEffect, useRef, useState } from 'react'

export function useCopy(resetAfterMs = 2000) {
  const [copied, setCopied] = useState(false)
  const timeoutRef = useRef<number | null>(null)

  useEffect(
    () => () => {
      if (timeoutRef.current !== null) window.clearTimeout(timeoutRef.current)
    },
    [],
  )

  const copy = useCallback(
    async (text: string): Promise<boolean> => {
      let ok = false

      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text)
          ok = true
        } else {
          const textarea = document.createElement('textarea')
          textarea.value = text
          textarea.setAttribute('readonly', '')
          textarea.style.position = 'fixed'
          textarea.style.opacity = '0'
          document.body.appendChild(textarea)
          textarea.select()
          ok = document.execCommand('copy')
          document.body.removeChild(textarea)
        }
      } catch {
        ok = false
      }

      if (ok) {
        setCopied(true)
        if (timeoutRef.current !== null) window.clearTimeout(timeoutRef.current)
        timeoutRef.current = window.setTimeout(() => setCopied(false), resetAfterMs)
      }

      return ok
    },
    [resetAfterMs],
  )

  return { copied, copy }
}
