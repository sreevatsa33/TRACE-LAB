import { useEffect, useState } from 'react'

type ReplayStep = {
  sequence: number
  event_id: string
  parent_event_id: string | null
  event_type: string
  name: string
  status: string
  started_at: string | null
  ended_at: string | null
  duration_ms: number | null
  attributes: Record<string, string | number | boolean | null>
  tool?: string
  input?: {
    argument_keys: string[]
    path?: string
  }
  output?: {
    outcome?: string
    error_present?: boolean
    path?: string
    content_characters?: number
    file_count?: number
    files?: string[]
    match_count?: number
    matches?: { path: string; line: number }[]
    truncated?: boolean
  }
}

type ReplayResponse = {
  investigation_id: string
  trace_available: boolean
  trace_status: string | null
  started_at: string | null
  ended_at: string | null
  report_source: string | null
  stop_reason: string | null
  metrics: Record<string, number | string | null>
  steps: ReplayStep[]
  first_failure: {
    sequence: number
    event_id: string
    event_type: string
    name: string
    status: string
  } | null
  summary: {
    step_count: number
    failure_detected: boolean
    replay_mode: string
    agent_reexecuted: boolean
  }
}

const API = '/api'

function formatDuration(value: number | null) {
  if (value === null || value === undefined) return '—'
  return `${value.toFixed(1)} ms`
}

function formatTimestamp(value: string | null) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleTimeString([], { hour12: false })
}

function statusClass(status: string) {
  const normalized = status.toLowerCase()
  if (normalized.includes('error') || normalized.includes('fail')) return 'replay-failed'
  if (normalized.includes('success') || normalized.includes('completed')) return 'replay-success'
  if (normalized.includes('running')) return 'replay-running'
  return 'replay-neutral'
}

