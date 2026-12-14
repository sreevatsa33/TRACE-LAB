import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'

type HealthResponse = {
  status: string
  application: string
  provider: string
  sentry_enabled: boolean
}

type DashboardSummary = {
  total: number
  completed: number
  completed_with_fallback: number
  failed: number
  unknown: number
  success_rate: number
  severity_counts: {
    critical: number
    medium: number
    low: number
    unknown: number
  }
}

type InvestigationMetrics = {
  duration_seconds?: number
  model_calls?: number
  tool_calls?: number
  total_tokens?: number
}

type Investigation = {
  investigation_id: string
  created_at: string
  repository: string
  issue: string
  status: string
  severity: string
  report_preview: string
  metrics: InvestigationMetrics
}

type InvestigationList = {
  items: Investigation[]
  total: number
  limit: number
  offset: number
}

type InvestigationDetail = {
  investigation_id: string
  created_at: string
  repository: string
  issue: string
  result: {
    report?: string
    report_source?: string
    stop_reason?: string
    metrics?: InvestigationMetrics
  }
}

type TraceEvent = {
  event_id: string
  event_type: string
  name: string
  status: string
  started_at: string
  ended_at: string | null
  duration_ms: number | null
  attributes: Record<string, unknown>
}

type TraceResponse = {
  trace_id: string
  status: string
  started_at: string
  ended_at: string
  events: TraceEvent[]
}

type ApiState = 'checking' | 'online' | 'offline'

