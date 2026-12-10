/**
 * DeveloperPanel.tsx
 *
 * Inspection surface for a single assistant turn.
 *
 * WHAT IS AND IS NOT AVAILABLE
 * ----------------------------
 * The orchestrator assembles a rich `execution_payload` internally
 * (orchestrator.py:668) containing the plan, retrieved documents and
 * every intermediate agent result — but the value it RETURNS to the
 * gateway (orchestrator.py:770) is a narrower object:
 *
 *     status, query_id, final_decision, confidence_result,
 *     metrics_result, execution_trace
 *
 * The full payload goes only to the log file, the SQLite store and the
 * trace exporter. So these requested items cannot be shown here:
 *
 *     retrieved documents · similarity scores · chunk ids ·
 *     retrieved sources  · the generation prompt
 *
 * Rather than fabricate them, the Retrieval tab explains exactly where
 * they live and what one-line backend change would expose them. Every
 * other requested item — execution trace, logs/events, step timings,
 * token accounting — is real and rendered below.
 */

import { useMemo, useState } from 'react'
import type { ChatMessage } from '@/types/chat'
import { ALL_TRACE_KEYS } from '@/utils/pipeline'
import { formatDuration, humanize, prettyJson } from '@/utils/format'
import { estimateTokens, wordCount } from '@/utils/tokens'
import { useCopy } from '@/hooks/useCopy'
import { Button } from '@/components/common/Button'
import {
  AlertIcon,
  CheckIcon,
  ChevronRightIcon,
  CodeIcon,
  CopyIcon,
  InfoIcon,
} from '@/components/common/Icons'
import { toast } from '@/store/toastStore'
import { cn } from '@/utils/cn'
import './Developer.css'

type Tab = 'trace' | 'timings' | 'events' | 'scores' | 'retrieval' | 'tokens' | 'raw'

const TABS: Array<{ id: Tab; label: string }> = [
  { id: 'trace', label: 'Execution trace' },
  { id: 'timings', label: 'Step timings' },
  { id: 'events', label: 'Logs & events' },
  { id: 'scores', label: 'Score breakdown' },
  { id: 'retrieval', label: 'Retrieval' },
  { id: 'tokens', label: 'Tokens' },
  { id: 'raw', label: 'Raw JSON' },
]

