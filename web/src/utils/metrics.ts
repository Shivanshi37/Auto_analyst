/**
 * metrics.ts
 *
 * The single translation point between the raw `pipeline_result` and
 * everything the UI renders.
 *
 * Design rule: this module NEVER invents a value. When the backend does
 * not return a field, the corresponding property is `undefined` and the
 * UI renders a placeholder. There are no defaults that could be mistaken
 * for a real measurement.
 *
 * Field provenance is documented per-metric below.
 */

import type {
  ConfidenceLevel,
  HallucinationSeverity,
  PipelineResult,
  ReliabilityGrade,
  TrustLevel,
} from '@/types/api'

// ===================================================================
// Answer text
// ===================================================================

/**
 * Extract the user-facing answer.
 *
 * Success: pipeline_result.final_decision.generated_response
 * Failure: pipeline_result.message / last_error
 */
export function extractAnswer(result: PipelineResult | undefined): string {
  if (!result) return ''

  const answer = result.final_decision?.generated_response
  if (typeof answer === 'string' && answer.trim()) return answer

  if (result.status === 'failed') {
    const parts: string[] = []
    if (result.message) parts.push(result.message)
    if (result.last_error) parts.push(`\n\n**Last error:** \`${result.last_error}\``)
    if (typeof result.retry_count === 'number') {
      parts.push(`\n\n_Retries attempted: ${result.retry_count}_`)
    }
    return parts.join('') || 'The pipeline failed without returning a message.'
  }

  return ''
}

// ===================================================================
// Headline metric set
// ===================================================================

export type MetricTone = 'good' | 'warn' | 'bad' | 'neutral'

export interface ScoreMetric {
  key: string
  label: string
  /** Normalised 0..1 value, or undefined when unavailable. */
  value: number | null | undefined
  /** Pre-formatted display string. */
  display: string
  tone: MetricTone
  hint: string
  /** Where the number came from, shown in the Developer panel. */
  source: string
}

export interface LabelMetric {
  key: string
  label: string
  value: string | undefined
  tone: MetricTone
  hint: string
  source: string
}

export interface ResponseMetrics {
  scores: ScoreMetric[]
  labels: LabelMetric[]
  recommendation: string | undefined
  explainability: string | undefined
  trustSummary: string | undefined
  calibrationWarnings: string[]
  executionTimeSeconds: number | undefined
  gatewayTimeSeconds: number | undefined
  retryCount: number | undefined
  reliabilityGrade: ReliabilityGrade | undefined
  pipelineStatus: string | undefined
  pipelineHealth: string | undefined
  approved: boolean | undefined
}

/**
 * Build the complete metric view-model.
 *
 * `gatewayTimeSeconds` comes from the gateway envelope
 * (AnalyzeResponse.processing_time_seconds) and is passed in
 * separately because it lives outside pipeline_result.
 */