const API = '/api'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  })

  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`

    try {
      const body = await response.json()
      if (typeof body.detail === 'string') message = body.detail
    } catch {
      message = `Request failed with HTTP ${response.status}`
    }

    throw new Error(message)
  }

  return (await response.json()) as T
}

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString()
}

function formatDuration(value?: number): string {
  if (value === undefined || value === null) return '—'
  return `${value.toFixed(2)}s`
}

function formatNumber(value?: number): string {
  if (value === undefined || value === null) return '—'
  return value.toLocaleString()
}

function shortId(value: string): string {
  return value.length > 12 ? `${value.slice(0, 8)}…` : value
}

function statusLabel(status: string): string {
  return status.replaceAll('_', ' ').toUpperCase()
}

function App() {
  const [apiState, setApiState] = useState<ApiState>('checking')
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [investigations, setInvestigations] = useState<Investigation[]>([])
  const [total, setTotal] = useState(0)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<InvestigationDetail | null>(null)
  const [trace, setTrace] = useState<TraceResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)
  const [error, setError] = useState('')
  const [detailError, setDetailError] = useState('')
  const [launching, setLaunching] = useState(false)
  const [repositoryPath, setRepositoryPath] = useState('')
  const [issue, setIssue] = useState('')
  const [launchError, setLaunchError] = useState('')
  const [showLauncher, setShowLauncher] = useState(false)

  useEffect(() => {
    let active = true

    request<HealthResponse>('/health')
      .then((data) => {
        if (!active) return
        setHealth(data)
        setApiState('online')
      })
      .catch(() => {
        if (!active) return
        setApiState('offline')
      })

    return () => {
      active = false
    }
  }, [refreshKey])

  useEffect(() => {
    let active = true

    const load = async () => {
      setLoading(true)
      setError('')

      try {
        const params = new URLSearchParams({
          limit: '50',
          offset: '0',
        })

        if (search.trim()) params.set('search', search.trim())
        if (statusFilter !== 'all') params.set('status', statusFilter)

        const [dashboard, list] = await Promise.all([
          request<DashboardSummary>('/dashboard/summary'),
          request<InvestigationList>(`/investigations?${params.toString()}`),
        ])

        if (!active) return

        setSummary(dashboard)
        setInvestigations(list.items)
        setTotal(list.total)
      } catch (loadError) {
        if (!active) return
        setError(
          loadError instanceof Error
            ? loadError.message
            : 'Unable to load investigation data'
        )
      } finally {
        if (active) setLoading(false)
      }
    }

    load()

    return () => {
      active = false
    }
  }, [search, statusFilter, refreshKey])

    useEffect(() => {
    if (!selectedId) return

    let active = true

    const loadDetail = async () => {
      setDetailLoading(true)
      setDetailError('')
      setDetail(null)
      setTrace(null)

      try {
        const [investigation, traceData] = await Promise.all([
          request<InvestigationDetail>(`/investigations/${selectedId}`),
          request<TraceResponse>(`/investigations/${selectedId}/trace`),
        ])

        if (!active) return

        setDetail(investigation)
        setTrace(traceData)
      } catch (loadError) {
        if (!active) return
        setDetailError(
          loadError instanceof Error
            ? loadError.message
            : 'Unable to load investigation'
        )
      } finally {
        if (active) setDetailLoading(false)
      }
    }

    loadDetail()

    return () => {
      active = false
    }
  }, [selectedId])

  const refresh = () => {
    setRefreshKey((value) => value + 1)
  }

  const launchInvestigation = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setLaunching(true)
    setLaunchError('')

    try {
      const result = await request<{ investigation_id: string }>(
        '/investigations',
        {
          method: 'POST',
          body: JSON.stringify({
            repository_path: repositoryPath.trim(),
            issue: issue.trim(),
          }),
        }
      )

      setShowLauncher(false)
      setRepositoryPath('')
      setIssue('')
      setSelectedId(result.investigation_id)
      refresh()
    } catch (launchFailure) {
      setLaunchError(
        launchFailure instanceof Error
          ? launchFailure.message
          : 'Investigation could not be started'
      )
    } finally {
      setLaunching(false)
    }
  }

  const connectionLabel =
    apiState === 'online'
      ? 'OPERATIONAL'
      : apiState === 'offline'
        ? 'UNREACHABLE'
        : 'CONNECTING'

  return (
    <main className="workspace">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />

      <header className="topbar">
        <a className="brand" href="/" aria-label="TRACE LAB home">
          <span className="brand-mark">T<span>/</span>L</span>
          <span className="brand-name">TRACE<span>//</span>LAB</span>
        </a>

        <div className="topbar-right">
          <span className="environment-label">LOCAL ENVIRONMENT</span>
          <span className={`environment-dot ${apiState}`} />
          <button className="topbar-refresh" onClick={refresh} type="button">
            ↻ REFRESH
          </button>
        </div>
      </header>

      <section className="command-heading">
        <div>
          <div className="eyebrow">
            <span className="eyebrow-line" />
            AI AGENT RELIABILITY WORKBENCH
          </div>
          <h1>Incident <span className="accent-text">command</span> center.</h1>
          <p className="hero-description">
            Monitor investigations. Inspect execution evidence. Understand
            agent failures.
          </p>
        </div>

        <button
          className="primary-button launch-button"
          type="button"
          onClick={() => {
            setLaunchError('')
            setShowLauncher((value) => !value)
          }}
        >
          <span>+</span> NEW INVESTIGATION
        </button>
      </section>

      {apiState === 'offline' && (
        <div className="connection-banner">
          BACKEND UNREACHABLE — Start the TRACE-LAB API and refresh the workspace.
        </div>
      )}

      <section className="system-ribbon">
        <div className="system-ribbon-left">
          <span className={`status-pill ${apiState}`}>
            <span className="status-dot" />
            {connectionLabel}
          </span>
          <span className="ribbon-divider" />
          <span>PROVIDER <strong>{health?.provider?.toUpperCase() ?? '—'}</strong></span>
          <span className="ribbon-divider" />
          <span>SENTRY <strong>{health ? health.sentry_enabled ? 'ENABLED' : 'DISABLED' : '—'}</strong></span>
        </div>
        <span className="system-version">TRACE ENGINE / 0.4.0</span>
      </section>

      {showLauncher && (
        <section className="launcher-panel">
          <div className="section-heading">
            <div>
              <span className="section-index">01 / NEW OPERATION</span>
              <h2>Launch investigation</h2>
            </div>
            <button
              className="quiet-button"
              type="button"
              onClick={() => setShowLauncher(false)}
            >
              CLOSE ×
            </button>
          </div>

          <form className="launch-form" onSubmit={launchInvestigation}>
            <label>
              <span>REPOSITORY PATH</span>
              <input
                value={repositoryPath}
                onChange={(event) => setRepositoryPath(event.target.value)}
                placeholder="/absolute/path/to/repository"
                required
                maxLength={1000}
              />
            </label>

            <label>
              <span>REPORTED ISSUE</span>
              <textarea
                value={issue}
                onChange={(event) => setIssue(event.target.value)}
                placeholder="Describe the bug, failure, or unexpected behaviour..."
                required
                minLength={5}
                maxLength={5000}
                rows={4}
              />
            </label>

            {launchError && <p className="form-error">{launchError}</p>}

            <div className="form-footer">
              <span>Analysis runs against the configured model provider.</span>
              <button
                className="primary-button"
                type="submit"
                disabled={launching || apiState !== 'online'}
              >
                {launching ? 'INVESTIGATION RUNNING…' : 'START INVESTIGATION →'}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="overview-section">
        <div className="section-heading">
          <div>
            <span className="section-index">02 / OPERATIONS</span>
            <h2>System overview</h2>
          </div>
          <span className="section-note">LIVE DATABASE AGGREGATES</span>
        </div>

        <div className="metric-grid">
          <article className="metric-card">
            <span className="metric-label">TOTAL INVESTIGATIONS</span>
            <strong>{summary ? formatNumber(summary.total) : '—'}</strong>
            <span className="metric-foot">Recorded executions</span>
          </article>

          <article className="metric-card">
            <span className="metric-label">COMPLETED</span>
            <strong className="metric-green">
              {summary ? formatNumber(summary.completed) : '—'}
            </strong>
            <span className="metric-foot">Model-authored completion</span>
          </article>

          <article className="metric-card">
            <span className="metric-label">FAILED</span>
            <strong className="metric-red">
              {summary ? formatNumber(summary.failed) : '—'}
            </strong>
            <span className="metric-foot">Failed trace outcomes</span>
          </article>

          <article className="metric-card">
            <span className="metric-label">COMPLETION RATE</span>
            <strong>{summary ? `${summary.success_rate}%` : '—'}</strong>
            <span className="metric-foot">Completed / all records</span>
          </article>
        </div>
      </section>

      <section className="severity-section">
        <div className="section-heading compact-heading">
          <div>
            <span className="section-index">03 / SEVERITY DISTRIBUTION</span>
            <h2>Execution outcomes</h2>
          </div>
          <span className="section-note">BASED ON ROOT TRACE STATUS</span>
        </div>

        <div className="severity-grid">
          <div className="severity-item">
            <span className="severity-indicator critical" />
            <div>
              <strong>{summary?.severity_counts.critical ?? '—'}</strong>
              <span>CRITICAL</span>
            </div>
          </div>
          <div className="severity-item">
            <span className="severity-indicator medium" />
            <div>
              <strong>{summary?.severity_counts.medium ?? '—'}</strong>
              <span>FALLBACK</span>
            </div>
          </div>
          <div className="severity-item">
            <span className="severity-indicator low" />
            <div>
              <strong>{summary?.severity_counts.low ?? '—'}</strong>
              <span>COMPLETED</span>
            </div>
          </div>
          <div className="severity-item">
            <span className="severity-indicator unknown" />
            <div>
              <strong>{summary?.severity_counts.unknown ?? '—'}</strong>
              <span>UNKNOWN</span>
            </div>
          </div>
        </div>
      </section>

      <section className="investigations-section">
        <div className="section-heading">
          <div>
            <span className="section-index">04 / INVESTIGATION QUEUE</span>
            <h2>Recent investigations <span className="count-label">{total}</span></h2>
          </div>
          <span className="section-note">LATEST FIRST</span>
        </div>

        <div className="queue-controls">
          <div className="search-field">
            <span>⌕</span>
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search repository, issue, or ID..."
              aria-label="Search investigations"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
            aria-label="Filter by status"
          >
            <option value="all">ALL STATUSES</option>
            <option value="completed">COMPLETED</option>
            <option value="completed_with_fallback">FALLBACK</option>
            <option value="failed">FAILED</option>
            <option value="unknown">UNKNOWN</option>
          </select>
        </div>

        {error && <div className="inline-error">{error}</div>}

        {loading ? (
          <div className="empty-state">LOADING INVESTIGATION RECORDS…</div>
        ) : investigations.length === 0 ? (
          <div className="empty-state">
            <span className="empty-mark">∅</span>
            <strong>NO INVESTIGATIONS FOUND</strong>
            <p>
              {search || statusFilter !== 'all'
                ? 'Try changing your search or status filter.'
                : 'Launch your first investigation to populate the command centre.'}
            </p>
            {!search && statusFilter === 'all' && (
              <button
                className="primary-button"
                type="button"
                onClick={() => setShowLauncher(true)}
              >
                START FIRST INVESTIGATION →
              </button>
            )}
          </div>
        ) : (
          <div className="investigation-list">
            {investigations.map((item) => (
              <button
                className={`investigation-row ${selectedId === item.investigation_id ? 'selected' : ''}`}
                key={item.investigation_id}
                type="button"
                onClick={() => setSelectedId(item.investigation_id)}
              >
                <span className={`row-severity ${item.severity}`} />
                <span className="row-main">
                  <strong>{item.issue}</strong>
                  <span className="row-repository">{item.repository}</span>
                  <span className="row-id">
                    {shortId(item.investigation_id)} · {formatDate(item.created_at)}
                  </span>
                </span>
                <span className="row-metrics">
                  <span>{formatDuration(item.metrics.duration_seconds)}</span>
                  <span>{formatNumber(item.metrics.tool_calls)} TOOL CALLS</span>
                </span>
                <span className={`row-status ${item.status}`}>
                  {statusLabel(item.status)}
                </span>
                <span className="row-arrow">↗</span>
              </button>
            ))}
          </div>
        )}
      </section>

      {selectedId && (
        <section className="inspector-section">
          <div className="section-heading">
            <div>
              <span className="section-index">05 / INVESTIGATION INSPECTOR</span>
              <h2>Execution record</h2>
            </div>
            <button
              className="quiet-button"
              type="button"
              onClick={() => setSelectedId(null)}
            >
              CLOSE ×
            </button>
          </div>

          {detailLoading ? (
            <div className="empty-state">LOADING INVESTIGATION DETAIL…</div>
          ) : detailError ? (
            <div className="inline-error">{detailError}</div>
          ) : detail && (
            <>
              <div className="detail-meta">
                <div>
                  <span>INVESTIGATION ID</span>
                  <strong>{detail.investigation_id}</strong>
                </div>
                <div>
                  <span>CREATED</span>
                  <strong>{formatDate(detail.created_at)}</strong>
                </div>
                <div>
                  <span>REPOSITORY</span>
                  <strong>{detail.repository}</strong>
                </div>
              </div>

              <div className="detail-issue">
                <span>REPORTED ISSUE</span>
                <p>{detail.issue}</p>
              </div>

              <div className="detail-metrics">
                <div>
                  <span>DURATION</span>
                  <strong>{formatDuration(detail.result.metrics?.duration_seconds)}</strong>
                </div>
                <div>
                  <span>MODEL CALLS</span>
                  <strong>{formatNumber(detail.result.metrics?.model_calls)}</strong>
                </div>
                <div>
                  <span>TOOL CALLS</span>
                  <strong>{formatNumber(detail.result.metrics?.tool_calls)}</strong>
                </div>
                <div>
                  <span>TOTAL TOKENS</span>
                  <strong>{formatNumber(detail.result.metrics?.total_tokens)}</strong>
                </div>
              </div>

              <div className="report-panel">
                <div className="subsection-heading">
                  <span>INVESTIGATION REPORT</span>
                  <span>{detail.result.report_source?.toUpperCase() ?? 'REPORT'}</span>
                </div>
                <pre className="report-content">
                  {detail.result.report || 'No report was recorded.'}
                </pre>
              </div>

              <div className="trace-panel">
                <div className="subsection-heading">
                  <span>EXECUTION TRACE</span>
                  <span>{trace ? `${trace.events.length} EVENTS` : 'UNAVAILABLE'}</span>
                </div>

                {trace && trace.events.length > 0 ? (
                  <div className="trace-events">
                    {trace.events.map((event, index) => (
                      <article className="trace-event" key={event.event_id}>
                        <span className="trace-index">
                          {String(index + 1).padStart(2, '0')}
                        </span>
                        <span className={`trace-event-dot ${event.status}`} />
                        <div className="trace-event-main">
                          <strong>{event.name}</strong>
                          <span>
                            {event.event_type.replaceAll('_', ' ')} · {formatDate(event.started_at)}
                          </span>
                        </div>
                        <span className={`trace-event-status ${event.status}`}>
                          {event.status.toUpperCase()}
                        </span>
                        <span className="trace-duration">
                          {event.duration_ms === null
                            ? '—'
                            : `${event.duration_ms.toFixed(1)} ms`}
                        </span>
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="trace-unavailable">
                    No persisted trace is available for this investigation.
                  </p>
                )}
              </div>
            </>
          )}
        </section>
      )}

      <footer className="footer">
        <span>TRACE//LAB <span className="footer-muted">— RELIABILITY THROUGH EVIDENCE</span></span>
        <span>DAY 06 / INCIDENT COMMAND CENTER</span>
      </footer>
    </main>
  )
}

export default App