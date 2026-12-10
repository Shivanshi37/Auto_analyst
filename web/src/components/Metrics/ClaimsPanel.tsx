/**
 * ClaimsPanel.tsx
 *
 * Claim-level verification detail from
 * `final_decision.verification_summary`.
 */

import type { ClaimBuckets } from '@/utils/metrics'
import { Collapsible } from '@/components/common/Controls'
import './Metrics.css'

interface ClaimGroupProps {
  title: string
  claims: string[]
  variant: 'verified' | 'partial' | 'unverified'
  color: string
}

function ClaimGroup({ title, claims, variant, color }: ClaimGroupProps) {
  if (claims.length === 0) return null

  return (
    <div>
      <h4 className="claims__group-title" style={{ color }}>
        {title}
        <span style={{ color: 'var(--text-tertiary)', fontWeight: 500 }}>
          ({claims.length})
        </span>
      </h4>
      <div className="claims__list">
        {claims.map((claim, index) => (
          <p key={`${variant}-${index}`} className={`claims__item claims__item--${variant}`}>
            {claim}
          </p>
        ))}
      </div>
    </div>
  )
}

export function ClaimsPanel({ claims }: { claims: ClaimBuckets }) {
  if (claims.total === 0) return null

  return (
    <Collapsible
      title="Claim verification"
      meta={`${claims.verified.length} verified · ${claims.partial.length} partial · ${claims.unverified.length} unverified`}
    >
      <div className="claims">
        <ClaimGroup
          title="Verified"
          claims={claims.verified}
          variant="verified"
          color="var(--success)"
        />
        <ClaimGroup
          title="Partially verified"
          claims={claims.partial}
          variant="partial"
          color="var(--warning)"
        />
        <ClaimGroup
          title="Unverified"
          claims={claims.unverified}
          variant="unverified"
          color="var(--danger)"
        />
      </div>
    </Collapsible>
  )
}