export function buildResponseMetrics(
  result: PipelineResult | undefined,
  gatewayTimeSeconds?: number,
): ResponseMetrics {
  const decision = result?.final_decision
  const breakdown = decision?.decision_breakdown
  const confidence = result?.confidence_result
  const metrics = result?.metrics_result
  const sources = decision?.source_summary

  // --- 0..1 scores -------------------------------------------------
  const quality = breakdown?.quality_score
  const verification =
    breakdown?.verification_score ?? metrics?.verification_score
  const confidenceScore =
    confidence?.confidence_score ??
    decision?.confidence_score ??
    metrics?.confidence_score
  const agreement = sources?.agreement_score
  const conflict = sources?.conflict_score
  const hallucinationRatio = breakdown?.hallucination_ratio

  const scores: ScoreMetric[] = [
    {
      key: 'quality',
      label: 'Quality',
      value: quality,
      display: fmtPercent(quality),
      tone: toneForScore(quality),
      hint: 'Critic-derived answer quality (fluency, structure, coverage).',
      source: 'final_decision.decision_breakdown.quality_score',
    },
    {
      key: 'verification',
      label: 'Verification',
      value: verification,
      display: fmtPercent(verification),
      tone: toneForScore(verification),
      hint: 'Share of claims verifiable against the retrieved context.',
      source: 'final_decision.decision_breakdown.verification_score',
    },
    {
      key: 'confidence',
      label: 'Confidence',
      value: confidenceScore,
      display: fmtPercent(confidenceScore),
      tone: toneForScore(confidenceScore),
      hint: 'Weighted trust score from the confidence calibration engine.',
      source: 'confidence_result.confidence_score',
    },
    {
      key: 'agreement',
      label: 'Agreement',
      value: agreement,
      display: fmtPercent(agreement),
      tone: toneForScore(agreement),
      hint: 'How strongly the retrieved sources corroborate each other.',
      source: 'final_decision.source_summary.agreement_score',
    },
    {
      key: 'conflict',
      label: 'Conflict',
      value: conflict,
      display: fmtPercent(conflict),
      // Conflict is inverted: a high value is bad.
      tone: toneForInverseScore(conflict),
      hint: 'Degree of contradiction detected between sources. Lower is better.',
      source: 'final_decision.source_summary.conflict_score',
    },
    {
      key: 'hallucination_ratio',
      label: 'Hallucination Ratio',
      value: hallucinationRatio,
      display: fmtPercent(hallucinationRatio),
      tone: toneForInverseScore(hallucinationRatio),
      hint: 'Proportion of claims that could not be grounded. Lower is better.',
      source: 'final_decision.decision_breakdown.hallucination_ratio',
    },
  ]

  // --- categorical labels -----------------------------------------
  const hallucinationRisk =
    decision?.hallucination_summary?.severity ?? metrics?.hallucination_risk
  const trustLevel = decision?.trust_level
  const confidenceLevel = confidence?.confidence_level
  const health = metrics?.pipeline_health

  const labels: LabelMetric[] = [
    {
      key: 'trust_level',
      label: 'Trust Level',
      value: trustLevel,
      tone: toneForTrust(trustLevel),
      hint: 'Overall trust classification from the decision engine.',
      source: 'final_decision.trust_level',
    },
    {
      key: 'hallucination_risk',
      label: 'Hallucination Risk',
      value: hallucinationRisk,
      tone: toneForSeverity(hallucinationRisk),
      hint: 'Severity band reported by the hallucination detector.',
      source: 'final_decision.hallucination_summary.severity',
    },
    {
      key: 'confidence_level',
      label: 'Confidence Level',
      value: confidenceLevel,
      tone: toneForConfidenceLevel(confidenceLevel),
      hint: 'Banded confidence label.',
      source: 'confidence_result.confidence_level',
    },
    {
      key: 'pipeline_health',
      label: 'Pipeline Status',
      value: health ?? result?.status,
      tone: toneForHealth(health ?? result?.status),
      hint: 'Health classification for this pipeline execution.',
      source: 'metrics_result.pipeline_health',
    },
  ]

  return {
    scores,
    labels,
    recommendation: decision?.recommendation,
    explainability: decision?.explainability_summary,
    trustSummary: confidence?.trust_summary,
    calibrationWarnings: confidence?.calibration_analysis?.warnings ?? [],
    executionTimeSeconds: metrics?.execution_time_seconds,
    gatewayTimeSeconds,
    retryCount: metrics?.retry_count,
    reliabilityGrade: confidence?.reliability_grade,
    pipelineStatus: result?.status,
    pipelineHealth: health,
    approved: decision?.approved,
  }
}

// ===================================================================
// Claim buckets
// ===================================================================

export interface ClaimBuckets {
  verified: string[]
  partial: string[]
  unverified: string[]
  total: number
}

export function extractClaims(result: PipelineResult | undefined): ClaimBuckets {
  const summary = result?.final_decision?.verification_summary
  const verified = summary?.verified_claims ?? []
  const partial = summary?.partially_verified_claims ?? []
  const unverified = summary?.unverified_claims ?? []
  return {
    verified,
    partial,
    unverified,
    total: verified.length + partial.length + unverified.length,
  }
}

// ===================================================================
// Tone helpers
// ===================================================================

function fmtPercent(value: number | null | undefined): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—'
  return `${Math.round(Math.min(1, Math.max(0, value)) * 100)}%`
}

/** Higher is better. */
export function toneForScore(value: number | null | undefined): MetricTone {
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'neutral'
  if (value >= 0.85) return 'good'
  if (value >= 0.6) return 'warn'
  return 'bad'
}

/** Lower is better (conflict, hallucination ratio). */
export function toneForInverseScore(value: number | null | undefined): MetricTone {
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'neutral'
  if (value <= 0.2) return 'good'
  if (value <= 0.5) return 'warn'
  return 'bad'
}

function toneForTrust(value: TrustLevel | undefined): MetricTone {
  if (value === 'high_trust') return 'good'
  if (value === 'moderate_trust') return 'warn'
  if (value === 'low_trust') return 'bad'
  return 'neutral'
}

function toneForSeverity(value: HallucinationSeverity | undefined): MetricTone {
  if (value === 'low') return 'good'
  if (value === 'medium') return 'warn'
  if (value === 'high') return 'bad'
  return 'neutral'
}

function toneForConfidenceLevel(value: ConfidenceLevel | undefined): MetricTone {
  if (value === 'high') return 'good'
  if (value === 'medium') return 'warn'
  if (value === 'low' || value === 'very_low') return 'bad'
  return 'neutral'
}

function toneForHealth(value: string | undefined): MetricTone {
  if (value === 'healthy' || value === 'success') return 'good'
  if (value === 'warning') return 'warn'
  if (value === 'critical' || value === 'failed') return 'bad'
  return 'neutral'
}
