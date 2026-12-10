/**
 * api.ts
 *
 * TypeScript mirror of the backend contract.
 *
 * These types are transcribed directly from the Python source and
 * must not drift from it. Reference points:
 *
 *   edge/gateway.py                          -> AnalyzeRequest / AnalyzeResponse
 *   app/layer6_orchestrator/orchestrator.py  -> pipeline_result
 *   app/layer7_decision/decision_maker.py    -> final_decision
 *   app/layer7_decision/confidence_calculator.py -> confidence_result
 *   app/layer8_observability/metrics.py      -> metrics_result
 *
 * Every field is marked optional where the backend can legitimately
 * omit it (e.g. the `failed` branch of the orchestrator returns a
 * completely different shape). The UI never assumes presence.
 */

// ===================================================================
// Request
// ===================================================================

/** edge/gateway.py -> class ChatMessage */
export interface ApiChatMessage {
  role: 'user' | 'assistant' | 'system'
  content: string
}

/**
 * Verification modes.
 *
 * This is the union understood by VerificationStrategy.MODES
 * (layer5_verification/verification_strategy.py:60). Note that
 * InputValidator.ALLOWED_MODES currently permits only a SUBSET of these
 * — see src/config/verificationModes.ts, which is the authority on
 * which values are actually sendable.
 */
export type VerificationMode =
  | 'soft'
  | 'balanced'
  | 'hard'
  | 'strict'
  | 'permissive'

/** edge/gateway.py -> class AnalyzeRequest */
export interface AnalyzeRequest {
  /** min_length=3, max_length=1000 (enforced by pydantic) */
  query: string
  verification_mode: VerificationMode
  messages: ApiChatMessage[]
}

// ===================================================================
// Decision layer  (layer7_decision/decision_maker.py)
// ===================================================================

export type TrustLevel = 'high_trust' | 'moderate_trust' | 'low_trust'

export type FinalStatus =
  | 'high_confidence'
  | 'medium_confidence'
  | 'low_confidence'
  // An honest "not in the documents" reply: nothing was scored.
  | 'no_answer'

export type HallucinationSeverity = 'low' | 'medium' | 'high' | 'unknown'

export interface DecisionBreakdown {
  quality_score?: number
  verification_score?: number
  hallucination_ratio?: number
  triangulation_score?: number | null
  strategy_passed?: boolean
}

export interface VerificationSummary {
  verification_passed?: boolean
  verified_claims?: string[]
  partially_verified_claims?: string[]
  unverified_claims?: string[]
}

export interface HallucinationSummary {
  severity?: HallucinationSeverity
  risky_patterns?: string[]
  suspicious_statistics?: string[]
}

export interface SourceSummary {
  agreement_score?: number | null
  conflict_score?: number | null
  source_diversity_score?: number
}

export interface RiskAnalysis {
  hallucination_risk?: HallucinationSeverity
  verification_confidence?: string
  quality_status?: string
  requires_regeneration?: boolean
}

/** DecisionMaker.make_decision(...) return value. */
export interface FinalDecision {
  query?: string
  approved?: boolean
  final_status?: FinalStatus
  trust_level?: TrustLevel
  confidence_score?: number
  /** The user-facing answer text. */
  generated_response?: string
  recommendation?: string
  risk_analysis?: RiskAnalysis
  explainability_summary?: string
  decision_breakdown?: DecisionBreakdown
  verification_summary?: VerificationSummary
  hallucination_summary?: HallucinationSummary
  source_summary?: SourceSummary
}

// ===================================================================
// Confidence layer (layer7_decision/confidence_calculator.py)
// ===================================================================

export type ConfidenceLevel = 'high' | 'medium' | 'low' | 'very_low'

export type ReliabilityGrade = 'A' | 'B' | 'C' | 'D' | 'F'

export interface ScoreBreakdown {
  quality_score?: number
  verification_score?: number
  source_agreement?: number
  hallucination_score?: number
  retrieval_score?: number
  strategy_score?: number
}

export interface CalibrationAnalysis {
  well_calibrated?: boolean
  warnings?: string[]
}

/** ConfidenceCalculator.calculate(...) return value. */
export interface ConfidenceResult {
  confidence_score?: number
  confidence_level?: ConfidenceLevel
  reliability_grade?: ReliabilityGrade
  trust_summary?: string
  calibration_analysis?: CalibrationAnalysis
  score_breakdown?: ScoreBreakdown
  weights_used?: Record<string, number>
}

// ===================================================================
// Observability (layer8_observability/metrics.py)
// ===================================================================

export type PipelineHealth = 'healthy' | 'warning' | 'critical'

export interface StepTiming {
  start?: number
  end?: number
  duration_seconds?: number
}

export interface PipelineEvent {
  event: string
  timestamp: string
  metadata?: Record<string, unknown>
}

/** MetricsCollector.generate_metrics(...) return value. */
export interface MetricsResult {
  timestamp?: string
  pipeline_health?: PipelineHealth
  execution_time_seconds?: number
  retry_count?: number
  pipeline_success?: boolean
  final_status?: string
  verification_score?: number
  confidence_score?: number
  hallucination_risk?: HallucinationSeverity
  reliability_score?: number
  throughput_tokens_per_second?: number
  resource_usage?: 'low' | 'medium' | 'high'
  step_timings?: Record<string, StepTiming>
  pipeline_events?: PipelineEvent[]
}

// ===================================================================
// pipeline_result  (Orchestrator.execute return value)
// ===================================================================

/**
 * The orchestrator has two distinct return shapes.
 *
 * Success (orchestrator.py:770):
 *   status, query_id, final_decision, confidence_result,
 *   metrics_result, execution_trace
 *
 * Failure after MAX_RETRIES (orchestrator.py:851):
 *   status, query_id, message, retry_count, last_error, metrics_result
 *
 * Both are modelled here as one optional-field object so the UI can
 * branch on `status` without unsafe casting.
 */
export interface PipelineResult {
  status?: 'success' | 'failed'
  query_id?: string

  // --- success branch ---
  final_decision?: FinalDecision
  confidence_result?: ConfidenceResult
  execution_trace?: string[]

  // --- failure branch ---
  message?: string
  retry_count?: number
  last_error?: string

  // --- present in both branches ---
  metrics_result?: MetricsResult
}

// ===================================================================
// Gateway envelope
// ===================================================================

/** edge/gateway.py -> class AnalyzeResponse */
export interface AnalyzeResponse {
  status: string
  gateway_query_id: string
  processing_time_seconds: number
  pipeline_result: PipelineResult
}

/**
 * The 500 branch of the gateway returns a JSONResponse with this
 * shape instead of AnalyzeResponse.
 */
export interface GatewayErrorResponse {
  status: 'failed'
  gateway_query_id: string
  message: string
  processing_time_seconds: number
}

// ===================================================================
// Upload  (edge/gateway.py -> /upload)
// ===================================================================

/**
 * DocumentIngestionService.ingest() result is passed through
 * untouched, so it is intentionally loose here.
 */
export interface IngestionResult {
  status?: string
  chunks?: number
  chunks_created?: number
  document_id?: string
  [key: string]: unknown
}

export interface UploadResponse {
  status: string
  file_name: string
  file_path: string
  ingestion: IngestionResult
}

// ===================================================================
// Health
// ===================================================================

export interface HealthResponse {
  status: string
  service: string
  version: string
}
