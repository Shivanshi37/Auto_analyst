/**
 * EmptyState.tsx — shown when a conversation has no messages.
 *
 * The suggestion cards are prompt starters typed into the composer.
 * They are UI copy, not fabricated results.
 */

import { SparkIcon } from '@/components/common/Icons'
import './Chat.css'

interface EmptyStateProps {
  onPick: (prompt: string) => void
}

const SUGGESTIONS: Array<{ title: string; description: string; prompt: string }> = [
  {
    title: 'Summarise the evidence',
    description: 'Pull the key findings out of the indexed corpus',
    prompt:
      'Summarise the main findings across the indexed documents, and cite which sources support each point.',
  },
  {
    title: 'Compare two options',
    description: 'Weigh trade-offs with a verified recommendation',
    prompt:
      'Compare the leading options discussed in the documents. Give a recommendation and state your confidence in it.',
  },
  {
    title: 'Find contradictions',
    description: 'Surface where the sources disagree',
    prompt:
      'Where do the indexed sources disagree with each other? Describe each conflict and how significant it is.',
  },
  {
    title: 'Stress-test a claim',
    description: 'Check a statement against the corpus',
    prompt:
      'Assess the following claim against the indexed documents and tell me which parts are supported, partially supported, or unsupported: ',
  },
]

export function EmptyState({ onPick }: EmptyStateProps) {
  return (
    <div className="empty">
      <span className="empty__mark">
        <SparkIcon size={24} />
      </span>

      <h1 className="empty__title">What would you like to analyse?</h1>

      <p className="empty__subtitle">
        Every answer runs through the full pipeline — planning, retrieval,
        generation, critique, claim verification, hallucination detection and
        source triangulation — and arrives with its confidence scores attached.
      </p>

      <div className="empty__suggestions">
        {SUGGESTIONS.map((suggestion) => (
          <button
            key={suggestion.title}
            className="empty__card"
            onClick={() => onPick(suggestion.prompt)}
            type="button"
          >
            <div className="empty__card-title">{suggestion.title}</div>
            <div className="empty__card-text">{suggestion.description}</div>
          </button>
        ))}
      </div>
    </div>
  )
}
