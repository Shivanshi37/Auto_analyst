/**
 * PipelineView.tsx
 *
 * Renders the multi-agent pipeline stages.
 *
 * The panel distinguishes two modes and says which one it is in:
 *
 *   estimated — the request is in flight. The backend sends no
 *               incremental progress, so stage advance is a projection.
 *   measured  — the response arrived. Stage state comes from the real
 *               `execution_trace`, and durations from the real
 *               `step_timings`.
 */

import type { PipelineStageState } from '@/types/chat'
import { CheckIcon, CloseIcon, InfoIcon, LayersIcon } from '@/components/common/Icons'
import { formatDuration } from '@/utils/format'
import { cn } from '@/utils/cn'
import './Pipeline.css'

interface PipelineViewProps {
  stages: PipelineStageState[]
  progress: number
  /** True while values are projections rather than measurements. */
  isEstimated: boolean
  compact?: boolean
}

export function PipelineView({
  stages,
  progress,
  isEstimated,
  compact = false,
}: PipelineViewProps) {
  const doneCount = stages.filter((s) => s.status === 'done').length
  const hasFailure = stages.some((s) => s.status === 'failed')

  const totalMeasured = stages.reduce(
    (sum, stage) => sum + (stage.durationSeconds ?? 0),
    0,
  )

  return (
    <section
      className={cn('pipeline', compact && 'pipeline--compact')}
      aria-label="Multi-agent pipeline progress"
    >
      <header className="pipeline__header">
        <span className="pipeline__title">
          <LayersIcon size={15} />
          Pipeline
        </span>

        <span className="pipeline__spacer" />

        <span className="pipeline__summary">
          {doneCount}/{stages.length} stages
          {totalMeasured > 0 && ` · ${formatDuration(totalMeasured)}`}
        </span>
      </header>

      <div
        className="pipeline__rail"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(progress * 100)}
        aria-label="Pipeline completion"
      >
        <div
          className={cn(
            'pipeline__rail-fill',
            isEstimated && 'pipeline__rail-fill--live',
          )}
          style={{ width: `${Math.round(progress * 100)}%` }}
        />
      </div>

      <ol className="pipeline__stages">
        {stages.map((stage) => (
          <li key={stage.key} className={cn('stage', `stage--${stage.status}`)}>
            <span className="stage__marker">
              {stage.status === 'done' && <CheckIcon size={11} strokeWidth={3} />}
              {stage.status === 'failed' && <CloseIcon size={11} strokeWidth={3} />}
              {(stage.status === 'active' ||
                stage.status === 'idle' ||
                stage.status === 'skipped') && <span className="stage__dot" />}
            </span>

            <span className="stage__label">{stage.label}</span>

            <span className="stage__timing">
              {stage.durationSeconds !== undefined
                ? formatDuration(stage.durationSeconds)
                : stage.status === 'active'
                  ? 'running…'
                  : stage.status === 'skipped'
                    ? 'not reached'
                    : ''}
            </span>
          </li>
        ))}
      </ol>

      <p className="pipeline__note">
        <span className="pipeline__note-icon">
          <InfoIcon size={12} />
        </span>
        <span>
          {isEstimated ? (
            <>
              <strong>Estimated.</strong> The backend returns one response at
              the end of the run, so stage progress is projected until it
              lands. Timings shown afterwards are measured.
            </>
          ) : hasFailure ? (
            <>
              Measured from <code>execution_trace</code>. Stages after the
              failure point were never reached.
            </>
          ) : (
            <>
              Measured from <code>execution_trace</code> and{' '}
              <code>metrics_result.step_timings</code>.
            </>
          )}
        </span>
      </p>
    </section>
  )
}