export function DeveloperPanel({ message }: { message: ChatMessage }) {
  const [open, setOpen] = useState(false)
  const [tab, setTab] = useState<Tab>('trace')
  const { copy } = useCopy()

  const pipeline = message.pipeline
  const metrics = pipeline?.metrics_result

  const trace = pipeline?.execution_trace ?? []
  const timings = metrics?.step_timings ?? {}
  const events = metrics?.pipeline_events ?? []
  const breakdown = pipeline?.confidence_result?.score_breakdown
  const weights = pipeline?.confidence_result?.weights_used

  const timingRows = useMemo(
    () =>
      Object.entries(timings).map(([key, value]) => ({
        key,
        duration: value?.duration_seconds,
      })),
    [timings],
  )

  const totalStepTime = timingRows.reduce(
    (sum, row) => sum + (row.duration ?? 0),
    0,
  )

  if (!pipeline) return null

  const handleCopyJson = async () => {
    const ok = await copy(prettyJson(pipeline))
    if (ok) toast.success('Copied', 'Raw pipeline result copied to clipboard.')
    else toast.error('Copy failed', 'The clipboard is unavailable in this context.')
  }

  return (
    <section className={cn('devpanel', open && 'devpanel--open')}>
      <button
        className="devpanel__header"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        type="button"
      >
        <span className="devpanel__chevron">
          <ChevronRightIcon size={15} />
        </span>
        <CodeIcon size={15} />
        <span className="devpanel__title">Developer</span>
        <span style={{ fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>
          {trace.length} trace steps · {events.length} events
        </span>
      </button>

      {open && (
        <div className="devpanel__body">
          <div className="devpanel__tabs" role="tablist">
            {TABS.map((entry) => (
              <button
                key={entry.id}
                role="tab"
                aria-selected={tab === entry.id}
                className={cn(
                  'devpanel__tab',
                  tab === entry.id && 'devpanel__tab--active',
                )}
                onClick={() => setTab(entry.id)}
                type="button"
              >
                {entry.label}
              </button>
            ))}
          </div>

          {/* ---------------- Execution trace ---------------- */}
          {tab === 'trace' && (
            <div>
              {trace.length === 0 ? (
                <p className="devunavailable__text">
                  No execution trace was returned for this turn.
                </p>
              ) : (
                <div className="devtrace">
                  {trace.map((step, index) => (
                    <div key={`${step}-${index}`} className="devtrace__item">
                      <span className="devtrace__index">{index + 1}</span>
                      <span className="devtrace__dot" />
                      <span>{step}</span>
                    </div>
                  ))}
                </div>
              )}

              <div className="devsection" style={{ marginTop: 'var(--space-4)' }}>
                <h4 className="devsection__title">Not reached</h4>
                {ALL_TRACE_KEYS.filter((key) => !trace.includes(key)).length === 0 ? (
                  <p className="devunavailable__text">
                    Every stage the orchestrator can emit was recorded.
                  </p>
                ) : (
                  <div className="devtrace">
                    {ALL_TRACE_KEYS.filter((key) => !trace.includes(key)).map((key) => (
                      <div
                        key={key}
                        className="devtrace__item"
                        style={{ opacity: 0.55 }}
                      >
                        <span className="devtrace__index">–</span>
                        <span
                          className="devtrace__dot"
                          style={{ background: 'var(--text-tertiary)' }}
                        />
                        <span>{key}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ---------------- Step timings ---------------- */}
          {tab === 'timings' && (
            <div>
              {timingRows.length === 0 ? (
                <p className="devunavailable__text">
                  No step timings were returned for this turn.
                </p>
              ) : (
                <table className="devtable">
                  <thead>
                    <tr>
                      <th>Step</th>
                      <th style={{ textAlign: 'right' }}>Duration</th>
                      <th style={{ textAlign: 'right' }}>Share</th>
                    </tr>
                  </thead>
                  <tbody>
                    {timingRows.map((row) => (
                      <tr key={row.key}>
                        <td className="mono">{row.key}</td>
                        <td className="num">{formatDuration(row.duration)}</td>
                        <td className="num">
                          {totalStepTime > 0 && row.duration !== undefined
                            ? `${Math.round((row.duration / totalStepTime) * 100)}%`
                            : '—'}
                        </td>
                      </tr>
                    ))}
                    <tr>
                      <td className="mono" style={{ fontWeight: 700 }}>
                        total
                      </td>
                      <td className="num" style={{ fontWeight: 700 }}>
                        {formatDuration(totalStepTime)}
                      </td>
                      <td className="num">100%</td>
                    </tr>
                  </tbody>
                </table>
              )}
            </div>
          )}

          {/* ---------------- Events ---------------- */}
          {tab === 'events' && (
            <div>
              {events.length === 0 ? (
                <p className="devunavailable__text">
                  No pipeline events were returned for this turn.
                </p>
              ) : (
                events.map((event, index) => {
                  const isError = event.event.includes('error')
                  const isRetry = event.event.includes('retry')
                  const hasMeta =
                    event.metadata && Object.keys(event.metadata).length > 0

                  return (
                    <div
                      key={`${event.event}-${index}`}
                      className={cn(
                        'devevent',
                        isError && 'devevent--error',
                        isRetry && 'devevent--retry',
                      )}
                    >
                      <div className="devevent__head">
                        <span className="devevent__name">{event.event}</span>
                        <span className="devevent__time">
                          {event.timestamp?.split('T')[1]?.slice(0, 12) ?? ''}
                        </span>
                      </div>
                      {hasMeta && (
                        <div className="devevent__meta">
                          {prettyJson(event.metadata)}
                        </div>
                      )}
                    </div>
                  )
                })
              )}
            </div>
          )}

          {/* ---------------- Score breakdown ---------------- */}
          {tab === 'scores' && (
            <div>
              <div className="devsection">
                <h4 className="devsection__title">
                  Confidence inputs and weights
                </h4>
                {!breakdown ? (
                  <p className="devunavailable__text">
                    No score breakdown was returned for this turn.
                  </p>
                ) : (
                  <table className="devtable">
                    <thead>
                      <tr>
                        <th>Component</th>
                        <th style={{ textAlign: 'right' }}>Score</th>
                        <th style={{ textAlign: 'right' }}>Weight</th>
                        <th style={{ textAlign: 'right' }}>Contribution</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(breakdown).map(([key, value]) => {
                        const weight = weights?.[key]
                        const contribution =
                          typeof value === 'number' && typeof weight === 'number'
                            ? value * weight
                            : undefined
                        return (
                          <tr key={key}>
                            <td>{humanize(key)}</td>
                            <td className="num">
                              {typeof value === 'number' ? value.toFixed(3) : '—'}
                            </td>
                            <td className="num">
                              {typeof weight === 'number' ? weight.toFixed(2) : '—'}
                            </td>
                            <td className="num">
                              {contribution !== undefined
                                ? contribution.toFixed(3)
                                : '—'}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                )}
              </div>

              <div className="devsection">
                <h4 className="devsection__title">Decision breakdown</h4>
                {!pipeline.final_decision?.decision_breakdown ? (
                  <p className="devunavailable__text">Not returned.</p>
                ) : (
                  <table className="devtable">
                    <tbody>
                      {Object.entries(
                        pipeline.final_decision.decision_breakdown,
                      ).map(([key, value]) => (
                        <tr key={key}>
                          <td>{humanize(key)}</td>
                          <td className="num">
                            {typeof value === 'number'
                              ? value.toFixed(3)
                              : String(value)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          )}

          {/* ---------------- Retrieval ---------------- */}
          {tab === 'retrieval' && (
            <div className="devunavailable">
              <h4 className="devunavailable__title">
                <AlertIcon size={15} />
                Not exposed by this endpoint
              </h4>
              <p className="devunavailable__text">
                Retrieved documents, similarity scores, chunk ids, source
                labels and the generation prompt are all produced during the
                run, but <code>POST /api/v1/analyze</code> does not return
                them. The orchestrator builds a full{' '}
                <code>execution_payload</code> and sends it to the logger, the
                SQLite store and the trace exporter — while returning only:
              </p>
              <ul className="devunavailable__list">
                <li>
                  <code>status</code>, <code>query_id</code>
                </li>
                <li>
                  <code>final_decision</code>, <code>confidence_result</code>
                </li>
                <li>
                  <code>metrics_result</code>, <code>execution_trace</code>
                </li>
              </ul>
              <p
                className="devunavailable__text"
                style={{ marginTop: 'var(--space-3)' }}
              >
                They are available server-side in{' '}
                <code>logs/traces/</code> (via <code>TraceExporter</code>) and
                in the daily log files, keyed by the{' '}
                <code>query_id</code> shown in the metrics footer. Surfacing
                them in this panel would mean adding those keys to the
                orchestrator's return value — a backend change, deliberately
                left out of scope.
              </p>
            </div>
          )}

          {/* ---------------- Tokens ---------------- */}
          {tab === 'tokens' && (
            <div>
              <div className="devsection">
                <h4 className="devsection__title">Response accounting</h4>
                <table className="devtable">
                  <tbody>
                    <tr>
                      <td>Characters</td>
                      <td className="num">{message.content.length}</td>
                    </tr>
                    <tr>
                      <td>
                        Words
                        <div
                          style={{
                            color: 'var(--text-tertiary)',
                            fontSize: '10px',
                          }}
                        >
                          matches the backend's own token_count
                        </div>
                      </td>
                      <td className="num">{wordCount(message.content)}</td>
                    </tr>
                    <tr>
                      <td>
                        Estimated tokens
                        <div
                          style={{
                            color: 'var(--text-tertiary)',
                            fontSize: '10px',
                          }}
                        >
                          ~4 chars/token heuristic — not a tokenizer count
                        </div>
                      </td>
                      <td className="num">{estimateTokens(message.content)}</td>
                    </tr>
                    <tr>
                      <td>Throughput (reported)</td>
                      <td className="num">
                        {metrics?.throughput_tokens_per_second !== undefined
                          ? `${metrics.throughput_tokens_per_second}/s`
                          : '—'}
                      </td>
                    </tr>
                    <tr>
                      <td>Resource usage</td>
                      <td className="num">{metrics?.resource_usage ?? '—'}</td>
                    </tr>
                    <tr>
                      <td>Reliability score</td>
                      <td className="num">
                        {metrics?.reliability_score ?? '—'}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div className="notice notice--info">
                <span className="notice__icon">
                  <InfoIcon size={14} />
                </span>
                <span>
                  The API returns no tokenizer-accurate usage. The backend
                  itself derives <code>token_count</code> from{' '}
                  <code>len(response.split())</code>, so all counts above are
                  approximations and must not be used for billing.
                </span>
              </div>
            </div>
          )}

          {/* ---------------- Raw ---------------- */}
          {tab === 'raw' && (
            <div>
              <div className="devjson__toolbar">
                <Button
                  size="sm"
                  variant="ghost"
                  leftIcon={<CopyIcon size={13} />}
                  onClick={handleCopyJson}
                >
                  Copy JSON
                </Button>
              </div>
              <div className="devjson">
                <pre>{prettyJson(pipeline)}</pre>
              </div>
            </div>
          )}

          {/* ---------------- Request metadata ---------------- */}
          <div className="devsection" style={{ marginTop: 'var(--space-5)' }}>
            <h4 className="devsection__title">Request metadata</h4>
            <table className="devtable">
              <tbody>
                <tr>
                  <td>Gateway query id</td>
                  <td className="mono">{message.gatewayQueryId ?? '—'}</td>
                </tr>
                <tr>
                  <td>Pipeline query id</td>
                  <td className="mono">{pipeline.query_id ?? '—'}</td>
                </tr>
                <tr>
                  <td>Verification mode</td>
                  <td className="mono">{message.verificationMode ?? '—'}</td>
                </tr>
                <tr>
                  <td>Gateway processing time</td>
                  <td className="mono">
                    {formatDuration(message.processingTimeSeconds)}
                  </td>
                </tr>
                <tr>
                  <td>Pipeline status</td>
                  <td className="mono">
                    {pipeline.status ?? '—'}
                    {pipeline.status === 'success' && (
                      <CheckIcon
                        size={12}
                        style={{
                          display: 'inline',
                          marginLeft: 6,
                          color: 'var(--success)',
                        }}
                      />
                    )}
                  </td>
                </tr>
                {pipeline.last_error && (
                  <tr>
                    <td>Last error</td>
                    <td className="mono" style={{ color: 'var(--danger)' }}>
                      {pipeline.last_error}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  )
}
