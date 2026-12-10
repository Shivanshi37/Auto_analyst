/**
 * SettingsModal.tsx
 *
 * Settings surface.
 *
 * A deliberate design decision runs through this file: controls are
 * split by whether the backend actually honours them.
 *
 *   Connection / Verification mode -> really sent, really applied.
 *   Model parameters               -> persisted preference only.
 *
 * `POST /api/v1/analyze` accepts exactly three fields — query,
 * verification_mode and messages — and the gateway builds its
 * Orchestrator once at import time with a hard-coded
 * `provider="groq"`. Provider, temperature, top-p and max tokens are
 * therefore not transmittable without changing the backend API, which
 * is out of scope.
 *
 * Presenting those four as if they were live would be the single most
 * misleading thing this UI could do, so they are grouped, visually
 * de-emphasised and labelled.
 */

import { useState } from 'react'
import { useSettingsStore } from '@/store/settingsStore'
import { useChatStore } from '@/store/chatStore'
import { useHealth } from '@/hooks/useHealth'
import { API_BASE } from '@/services/apiClient'
import { VERIFICATION_MODES, getModeInfo } from '@/config/verificationModes'
import type { LlmProvider, ThemeMode } from '@/types/settings'
import type { VerificationMode } from '@/types/api'
import { Modal, ConfirmDialog } from '@/components/common/Modal'
import { Button } from '@/components/common/Button'
import { Segmented, Slider, SwitchRow } from '@/components/common/Controls'
import { AlertIcon, CheckCircleIcon, InfoIcon } from '@/components/common/Icons'
import { toast } from '@/store/toastStore'
import { isStorageAvailable } from '@/utils/storage'
import { cn } from '@/utils/cn'
import './Settings.css'

type Tab = 'connection' | 'pipeline' | 'model' | 'appearance' | 'data'

const TABS: Array<{ id: Tab; label: string }> = [
  { id: 'connection', label: 'Connection' },
  { id: 'pipeline', label: 'Verification' },
  { id: 'model', label: 'Model' },
  { id: 'appearance', label: 'Appearance' },
  { id: 'data', label: 'Data' },
]

interface SettingsModalProps {
  open: boolean
  onClose: () => void
}

