/**
 * useMediaQuery.ts
 *
 * Subscribes to a CSS media query. Used to collapse the sidebar into a
 * drawer on narrow viewports.
 */

import { useEffect, useState } from 'react'

export function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(() => {
    if (typeof window === 'undefined') return false
    return window.matchMedia(query).matches
  })

  useEffect(() => {
    const media = window.matchMedia(query)
    const onChange = (event: MediaQueryListEvent) => setMatches(event.matches)
    setMatches(media.matches)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [query])

  return matches
}

/** Matches the $breakpoint-md used in the stylesheets. */
export const useIsMobile = () => useMediaQuery('(max-width: 900px)')
