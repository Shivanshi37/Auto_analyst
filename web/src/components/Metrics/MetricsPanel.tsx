/**
 * MetricsPanel.tsx
 *
 * The verification / decision report shown beneath an assistant answer.
 *
 * Every value here is read from the response. Where the backend omitted
 * a field, an em-dash is shown; nothing is defaulted or invented.
 */

import { useMemo } from 'react'
import type { PipelineResult } from '@/types/api'
import { buildResponseMetrics, extractClaims } from '@/utils/metrics'
import { formatDuration } from '@/utils/format'
import { Badge } from '@/components/common/Controls'
import {
  AlertIcon,
  ChartIcon,
  CheckCircleIcon,
  ClockIcon,
  InfoIcon,
  ShieldIcon,
  XCircleIcon,
} from '@/components/common/Icons'
import { LabelChip, ScoreCard } from './ScoreCard'
import { ClaimsPanel } from './ClaimsPanel'
import './Metrics.css'

interface MetricsPanelProps {
  pipeline: PipelineResult
  /** Gateway wall-clock, from AnalyzeResponse.processing_time_seconds. */
  gatewayTimeSeconds?: number
}

export function MetricsPanel({
  pipeline,
  gatewayTimeSeconds,
}: MetricsPanelProps) {
  const metrics = useMemo(
    () => buildResponseMetrics(pipeline, gatewayTimeSeconds),
    [pipeline, gatewayTimeSeconds],
  )

  const claims = useMemo(() => extractClaims(pipeline), [pipeline])

  const approved = metrics.approved

  return (
    <section className="metrics" aria-label="Verification and decision metrics">
      <header className="metrics__header">
        <span className="metrics__title">
          <ChartIcon size={15} />
          Verification report
        </span>

        <span className="metrics__spacer" />

        {pipeline?.final_decision?.final_status === 'no_answer' && (
          <Badge
            tone="neutral"
            title="The documents do not cover this question, so nothing was scored"
          >
            No answer found
          </Badge>
        )}

        {approved !== undefined && (
          <Badge tone={approved ? 'good' : 'bad'}>
            {approved ? (
              <>
                <CheckCircleIcon size={11} /> Approved
              </>
            ) : (
              <>
                <XCircleIcon size={11} /> Not approved
              </>
            )}
          </Badge>
        )}

        {metrics.reliabilityGrade && (
          <Badge
            tone={
              ['A', 'B'].includes(metrics.reliabilityGrade)
                ? 'good'
                : metrics.reliabilityGrade === 'C'
                  ? 'warn'
                  : 'bad'
            }
            title="Reliability grade from confidence_result.reliability_grade"
          >
            Grade {metrics.reliabilityGrade}
          </Badge>
        )}
      </header>

      <div className="metrics__body">
        <div className="metrics__grid">
          {metrics.scores.map((metric) => (
            <ScoreCard key={metric.key} metric={metric} />
          ))}
        </div>

        <div className="metrics__labels">
          {metrics.labels.map((label) => (
            <LabelChip
              key={label.key}
              label={label.label}
              value={label.value}
              tone={label.tone}
              hint={label.hint}
              source={label.source}
            />
          ))}
        </div>

        {metrics.recommendation && (
          <div className="metrics__block metrics__block--recommendation">
            <h4 className="metrics__block-title">
              <ShieldIcon size={12} />
              Recommendation
            </h4>
            <p className="metrics__block-text">{metrics.recommendation}</p>
          </div>
        )}

        {metrics.explainability && (
          <div className="metrics__block">
            <h4 className="metrics__block-title">
              <InfoIcon size={12} />
              Explainability summary
            </h4>
            <p className="metrics__block-text">{metrics.explainability}</p>
          </div>
        )}

        {metrics.trustSummary && (
          <div className="metrics__block">
            <h4 className="metrics__block-title">
              <ShieldIcon size={12} />
              Trust summary
            </h4>
            <p className="metrics__block-text">{metrics.trustSummary}</p>
          </div>
        )}

        {metrics.calibrationWarnings.length > 0 && (
          <div className="metrics__block metrics__block--warning">
            <h4 className="metrics__block-title">
              <AlertIcon size={12} />
              Calibration warnings
            </h4>
            <ul className="metrics__block-text">
              {metrics.calibrationWarnings.map((warning, index) => (
                <li key={index}>• {warning}</li>
              ))}
            </ul>
          </div>
        )}

        <ClaimsPanel claims={claims} />
      </div>

      <footer className="metrics__footer">
        <span className="metrics__stat">
          <ClockIcon size={13} />
          <span className="metrics__stat-label">Pipeline</span>
          <span className="metrics__stat-value">
            {formatDuration(metrics.executionTimeSeconds)}
          </span>
        </span>

        {metrics.gatewayTimeSeconds !== undefined && (
          <span
            className="metrics__stat"
            title="Total gateway time, including validation and logging"
          >
            <span className="metrics__stat-label">Gateway</span>
            <span className="metrics__stat-value">
              {formatDuration(metrics.gatewayTimeSeconds)}
            </span>
          </span>
        )}

        {metrics.retryCount !== undefined && (
          <span
            className="metrics__stat"
            title="Times the orchestrator re-ran the pipeline before accepting the answer"
          >
            <span className="metrics__stat-label">Retries</span>
            <span className="metrics__stat-value">{metrics.retryCount}</span>
          </span>
        )}

        {pipeline.query_id && (
          <span className="metrics__stat" title="pipeline_result.query_id">
            <span className="metrics__stat-label">Query</span>
            <span
              className="metrics__stat-value"
              style={{ fontFamily: 'var(--font-mono)', fontSize: '11px' }}
            >
              {pipeline.query_id.slice(0, 8)}
            </span>
          </span>
        )}
      </footer>
    </section>
  )
}