export function SettingsModal({ open, onClose }: SettingsModalProps) {
  const settings = useSettingsStore()
  const { health, refresh } = useHealth()
  const deleteAllConversations = useChatStore(
    (state) => state.deleteAllConversations,
  )

  const [tab, setTab] = useState<Tab>('connection')
  const [showKey, setShowKey] = useState(false)
  const [confirmClear, setConfirmClear] = useState(false)

  const activeMode = getModeInfo(settings.verificationMode)

  const handleClearAll = () => {
    deleteAllConversations()
    setConfirmClear(false)
    toast.success('All conversations deleted')
  }

  return (
    <>
      <Modal
        open={open}
        onClose={onClose}
        title="Settings"
        width="wide"
        footer={
          <>
            <Button
              variant="ghost"
              onClick={() => {
                settings.reset()
                toast.info('Settings reset', 'Your API key was kept.')
              }}
            >
              Reset to defaults
            </Button>
            <Button variant="primary" onClick={onClose}>
              Done
            </Button>
          </>
        }
      >
        <div className="settings__tabs" role="tablist">
          {TABS.map((entry) => (
            <button
              key={entry.id}
              role="tab"
              aria-selected={tab === entry.id}
              className={cn(
                'settings__tab',
                tab === entry.id && 'settings__tab--active',
              )}
              onClick={() => setTab(entry.id)}
              type="button"
            >
              {entry.label}
            </button>
          ))}
        </div>

        {/* ============================= Connection ============================= */}
        {tab === 'connection' && (
          <div className="settings__section">
            <h3 className="settings__section-title">Backend authentication</h3>
            <p className="settings__section-desc">
              Every route under <code>/api/v1</code> is protected by{' '}
              <code>verify_api_key</code>, including the health check. This must
              match <code>AUTO_ANALYST_API_KEY</code> in the backend{' '}
              <code>.env</code>.
            </p>

            <div className="field">
              <label className="field__label" htmlFor="api-key">
                <span>API key</span>
                <button
                  type="button"
                  onClick={() => setShowKey((current) => !current)}
                  style={{
                    fontSize: 'var(--text-xs)',
                    color: 'var(--accent)',
                  }}
                >
                  {showKey ? 'Hide' : 'Show'}
                </button>
              </label>

              <div className="settings__key-row">
                <input
                  id="api-key"
                  className="input"
                  type={showKey ? 'text' : 'password'}
                  value={settings.apiKey}
                  onChange={(event) => settings.update('apiKey', event.target.value)}
                  placeholder="Paste your AUTO_ANALYST_API_KEY"
                  autoComplete="off"
                  spellCheck={false}
                />
                <Button onClick={() => void refresh()}>Test</Button>
              </div>

              <p className="field__hint">
                Stored in this browser's localStorage. Anyone with access to
                this machine can read it — for a real deployment, terminate the
                key at a server-side proxy instead of shipping it to the client.
              </p>
            </div>

            <div className={`settings__status settings__status--${health.state}`}>
              {health.state === 'online' ? (
                <CheckCircleIcon size={15} />
              ) : (
                <AlertIcon size={15} />
              )}
              <span>{health.detail}</span>
            </div>

            <div className="settings__section" style={{ marginTop: 'var(--space-6)' }}>
              <h3 className="settings__section-title">Endpoint</h3>
              <div className="settings__about-row">
                <span className="settings__about-key">API base</span>
                <span className="settings__about-value">{API_BASE}</span>
              </div>
              <div className="settings__about-row">
                <span className="settings__about-key">Analyze</span>
                <span className="settings__about-value">POST {API_BASE}/analyze</span>
              </div>
              <div className="settings__about-row">
                <span className="settings__about-key">Upload</span>
                <span className="settings__about-value">POST {API_BASE}/upload</span>
              </div>
              <div className="settings__about-row">
                <span className="settings__about-key">Rate limit</span>
                <span className="settings__about-value">20 req / min</span>
              </div>
            </div>
          </div>
        )}

        {/* ============================= Verification ============================= */}
        {tab === 'pipeline' && (
          <>
            <div className="settings__section">
              <h3 className="settings__section-title">Verification mode</h3>
              <p className="settings__section-desc">
                Sent with every request and used by{' '}
                <code>VerificationStrategy</code> to set the pass/fail
                thresholds and decide whether the orchestrator retries.
              </p>

              <Segmented<VerificationMode>
                value={settings.verificationMode}
                onChange={(mode) => settings.update('verificationMode', mode)}
                block
                ariaLabel="Verification mode"
                options={VERIFICATION_MODES.map((mode) => ({
                  value: mode.value,
                  label: mode.label,
                  disabled: !mode.accepted,
                  title: mode.accepted
                    ? `${mode.description}\n\nSent as verification_mode="${mode.value}"`
                    : `Blocked by the input guard. InputValidator.ALLOWED_MODES does not include "${mode.value}", so sending it returns HTTP 400.`,
                }))}
              />

              {activeMode && (
                <table
                  className="upload-meta-table"
                  style={{ marginTop: 'var(--space-4)' }}
                >
                  <tbody>
                    <tr>
                      <td>Sent value</td>
                      <td>{activeMode.value}</td>
                    </tr>
                    <tr>
                      <td>Minimum score</td>
                      <td>{activeMode.minScore.toFixed(2)}</td>
                    </tr>
                    <tr>
                      <td>Max hallucination risk</td>
                      <td>{activeMode.maxHallucinationRisk}</td>
                    </tr>
                    <tr>
                      <td>Retry on failure</td>
                      <td>{activeMode.retryOnFail ? 'yes' : 'no'}</td>
                    </tr>
                    <tr>
                      <td>Allow unverified claims</td>
                      <td>{activeMode.allowUnverifiedClaims ? 'yes' : 'no'}</td>
                    </tr>
                  </tbody>
                </table>
              )}

              <div className="settings__inactive-banner" style={{ marginTop: 'var(--space-4)' }}>
                <span className="settings__inactive-icon">
                  <AlertIcon size={15} />
                </span>
                <span>
                  <strong>Two modes are struck through because the backend
                  rejects them.</strong>{' '}
                  <code>VerificationStrategy</code> implements five modes, but{' '}
                  <code>InputValidator.ALLOWED_MODES</code> is{' '}
                  <code>["hard", "soft"]</code>, and validation runs first — so
                  anything else returns HTTP 400 before the pipeline starts. Add
                  the name to <code>ALLOWED_MODES</code> in{' '}
                  <code>validator.py</code> and set{' '}
                  <code>accepted: true</code> in{' '}
                  <code>src/config/verificationModes.ts</code> to enable it.
                </span>
              </div>
            </div>

            <div className="settings__section">
              <h3 className="settings__section-title">Conversation context</h3>

              <Slider
                label="History depth"
                value={settings.historyDepth}
                min={0}
                max={40}
                step={2}
                onChange={(value) => settings.update('historyDepth', value)}
                format={(value) => (value === 0 ? 'None' : `${value} messages`)}
                hint="How many prior messages are included in the messages[] array sent to the backend. Higher values give better follow-up handling at the cost of a larger prompt."
              />
            </div>

            <div className="settings__section">
              <h3 className="settings__section-title">Response panels</h3>

              <SwitchRow
                label="Pipeline visualisation"
                hint="Show the multi-agent stage progression beneath each answer."
                checked={settings.showPipeline}
                onChange={(value) => settings.update('showPipeline', value)}
              />
              <SwitchRow
                label="Verification report"
                hint="Show quality, verification, confidence, trust and source scores."
                checked={settings.showMetrics}
                onChange={(value) => settings.update('showMetrics', value)}
              />
              <SwitchRow
                label="Developer panel"
                hint="Show the raw execution trace, step timings, events and JSON."
                checked={settings.showDeveloperPanel}
                onChange={(value) => settings.update('showDeveloperPanel', value)}
              />
            </div>
          </>
        )}

        {/* ============================= Model ============================= */}
        {tab === 'model' && (
          <div className="settings__section">
            <div className="settings__inactive-banner">
              <span className="settings__inactive-icon">
                <AlertIcon size={15} />
              </span>
              <span>
                <strong>These are saved but not sent.</strong> The analyze
                endpoint accepts only <code>query</code>,{' '}
                <code>verification_mode</code> and <code>messages</code>, and
                the gateway constructs its orchestrator once with a fixed{' '}
                <code>provider="groq"</code>. Applying the values below would
                require adding fields to the backend API, which was explicitly
                out of scope. They are kept here so the preference persists for
                when that wiring exists.
              </span>
            </div>

            <div className="settings__inactive">
              <div className="field">
                <label className="field__label" htmlFor="provider">
                  Provider
                </label>
                <select
                  id="provider"
                  className="select"
                  value={settings.provider}
                  onChange={(event) =>
                    settings.update('provider', event.target.value as LlmProvider)
                  }
                >
                  <option value="groq">Groq</option>
                  <option value="openai">OpenAI</option>
                  <option value="together">Together</option>
                </select>
                <p className="field__hint">
                  The backend has clients for all three (
                  <code>app/llm/llm_factory.py</code>), but the gateway pins
                  Groq at import time.
                </p>
              </div>

              <Slider
                label="Temperature"
                value={settings.temperature}
                min={0}
                max={2}
                step={0.05}
                onChange={(value) => settings.update('temperature', value)}
                format={(value) => value.toFixed(2)}
                hint="Sampling randomness. Lower is more deterministic."
              />

              <Slider
                label="Top P"
                value={settings.topP}
                min={0}
                max={1}
                step={0.05}
                onChange={(value) => settings.update('topP', value)}
                format={(value) => value.toFixed(2)}
                hint="Nucleus sampling cutoff."
              />

              <Slider
                label="Max tokens"
                value={settings.maxTokens}
                min={256}
                max={8192}
                step={256}
                onChange={(value) => settings.update('maxTokens', value)}
                format={(value) => value.toLocaleString()}
                hint="Upper bound on generated response length."
              />
            </div>
          </div>
        )}

        {/* ============================= Appearance ============================= */}
        {tab === 'appearance' && (
          <>
            <div className="settings__section">
              <h3 className="settings__section-title">Theme</h3>
              <Segmented<ThemeMode>
                value={settings.theme}
                onChange={(value) => settings.update('theme', value)}
                block
                ariaLabel="Theme"
                options={[
                  { value: 'light', label: 'Light' },
                  { value: 'dark', label: 'Dark' },
                  { value: 'system', label: 'System' },
                ]}
              />
            </div>

            <div className="settings__section">
              <h3 className="settings__section-title">Response animation</h3>
              <p className="settings__section-desc">
                The backend returns the whole answer in one response — there is
                no streaming endpoint — so this animates text that has already
                arrived. It is a reveal, not live token streaming.
              </p>

              <Slider
                label="Reveal speed"
                value={settings.typewriterSpeed}
                min={0}
                max={3000}
                step={100}
                onChange={(value) => settings.update('typewriterSpeed', value)}
                format={(value) =>
                  value === 0 ? 'Instant' : `${value} chars/sec`
                }
                hint="Set to Instant to show responses immediately. This is also the automatic behaviour when the OS requests reduced motion."
              />
            </div>

            <div className="settings__section">
              <h3 className="settings__section-title">Composer</h3>
              <SwitchRow
                label="Send with Enter"
                hint="When off, Enter inserts a newline and Ctrl/Cmd+Enter sends."
                checked={settings.sendOnEnter}
                onChange={(value) => settings.update('sendOnEnter', value)}
              />
            </div>
          </>
        )}

        {/* ============================= Data ============================= */}
        {tab === 'data' && (
          <>
            <div className="settings__section">
              <h3 className="settings__section-title">Local storage</h3>
              <p className="settings__section-desc">
                Conversations, settings and the upload list live in this
                browser only. The backend stores its own execution history
                separately in <code>logs/query_history.db</code>; nothing here
                affects that.
              </p>

              {!isStorageAvailable && (
                <div className="notice notice--warning">
                  <span className="notice__icon">
                    <AlertIcon size={14} />
                  </span>
                  <span>
                    localStorage is unavailable in this browser context, so
                    nothing will persist across reloads.
                  </span>
                </div>
              )}

              <div className="settings__danger" style={{ marginTop: 'var(--space-4)' }}>
                <h4 className="settings__danger-title">Delete all conversations</h4>
                <p className="settings__danger-text">
                  Permanently removes every conversation and message from this
                  browser. This cannot be undone.
                </p>
                <Button variant="danger" onClick={() => setConfirmClear(true)}>
                  Delete everything
                </Button>
              </div>
            </div>

            <div className="settings__section">
              <h3 className="settings__section-title">About</h3>
              <div className="settings__about-row">
                <span className="settings__about-key">Application</span>
                <span className="settings__about-value">Auto-Analyst</span>
              </div>
              <div className="settings__about-row">
                <span className="settings__about-key">Backend health</span>
                <span className="settings__about-value">
                  {health.service ?? '—'}{' '}
                  {health.version ? `v${health.version}` : ''}
                </span>
              </div>
              <div className="settings__about-row">
                <span className="settings__about-key">Pipeline layers</span>
                <span className="settings__about-value">8</span>
              </div>
            </div>

            <div className="notice notice--info">
              <span className="notice__icon">
                <InfoIcon size={14} />
              </span>
              <span>
                Conversation state is client-owned by design: the analyze
                endpoint is stateless and takes the full{' '}
                <code>messages[]</code> array on each call.
              </span>
            </div>
          </>
        )}
      </Modal>

      <ConfirmDialog
        open={confirmClear}
        title="Delete all conversations"
        message="Every conversation and message stored in this browser will be permanently removed. This cannot be undone."
        confirmLabel="Delete everything"
        destructive
        onConfirm={handleClearAll}
        onCancel={() => setConfirmClear(false)}
      />
    </>
  )
}
