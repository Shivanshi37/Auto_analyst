/**
 * Controls.tsx — form primitives (switch, segmented control, slider,
 * badge, collapsible section).
 */

import { useId, useState, type ReactNode } from 'react'
import { ChevronRightIcon } from './Icons'
import { cn } from '@/utils/cn'
import './common.css'

// ===================================================================
// Switch
// ===================================================================

interface SwitchProps {
  checked: boolean
  onChange: (checked: boolean) => void
  label: string
  hint?: string
  disabled?: boolean
}

export function SwitchRow({
  checked,
  onChange,
  label,
  hint,
  disabled,
}: SwitchProps) {
  const id = useId()

  return (
    <div className="switch-row">
      <div className="switch-row__text">
        <label htmlFor={id} className="switch-row__label">
          {label}
        </label>
        {hint && <p className="switch-row__hint">{hint}</p>}
      </div>

      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        disabled={disabled}
        className={cn('switch', checked && 'switch--on')}
        onClick={() => onChange(!checked)}
        style={disabled ? { opacity: 0.5, cursor: 'not-allowed' } : undefined}
      >
        <span className="switch__thumb" />
      </button>
    </div>
  )
}

// ===================================================================
// Segmented control
// ===================================================================

export interface SegmentOption<T extends string> {
  value: T
  label: string
  title?: string
  /** Rendered but unselectable — `title` should explain why. */
  disabled?: boolean
}

interface SegmentedProps<T extends string> {
  value: T
  options: SegmentOption<T>[]
  onChange: (value: T) => void
  block?: boolean
  ariaLabel: string
}

export function Segmented<T extends string>({
  value,
  options,
  onChange,
  block = false,
  ariaLabel,
}: SegmentedProps<T>) {
  return (
    <div
      className={cn('segmented', block && 'segmented--block')}
      role="radiogroup"
      aria-label={ariaLabel}
    >
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          aria-disabled={option.disabled || undefined}
          disabled={option.disabled}
          title={option.title ?? option.label}
          className={cn(
            'segmented__option',
            value === option.value && 'segmented__option--active',
            option.disabled && 'segmented__option--disabled',
          )}
          onClick={() => !option.disabled && onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}

// ===================================================================
// Slider
// ===================================================================

interface SliderProps {
  label: string
  value: number
  min: number
  max: number
  step: number
  onChange: (value: number) => void
  hint?: string
  /** Formats the value shown beside the label. */
  format?: (value: number) => string
  disabled?: boolean
}

export function Slider({
  label,
  value,
  min,
  max,
  step,
  onChange,
  hint,
  format,
  disabled,
}: SliderProps) {
  const id = useId()

  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        <span>{label}</span>
        <span style={{ color: 'var(--text-tertiary)', fontVariantNumeric: 'tabular-nums' }}>
          {format ? format(value) : value}
        </span>
      </label>

      <input
        id={id}
        type="range"
        className="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(Number(event.target.value))}
      />

      {hint && <p className="field__hint">{hint}</p>}
    </div>
  )
}

// ===================================================================
// Badge
// ===================================================================

interface BadgeProps {
  children: ReactNode
  tone?: 'good' | 'warn' | 'bad' | 'neutral' | 'info' | 'accent'
  title?: string
}

export function Badge({ children, tone = 'neutral', title }: BadgeProps) {
  return (
    <span className={`badge badge--${tone}`} title={title}>
      {children}
    </span>
  )
}

// ===================================================================
// Collapsible section
// ===================================================================

interface CollapsibleProps {
  title: ReactNode
  children: ReactNode
  defaultOpen?: boolean
  /** Rendered on the right of the header (counts, badges). */
  meta?: ReactNode
  className?: string
}

export function Collapsible({
  title,
  children,
  defaultOpen = false,
  meta,
  className,
}: CollapsibleProps) {
  const [open, setOpen] = useState(defaultOpen)
  const contentId = useId()

  return (
    <div className={cn('collapsible', open && 'collapsible--open', className)}>
      <button
        type="button"
        className="collapsible__trigger"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        aria-controls={contentId}
      >
        <span className="collapsible__chevron">
          <ChevronRightIcon size={15} />
        </span>
        <span className="collapsible__title">{title}</span>
        {meta && <span className="collapsible__meta">{meta}</span>}
      </button>

      {open && (
        <div className="collapsible__content" id={contentId}>
          {children}
        </div>
      )}
    </div>
  )
}
