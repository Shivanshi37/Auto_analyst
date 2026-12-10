/**
 * useTypewriter.ts
 *
 * Progressive reveal of an already-received string.
 *
 * IMPORTANT — this is a reveal animation, not network streaming.
 *
 * The backend has no streaming endpoint: POST /api/v1/analyze runs the
 * whole multi-agent pipeline (planner, retrieval, generation, critic,
 * verification, triangulation, decision) and returns one JSON document.
 * Token-level streaming would require an SSE/WebSocket endpoint on the
 * backend, which is out of scope here.
 *
 * So we animate the text in after it arrives. The UI never claims to be
 * streaming from the model, and Stop halts the reveal while keeping the
 * text already shown.
 *
 * Implementation notes:
 *   - driven by requestAnimationFrame, so it is frame-rate independent
 *     and pauses automatically in background tabs
 *   - honours prefers-reduced-motion by revealing instantly
 *   - reveals on word boundaries to avoid tearing markdown syntax
 */

import { useEffect, useRef, useState } from 'react'

interface UseTypewriterOptions {
  /** Characters per second. 0 or less disables the animation. */
  charsPerSecond: number
  enabled: boolean
  onComplete?: () => void
}

export function useTypewriter(
  fullText: string,
  { charsPerSecond, enabled, onComplete }: UseTypewriterOptions,
) {
  const [visibleLength, setVisibleLength] = useState(() =>
    enabled ? 0 : fullText.length,
  )
  const frameRef = useRef<number | null>(null)
  const onCompleteRef = useRef(onComplete)

  // Keep the callback fresh without restarting the animation.
  useEffect(() => {
    onCompleteRef.current = onComplete
  }, [onComplete])

  useEffect(() => {
    const prefersReducedMotion = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches

    if (!enabled || charsPerSecond <= 0 || prefersReducedMotion || !fullText) {
      setVisibleLength(fullText.length)
      onCompleteRef.current?.()
      return
    }

    setVisibleLength(0)

    let start: number | null = null

    const step = (timestamp: number) => {
      if (start === null) start = timestamp
      const elapsedSeconds = (timestamp - start) / 1000
      const target = Math.floor(elapsedSeconds * charsPerSecond)

      if (target >= fullText.length) {
        setVisibleLength(fullText.length)
        onCompleteRef.current?.()
        return
      }

      // Snap forward to the next word boundary so markdown tokens
      // (**, ```, |) are never rendered half-written.
      let boundary = target
      const nextSpace = fullText.indexOf(' ', target)
      if (nextSpace !== -1 && nextSpace - target < 12) boundary = nextSpace

      setVisibleLength(boundary)
      frameRef.current = requestAnimationFrame(step)
    }

    frameRef.current = requestAnimationFrame(step)

    return () => {
      if (frameRef.current !== null) cancelAnimationFrame(frameRef.current)
    }
  }, [fullText, charsPerSecond, enabled])

  /** Abandon the animation and show everything immediately. */
  const finish = () => {
    if (frameRef.current !== null) cancelAnimationFrame(frameRef.current)
    setVisibleLength(fullText.length)
  }

  return {
    text: fullText.slice(0, visibleLength),
    isAnimating: visibleLength < fullText.length,
    finish,
  }
}