export default function IncidentReplay({ investigationId }: { investigationId: string | null }) {
  const [replay, setReplay] = useState<ReplayResponse | null>(null)
  const [selectedStep, setSelectedStep] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!investigationId) {
      return
    }

    const controller = new AbortController()

    async function loadReplay() {
      setLoading(true)
      setError(null)
      setReplay(null)
      setSelectedStep(null)

      try {
        const response = await fetch(
          `${API}/investigations/${investigationId}/replay`,
          { signal: controller.signal }
        )

        if (!response.ok) {
          throw new Error(`Replay request failed (${response.status})`)
        }

        const data: ReplayResponse = await response.json()
        setReplay(data)
        setSelectedStep(data.steps[0]?.event_id ?? null)
      } catch (err) {
        if (err instanceof Error && err.name !== 'AbortError') {
          setError(err.message)
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }

    void loadReplay()
    return () => controller.abort()
  }, [investigationId])

  if (!investigationId) return null

  const selected = replay?.steps.find(step => step.event_id === selectedStep)

  return (
    <section className="replay-panel">
      <div className="replay-header">
        <div>
          <div className="replay-eyebrow">DAY 10 / EXECUTION RECONSTRUCTION</div>
          <h2>Incident Replay</h2>
          <p>Reconstruct the recorded execution path without rerunning the agent.</p>
        </div>
        <div className="replay-mode">RECORDED REPLAY</div>
      </div>

      {loading && <div className="replay-state">Reconstructing execution...</div>}
      {error && <div className="replay-state replay-error-message">{error}</div>}

      {replay && (
        <>
          <div className="replay-summary">
            <div className="replay-stat">
              <span>EXECUTION STEPS</span>
              <strong>{replay.summary.step_count}</strong>
            </div>
            <div className="replay-stat">
              <span>TRACE STATUS</span>
              <strong className={statusClass(replay.trace_status ?? 'unknown')}>
                {replay.trace_status ?? 'UNAVAILABLE'}
              </strong>
            </div>
            <div className="replay-stat">
              <span>REPORT SOURCE</span>
              <strong>{replay.report_source ?? '—'}</strong>
            </div>
            <div className="replay-stat">
              <span>STOP REASON</span>
              <strong>{replay.stop_reason ?? '—'}</strong>
            </div>
          </div>

          {replay.first_failure && (
            <div className="replay-failure-banner">
              <span className="replay-failure-icon">!</span>
              <div>
                <strong>FIRST RECORDED FAILURE</strong>
                <p>
                  Step {replay.first_failure.sequence} · {replay.first_failure.name}
                  {' · '}{replay.first_failure.status}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedStep(replay.first_failure!.event_id)}
              >
                INSPECT FAILURE
              </button>
            </div>
          )}

          {!replay.trace_available && (
            <div className="replay-state">
              No persisted trace is available for this investigation.
            </div>
          )}

          {replay.trace_available && replay.steps.length === 0 && (
            <div className="replay-state">The trace contains no replayable events.</div>
          )}

          {replay.steps.length > 0 && (
            <div className="replay-workspace">
              <div className="replay-timeline">
                <div className="replay-section-label">
                  RECORDED EXECUTION <span>{replay.steps.length} EVENTS</span>
                </div>

                {replay.steps.map(step => (
                  <button
                    type="button"
                    key={step.event_id}
                    className={`replay-step ${selectedStep === step.event_id ? 'replay-step-selected' : ''}`}
                    onClick={() => setSelectedStep(step.event_id)}
                  >
                    <div className={`replay-step-marker ${statusClass(step.status)}`}>
                      {step.sequence}
                    </div>
                    <div className="replay-step-content">
                      <div className="replay-step-topline">
                        <strong>{step.name}</strong>
                        <span className={statusClass(step.status)}>{step.status}</span>
                      </div>
                      <div className="replay-step-meta">
                        <span>{step.event_type.replaceAll('_', ' ')}</span>
                        <span>{formatTimestamp(step.started_at)}</span>
                        <span>{formatDuration(step.duration_ms)}</span>
                      </div>
                    </div>
                  </button>
                ))}
              </div>

              <aside className="replay-inspector">
                <div className="replay-section-label">EVENT INSPECTOR</div>
                {selected ? (
                  <>
                    <div className="replay-inspector-title">
                      <span>{selected.event_type.replaceAll('_', ' ')}</span>
                      <h3>{selected.name}</h3>
                      <span className={statusClass(selected.status)}>{selected.status}</span>
                    </div>

                    <div className="replay-detail-row">
                      <span>SEQUENCE</span>
                      <strong>#{selected.sequence}</strong>
                    </div>
                    <div className="replay-detail-row">
                      <span>STARTED</span>
                      <strong>{formatTimestamp(selected.started_at)}</strong>
                    </div>
                    <div className="replay-detail-row">
                      <span>DURATION</span>
                      <strong>{formatDuration(selected.duration_ms)}</strong>
                    </div>
                    <div className="replay-detail-row">
                      <span>PARENT EVENT</span>
                      <strong>{selected.parent_event_id ?? 'ROOT'}</strong>
                    </div>

                    {Object.keys(selected.attributes).length > 0 && (
                      <div className="replay-detail-block">
                        <span>RECORDED ATTRIBUTES</span>
                        {Object.entries(selected.attributes).map(([key, value]) => (
                          <div className="replay-detail-row" key={key}>
                            <span>{key.replaceAll('_', ' ')}</span>
                            <strong>{String(value ?? '—')}</strong>
                          </div>
                        ))}
                      </div>
                    )}

                    {selected.tool && (
                      <div className="replay-detail-block">
                        <span>TOOL EXECUTION</span>
                        <div className="replay-detail-row">
                          <span>TOOL</span>
                          <strong>{selected.tool}</strong>
                        </div>
                        <div className="replay-detail-row">
                          <span>INPUT KEYS</span>
                          <strong>{selected.input?.argument_keys.join(', ') || 'None'}</strong>
                        </div>
                        {selected.input?.path && (
                          <div className="replay-detail-row">
                            <span>PATH</span>
                            <strong>{selected.input.path}</strong>
                          </div>
                        )}
                      </div>
                    )}

                    {selected.output && (
                      <div className="replay-detail-block">
                        <span>OUTPUT SUMMARY</span>
                        <div className="replay-detail-row">
                          <span>OUTCOME</span>
                          <strong>{selected.output.outcome ?? '—'}</strong>
                        </div>
                        {selected.output.path && (
                          <div className="replay-detail-row">
                            <span>FILE</span>
                            <strong>{selected.output.path}</strong>
                          </div>
                        )}
                        {selected.output.content_characters !== undefined && (
                          <div className="replay-detail-row">
                            <span>CONTENT CHARACTERS</span>
                            <strong>{selected.output.content_characters}</strong>
                          </div>
                        )}
                        {selected.output.file_count !== undefined && (
                          <div className="replay-detail-row">
                            <span>FILES</span>
                            <strong>{selected.output.file_count}</strong>
                          </div>
                        )}
                        {selected.output.match_count !== undefined && (
                          <div className="replay-detail-row">
                            <span>SEARCH MATCHES</span>
                            <strong>{selected.output.match_count}</strong>
                          </div>
                        )}
                        {selected.output.matches?.map((match, index) => (
                          <div className="replay-reference" key={`${match.path}:${match.line}:${index}`}>
                            {match.path}:{match.line}
                          </div>
                        ))}
                        {selected.output.error_present && (
                          <div className="replay-error-message">
                            Error details are intentionally omitted from replay.
                          </div>
                        )}
                      </div>
                    )}
                  </>
                ) : (
                  <div className="replay-state">Select an event to inspect its recorded details.</div>
                )}
              </aside>
            </div>
          )}

          <div className="replay-footer">
            <span>REPLAY SOURCE: PERSISTED TRACE + INVESTIGATION EVIDENCE</span>
            <span>AGENT RE-EXECUTED: NO</span>
          </div>
        </>
      )}
    </section>
  )
}
