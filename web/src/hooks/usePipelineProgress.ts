/**
 * usePipelineProgress.ts
 *
 * Drives the pipeline visualisation.
 *
 * HONESTY NOTE — the backend emits no incremental progress. /analyze is
 * a single request/response; step timings and the execution trace only
 * arrive once the whole pipeline has finished.
 *
 * This hook therefore runs in two clearly separated phases:
 *
 *   1. IN FLIGHT — stages advance on an estimated schedule so the user
 *      can see that work is happening. These are projections, and the
 *      UI labels the panel "estimated" while `isLive` is true.
 *
 *   2. SETTLED — once the response lands, the estimate is discarded and
 *      replaced wholesale by `resolveStagesFromResult`, which reads the
 *      real `execution_trace` and real `step_timings`. Anything the
 *      backend never reported shows as skipped or failed, not done.
 *
 * The estimate is never persisted and never shown alongside a completed
 * message.
 */

import { useEffect, useMemo, useRef, useState } from 'react'
import type { PipelineResult } from '@/types/api'
import type { PipelineStageState } from '@/types/chat'
import {
  PIPELINE_STAGES,
  buildIdleStages,
  resolveStagesFromResult,
} from '@/utils/pipeline'

/**
 * Relative weights for the projected schedule, derived from where time
 * actually goes: retrieval (embedding + vector search) and generation
 * (the LLM call) dominate; the analytic stages are comparatively cheap.
 *
 * These weights only affect animation pacing, never reported numbers.
 */
const STAGE_WEIGHTS: Record<string, number> = {
  input_guard: 0.02,
  planner: 0.08,
  retriever: 0.18,
  generator: 0.34,
  critic: 0.12,
  verification: 0.1,
  hallucination: 0.06,
  triangulation: 0.05,
  decision: 0.05,
  completed: 0,
}

/** Rough end-to-end wall clock for a balanced-mode run. */
const ESTIMATED_TOTAL_MS = 14_000

interface UsePipelineProgressOptions {
  /** True while the request is in flight. */
  isLive: boolean
  /** Present once the response has arrived. */
  result?: PipelineResult | undefined
}

export function usePipelineProgress({
  isLive,
  result,
}: UsePipelineProgressOptions) {
  const [projected, setProjected] = useState<PipelineStageState[]>(buildIdleStages)
  const timersRef = useRef<number[]>([])

  // Phase 1 — projected advance while the request is in flight.
  useEffect(() => {
    const clearTimers = () => {
      timersRef.current.forEach((id) => window.clearTimeout(id))
      timersRef.current = []
    }

    if (!isLive) {
      clearTimers()
      return
    }

    setProjected(buildIdleStages())

    let elapsed = 0
    // The terminal "Completed" marker is only set by the real response.
    const advanceable = PIPELINE_STAGES.filter((s) => !s.terminal)

    advanceable.forEach((stage, index) => {
      const weight = STAGE_WEIGHTS[stage.key] ?? 0.1
      const startAt = elapsed
      elapsed += weight * ESTIMATED_TOTAL_MS

      const enterId = window.setTimeout(() => {
        setProjected((current) =>
          current.map((s, i) => {
            if (i < index) return { ...s, status: 'done' }
            if (i === index) return { ...s, status: 'active' }
            return s
          }),
        )
      }, startAt)

      timersRef.current.push(enterId)
    })

    // If the pipeline runs longer than the estimate (retries, a slow
    // provider), hold on the last analytic stage rather than falsely
    // reporting completion.
    return clearTimers
  }, [isLive])

  // Phase 2 — authoritative state from the response.
  const settled = useMemo(
    () => (result ? resolveStagesFromResult(result) : null),
    [result],
  )

  const stages: PipelineStageState[] = settled ?? (isLive ? projected : buildIdleStages())

  const doneCount = stages.filter((s) => s.status === 'done').length
  const progress = doneCount / stages.length

  return {
    stages,
    progress,
    /** True while values are projections rather than measurements. */
    isEstimated: isLive && !settled,
  }
}
