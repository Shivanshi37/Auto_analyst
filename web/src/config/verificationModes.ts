/**
 * verificationModes.ts
 *
 * Single source of truth for verification modes.
 *
 * The backend defines the five modes in
 * app/layer5_verification/verification_strategy.py (MODES) and
 * accepts all of them in app/layer1_input_guard/validator.py
 * (ALLOWED_MODES). The request default is "hard".
 *
 * `accepted: false` entries are rendered but disabled, with the reason
 * shown. To enable them, add the name to ALLOWED_MODES in validator.py
 * and flip the flag here — no other frontend change is needed.
 */

import type { VerificationMode } from '@/types/api'

export interface VerificationModeInfo {
  value: VerificationMode
  /** Product-facing name. */
  label: string
  /** Whether InputValidator.ALLOWED_MODES currently permits it. */
  accepted: boolean
  /** VerificationStrategy.MODES[mode].min_score */
  minScore: number
  /** VerificationStrategy.MODES[mode].max_hallucination_risk */
  maxHallucinationRisk: 'low' | 'medium' | 'high'
  /** VerificationStrategy.MODES[mode].retry_on_fail */
  retryOnFail: boolean
  allowUnverifiedClaims: boolean
  description: string
}

export const VERIFICATION_MODES: VerificationModeInfo[] = [
  {
    value: 'soft',
    label: 'Fast',
    accepted: true,
    minScore: 0.45,
    maxHallucinationRisk: 'high',
    retryOnFail: false,
    allowUnverifiedClaims: true,
    description:
      'Lowest bar (min score 0.45) and no retries, so answers come back in a single pass. Unverified claims are allowed through.',
  },
  {
    value: 'balanced',
    label: 'Balanced',
    accepted: true,
    minScore: 0.6,
    maxHallucinationRisk: 'medium',
    retryOnFail: true,
    allowUnverifiedClaims: true,
    description:
      'Middle ground (min score 0.60) with retries enabled.',
  },
  {
    value: 'hard',
    label: 'Strict',
    accepted: true,
    minScore: 0.75,
    maxHallucinationRisk: 'medium',
    retryOnFail: true,
    allowUnverifiedClaims: false,
    description:
      'High bar (min score 0.75). Unverified claims are not tolerated and the orchestrator retries on failure, so responses take longer.',
  },
  {
    value: 'strict',
    label: 'Maximum',
    accepted: true,
    minScore: 0.9,
    maxHallucinationRisk: 'low',
    retryOnFail: true,
    allowUnverifiedClaims: false,
    description:
      'Highest bar (min score 0.90) and low hallucination tolerance.',
  },
  {
    value: 'permissive',
    label: 'Permissive',
    accepted: true,
    minScore: 0.25,
    maxHallucinationRisk: 'high',
    retryOnFail: false,
    allowUnverifiedClaims: true,
    description: 'Minimal gating (min score 0.25). Diagnostic use.',
  },
]

export const ACCEPTED_MODES: VerificationMode[] = VERIFICATION_MODES.filter(
  (mode) => mode.accepted,
).map((mode) => mode.value)

/**
 * Default mode.
 *
 * `hard` matches what InputValidator falls back to when the mode is
 * empty (validator.py:249), so it is the backend's own notion of the
 * default — unlike the gateway's "balanced", which cannot validate.
 */
export const DEFAULT_VERIFICATION_MODE: VerificationMode = 'hard'

export function getModeInfo(
  value: VerificationMode,
): VerificationModeInfo | undefined {
  return VERIFICATION_MODES.find((mode) => mode.value === value)
}

/**
 * Coerce any stored/incoming value to one the backend will accept.
 * Guards against a persisted setting from an older build, and against
 * an entry being flipped back to `accepted: false`.
 */
export function coerceMode(value: unknown): VerificationMode {
  if (
    typeof value === 'string' &&
    ACCEPTED_MODES.includes(value as VerificationMode)
  ) {
    return value as VerificationMode
  }
  return DEFAULT_VERIFICATION_MODE
}
