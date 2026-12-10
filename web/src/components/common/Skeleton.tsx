/**
 * Skeleton.tsx — loading placeholders.
 *
 * Shapes deliberately approximate the real content so the layout does
 * not jump when the response lands.
 */

import './common.css'

interface SkeletonProps {
  width?: string
  height?: string
  radius?: string
  className?: string
}

export function Skeleton({
  width = '100%',
  height = '14px',
  radius = 'var(--radius-sm)',
  className,
}: SkeletonProps) {
  return (
    <div
      className={`skeleton ${className ?? ''}`}
      style={{ width, height, borderRadius: radius }}
      aria-hidden="true"
    />
  )
}

/** Mimics a paragraph of assistant prose. */
export function SkeletonText({ lines = 3 }: { lines?: number }) {
  return (
    <div
      style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}
      aria-hidden="true"
    >
      {Array.from({ length: lines }).map((_, index) => (
        <Skeleton
          key={index}
          // Ragged last line reads as text rather than as a block.
          width={index === lines - 1 ? '62%' : '100%'}
          height="13px"
        />
      ))}
    </div>
  )
}

/** Mimics the metrics score grid. */
export function SkeletonMetrics() {
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
        gap: 'var(--space-3)',
      }}
      aria-hidden="true"
    >
      {Array.from({ length: 4 }).map((_, index) => (
        <Skeleton key={index} height="70px" radius="var(--radius-md)" />
      ))}
    </div>
  )
}
