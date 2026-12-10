/**
 * ScoreCard.tsx — one 0..1 metric with a proportional bar.
 */

import type { MetricTone, ScoreMetric } from '@/utils/metrics'
import { clamp01 } from '@/utils/format'
import './Metrics.css'

export function ScoreCard({ metric }: { metric: ScoreMetric }) {
  const hasValue = typeof metric.value === 'number' && Number.isFinite(metric.value)
  const fraction = hasValue ? clamp01(metric.value as number) : 0

  return (
    <div
      className="score-card"
      // The title carries provenance so any number can be traced back
      // to the exact backend field that produced it.
      title={`${metric.hint}\n\nSource: ${metric.source}`}
    >
      <div className="score-card__label">{metric.label}</div>

      <div className={`score-card__value score-card__value--${metric.tone}`}>
        {metric.display}
      </div>

      <div
        className="score-card__track"
        role="meter"
        aria-label={metric.label}
        aria-valuenow={hasValue ? Math.round(fraction * 100) : undefined}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuetext={metric.display}
      >
        <div
          className={`score-card__fill score-card__fill--${metric.tone}`}
          style={{ width: `${fraction * 100}%` }}
        />
      </div>
    </div>
  )
}

interface LabelChipProps {
  label: string
  value: string | undefined
  tone: MetricTone
  hint: string
  source: string
}

export function LabelChip({ label, value, tone, hint, source }: LabelChipProps) {
  return (
    <div className="label-chip" title={`${hint}\n\nSource: ${source}`}>
      <span className="label-chip__key">{label}</span>
      <span className={`label-chip__value label-chip__value--${tone}`}>
        {value ? value.replace(/_/g, ' ') : '—'}
      </span>
    </div>
  )
}
