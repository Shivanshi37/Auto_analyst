/**
 * useAutoScroll.ts
 *
 * Keeps a scroll container pinned to the bottom while new content
 * arrives, but yields control the moment the user scrolls up — the
 * behaviour users expect from a chat transcript.
 */

import { useCallback, useEffect, useRef, useState } from 'react'

/** How close to the bottom still counts as "at the bottom". */
const BOTTOM_THRESHOLD_PX = 80

export function useAutoScroll<T extends HTMLElement>(
  dependencies: unknown[],
) {
  const containerRef = useRef<T | null>(null)
  const [isPinned, setIsPinned] = useState(true)
  const [showJumpButton, setShowJumpButton] = useState(false)

  const scrollToBottom = useCallback((behavior: ScrollBehavior = 'smooth') => {
    const element = containerRef.current
    if (!element) return
    element.scrollTo({ top: element.scrollHeight, behavior })
    setIsPinned(true)
    setShowJumpButton(false)
  }, [])

  // Track whether the user has scrolled away from the bottom.
  useEffect(() => {
    const element = containerRef.current
    if (!element) return

    const onScroll = () => {
      const distanceFromBottom =
        element.scrollHeight - element.scrollTop - element.clientHeight
      const atBottom = distanceFromBottom <= BOTTOM_THRESHOLD_PX
      setIsPinned(atBottom)
      // Only offer the jump affordance once there is real content below.
      setShowJumpButton(!atBottom && distanceFromBottom > 200)
    }

    element.addEventListener('scroll', onScroll, { passive: true })
    onScroll()
    return () => element.removeEventListener('scroll', onScroll)
  }, [])

  // Follow new content only while pinned.
  useEffect(() => {
    if (!isPinned) return
    const element = containerRef.current
    if (!element) return
    element.scrollTop = element.scrollHeight
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, dependencies)

  return { containerRef, isPinned, showJumpButton, scrollToBottom }
}
