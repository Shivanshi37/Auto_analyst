/**
 * pipeline.ts
 *
 * Canonical pipeline stage definitions.
 *
 * Each stage is bound to REAL backend identifiers so the visualisation
 * can be reconciled against the response rather than merely animated:
 *
 *   traceKey   -> a token pushed into `execution_trace`
 *                 (app/layer6_orchestrator/orchestrator.py)
 *   timingKeys -> keys of `metrics_result.step_timings`
 *                 (MetricsCollector.start_step / stop_step)
 *
 * A stage may aggregate several timing keys where the orchestrator
 * splits work more finely than the user-facing diagram does; the
 * durations are then summed. The Developer panel still lists every
 * raw timing key individually, unaggregated.
 */

import type { PipelineResult } from '@/types/api'
import type { PipelineStageState, StageStatus } from '@/types/chat'

export interface StageDefinition {
  key: string
  label: string
  description: string
  /** Token appended to execution_trace when this stage completes. */
  traceKey: string | null
  /** step_timings keys rolled into this stage. */
  timingKeys: string[]
  /**
   * Executed in the gateway before the orchestrator, so it produces no
   * trace token and no timing entry.
   */
  preOrchestrator?: boolean
  /** Terminal marker rather than a real unit of work. */
  terminal?: boolean
}

/**
 * Ordered exactly as the product spec requires. The orchestrator also
 * runs context_builder, quality_scoring, verification_strategy and
 * confidence_calculation; those are folded into the neighbouring stage
 * they belong to and remain individually visible in the Developer panel.
 */
export const PIPELINE_STAGES: StageDefinition[] = [
  {
    key: 'input_guard',
    label: 'Input Guard',
    description: 'Query validation and prompt-injection screening',
    // InputValidator + SecurityGuard run in edge/gateway.py, before
    // Orchestrator.execute is called, so nothing is traced for them.
    traceKey: null,
    timingKeys: [],
    preOrchestrator: true,
  },
  {
    key: 'planner',
    label: 'Planner',
    description: 'Chooses passage search or whole-document retrieval',
    traceKey: 'planning_completed',
    timingKeys: ['planning'],
  },
  {
    key: 'retriever',
    label: 'Retriever',
    description: 'Vector search over ChromaDB, then context assembly',
    traceKey: 'retrieval_completed',
    timingKeys: ['retrieval', 'context_builder'],
  },
  {
    key: 'generator',
    label: 'Generator',
    description: 'Grounded answer synthesis from retrieved context',
    traceKey: 'generation_completed',
    timingKeys: ['generation'],
  },
  {
    key: 'critic',
    label: 'Critic',
    description: 'Self-critique and quality scoring',
    traceKey: 'critic_completed',
    timingKeys: ['critic', 'quality_scoring'],
  },
  {
    key: 'verification',
    label: 'Verification',
    description: 'Claim-level verification against the retrieved context',
    traceKey: 'verification_completed',
    timingKeys: ['verification'],
  },
  {
    key: 'hallucination',
    label: 'Hallucination Detection',
    description: 'Unsupported-claim and risky-pattern analysis',
    traceKey: 'hallucination_checked',
    timingKeys: ['hallucination_detection'],
  },
  {
    key: 'triangulation',
    label: 'Triangulation',
    description: 'Cross-source agreement and conflict scoring',
    traceKey: 'triangulation_completed',
    timingKeys: ['triangulation'],
  },
  {
    key: 'decision',
    label: 'Decision Engine',
    description: 'Strategy gate, confidence calibration, final decision',
    traceKey: 'decision_completed',
    timingKeys: [
      'verification_strategy',
      'confidence_calculation',
      'decision_making',
    ],
  },
  {
    key: 'completed',
    label: 'Completed',
    description: 'Response released to the client',
    traceKey: null,
    timingKeys: [],
    terminal: true,
  },
]

/** Trace tokens the orchestrator emits that are not a stage's primary key. */
const SECONDARY_TRACE_KEYS = new Set([
  'context_built',
  'quality_scored',
  'strategy_completed',
  'confidence_calculated',
  // Emitted instead of the verification stages when the answer is an
  // honest "not in the documents"; those stages then show as skipped.
  'no_answer_returned',
])

/** Every trace token the backend can emit, for the Developer panel. */
export const ALL_TRACE_KEYS: string[] = [
  ...PIPELINE_STAGES.map((s) => s.traceKey).filter(
    (k): k is string => k !== null,
  ),
  ...SECONDARY_TRACE_KEYS,
]

/** Idle state used before a request starts. */
export function buildIdleStages(): PipelineStageState[] {
  return PIPELINE_STAGES.map((stage) => ({
    key: stage.key,
    label: stage.label,
    status: 'idle' as StageStatus,
  }))
}

/**
 * Reconcile stage state against a completed response.
 *
 * This is the authoritative view: a stage is `done` only when the
 * backend actually reported its trace token. Stages with no token that
 * the pipeline nonetheless passed through (Input Guard, Completed) are
 * derived from the overall status.
 */
export function resolveStagesFromResult(
  result: PipelineResult | undefined,
): PipelineStageState[] {
  const trace = new Set(result?.execution_trace ?? [])
  const timings = result?.metrics_result?.step_timings ?? {}
  const succeeded = result?.status === 'success'

  return PIPELINE_STAGES.map((stage) => {
    const duration = sumDurations(timings, stage.timingKeys)

    let status: StageStatus
    if (stage.preOrchestrator) {
      // Reaching the orchestrator at all means validation and the
      // security scan both passed in the gateway.
      status = result ? 'done' : 'idle'
    } else if (stage.terminal) {
      status = succeeded ? 'done' : 'failed'
    } else if (stage.traceKey && trace.has(stage.traceKey)) {
      status = 'done'
    } else if (result) {
      // The pipeline returned but never reached this stage.
      status = succeeded ? 'skipped' : 'failed'
    } else {
      status = 'idle'
    }

    const state: PipelineStageState = {
      key: stage.key,
      label: stage.label,
      status,
    }
    if (duration !== undefined) state.durationSeconds = duration
    return state
  })
}

function sumDurations(
  timings: Record<string, { duration_seconds?: number }>,
  keys: string[],
): number | undefined {
  let total = 0
  let found = false
  for (const key of keys) {
    const value = timings[key]?.duration_seconds
    if (typeof value === 'number' && Number.isFinite(value)) {
      total += value
      found = true
    }
  }
  return found ? Number(total.toFixed(3)) : undefined
}
