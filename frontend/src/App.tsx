import InvestigationReports from "./InvestigationReports";
import ReliabilityFingerprint from "./ReliabilityFingerprint";
import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import EvidenceGraph from './EvidenceGraph'
import './App.css'
import './christmas.css'
import IncidentReplay from './IncidentReplay'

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
  severity_counts: { critical: number; medium: number; low: number; unknown: number }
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
type InvestigationList = { items: Investigation[]; total: number; limit: number; offset: number }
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
  parent_event_id: string | null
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
  root_event_id: string
  status: string
  started_at: string
  ended_at: string | null
  events: TraceEvent[]
}
type TraceTreeNode = TraceEvent & { children: TraceTreeNode[] }
type FailureAutopsy = {
  classification: string
  severity: string
  title: string
  summary: string
  recovered: boolean
  root_status: string
  stop_reason: string
  report_source: string
  primary_failure: {
    stage?: string
    category?: string
    error_type?: string
    tool?: string
    stop_reason?: string
  } | null
  failed_events: {
    event_id: string | null
    event_type: string
    name: string
    status: string
    started_at: string | null
    duration_ms: number | null
    error_type?: string
    failure_category?: string
  }[]
  recommended_actions: string[]
}
type ApiState = 'checking' | 'online' | 'offline'

const API = '/api'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options?.headers },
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

function buildTraceTree(events: TraceEvent[]): TraceTreeNode[] {
  const nodes = new Map<string, TraceTreeNode>()
  for (const event of events) nodes.set(event.event_id, { ...event, children: [] })
  const roots: TraceTreeNode[] = []
  for (const event of events) {
    const node = nodes.get(event.event_id)
    if (!node) continue
    const parent = event.parent_event_id ? nodes.get(event.parent_event_id) : undefined
    if (parent && parent.event_id !== node.event_id) parent.children.push(node)
    else roots.push(node)
  }
  return roots
}

function getSafeTraceAttributes(event: TraceEvent): [string, string][] {
  const allowedKeys: Record<string, string[]> = {
    model_call: ['round', 'prompt_tokens', 'completion_tokens', 'tool_call_count'],
    tool_call: ['cached', 'match_count', 'file_count', 'content_characters', 'truncated', 'result_status'],
    report: ['report_source', 'stop_reason', 'report_length'],
    investigation: ['report_source', 'stop_reason'],
  }
  const allowed = allowedKeys[event.event_type] ?? []
  return Object.entries(event.attributes)
    .filter(([key, value]) =>
      allowed.includes(key) &&
      (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean')
    )
    .map(([key, value]) => [key.replaceAll('_', ' '), String(value)])
}

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString()
}
function formatDuration(value?: number): string {
  return value === undefined || value === null ? '—' : `${value.toFixed(2)}s`
}
function formatNumber(value?: number): string {
  return value === undefined || value === null ? '—' : value.toLocaleString()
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
  const [autopsy, setAutopsy] = useState<FailureAutopsy | null>(null)
  const [autopsyError, setAutopsyError] = useState('')
  const [expandedTraceEvents, setExpandedTraceEvents] = useState<Set<string>>(new Set())
  const [selectedTraceEvent, setSelectedTraceEvent] = useState<string | null>(null)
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
        if (active) setApiState('offline')
      })
    return () => { active = false }
  }, [refreshKey])

  useEffect(() => {
    let active = true
    const load = async () => {
      setLoading(true)
      setError('')
      try {
        const params = new URLSearchParams({ limit: '50', offset: '0' })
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
        if (active) setError(loadError instanceof Error ? loadError.message : 'Unable to load investigation data')
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => { active = false }
  }, [search, statusFilter, refreshKey])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    const loadDetail = async () => {
      setDetailLoading(true)
      setDetailError('')
      setDetail(null)
      setTrace(null)
      setAutopsy(null)
      setAutopsyError('')
      setSelectedTraceEvent(null)
      setExpandedTraceEvents(new Set())
      try {
        const [investigation, traceData, autopsyData] = await Promise.all([
          request<InvestigationDetail>(`/investigations/${selectedId}`),
          request<TraceResponse>(`/investigations/${selectedId}/trace`),
          request<FailureAutopsy>(`/investigations/${selectedId}/autopsy`),
        ])
        if (!active) return
        setDetail(investigation)
        setTrace(traceData)
        setAutopsy(autopsyData)
        setSelectedTraceEvent(traceData.root_event_id)
        setExpandedTraceEvents(new Set([traceData.root_event_id]))
      } catch (loadError) {
        if (active) {
          setDetailError(loadError instanceof Error ? loadError.message : 'Unable to load investigation')
          setAutopsyError('Unable to load failure analysis.')
        }
      } finally {
        if (active) setDetailLoading(false)
      }
    }
    loadDetail()
    return () => { active = false }
  }, [selectedId])

  const refresh = () => setRefreshKey((value) => value + 1)

  const launchInvestigation = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setLaunching(true)
    setLaunchError('')
    try {
      const result = await request<{ investigation_id: string }>('/investigations', {
        method: 'POST',
        body: JSON.stringify({ repository_path: repositoryPath.trim(), issue: issue.trim() }),
      })
      setShowLauncher(false)
      setRepositoryPath('')
      setIssue('')
      setSelectedId(result.investigation_id)
      refresh()
    } catch (launchFailure) {
      setLaunchError(launchFailure instanceof Error ? launchFailure.message : 'Investigation could not be started')
    } finally {
      setLaunching(false)
    }
  }

  const traceTree = trace ? buildTraceTree(trace.events) : []
  const connectionLabel = apiState === 'online' ? 'OPERATIONAL' : apiState === 'offline' ? 'UNREACHABLE' : 'CONNECTING'

  const renderTraceNode = (node: TraceTreeNode, depth = 0): ReactNode => {
    const expanded = expandedTraceEvents.has(node.event_id)
    const selected = selectedTraceEvent === node.event_id
    const index = trace?.events.findIndex((event) => event.event_id === node.event_id) ?? 0
    return (
      <div className="trace-tree-node" key={node.event_id}>
        <div className="trace-tree-row" style={{ paddingLeft: `${depth * 22}px` }}>
          {node.children.length > 0 ? (
            <button
              className="trace-tree-toggle"
              type="button"
              aria-label={expanded ? 'Collapse events' : 'Expand events'}
              aria-expanded={expanded}
              onClick={() => setExpandedTraceEvents((current) => {
                const next = new Set(current)
                if (next.has(node.event_id)) next.delete(node.event_id)
                else next.add(node.event_id)
                return next
              })}
            >
              {expanded ? '−' : '+'}
            </button>
          ) : <span className="trace-tree-spacer" />}
          <button
            className={`trace-event trace-event-select ${selected ? 'selected' : ''}`}
            type="button"
            onClick={() => setSelectedTraceEvent(node.event_id)}
          >
            <span className="trace-index">{String(index + 1).padStart(2, '0')}</span>
            <span className={`trace-event-dot ${node.status}`} />
            <span className="trace-event-main">
              <strong>{node.name}</strong>
              <span>{node.event_type.replaceAll('_', ' ')} · {formatDate(node.started_at)}</span>
            </span>
            <span className={`trace-event-status ${node.status}`}>{node.status.toUpperCase()}</span>
            <span className="trace-duration">{node.duration_ms === null ? '—' : `${node.duration_ms.toFixed(1)} ms`}</span>
          </button>
        </div>
        {expanded && node.children.length > 0 && (
          <div className="trace-tree-children">
            {node.children.map((child) => renderTraceNode(child, depth + 1))}
          </div>
        )}
      </div>
    )
  }

  const selectedTraceEventData = trace?.events.find((event) => event.event_id === selectedTraceEvent)
  const traceBounds = trace?.events.reduce(
    (bounds, event) => {
      const start = new Date(event.started_at).getTime()
      const end = event.ended_at ? new Date(event.ended_at).getTime() : Number.NaN
      if (Number.isFinite(start)) bounds.start = Math.min(bounds.start, start)
      if (Number.isFinite(end)) bounds.end = Math.max(bounds.end, end)
      return bounds
    },
    { start: Number.POSITIVE_INFINITY, end: Number.NEGATIVE_INFINITY },
  )
  const traceRange = traceBounds && Number.isFinite(traceBounds.start) &&
    Number.isFinite(traceBounds.end) && traceBounds.end > traceBounds.start
    ? traceBounds.end - traceBounds.start
    : 0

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
          <button className="topbar-refresh" onClick={refresh} type="button">↻ REFRESH</button>
        </div>
      </header>

      <section className="command-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-line" />AI AGENT RELIABILITY WORKBENCH</div>
          <h1>Incident <span className="accent-text">command</span> center.</h1>
          <p className="hero-description">Monitor investigations. Inspect execution evidence. Understand agent failures.</p>
        </div>
        <button className="primary-button launch-button" type="button" onClick={() => {
          setLaunchError('')
          setShowLauncher((value) => !value)
        }}>
          <span>+</span> NEW INVESTIGATION
        </button>
      </section>

      {apiState === 'offline' && <div className="connection-banner">BACKEND UNREACHABLE — Start the TRACE-LAB API and refresh the workspace.</div>}

      <section className="system-ribbon">
        <div className="system-ribbon-left">
          <span className={`status-pill ${apiState}`}><span className="status-dot" />{connectionLabel}</span>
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
            <div><span className="section-index">01 / NEW OPERATION</span><h2>Launch investigation</h2></div>
            <button className="quiet-button" type="button" onClick={() => setShowLauncher(false)}>CLOSE ×</button>
          </div>
          <form className="launch-form" onSubmit={launchInvestigation}>
            <label>
              <span>REPOSITORY PATH</span>
              <input value={repositoryPath} onChange={(event) => setRepositoryPath(event.target.value)} placeholder="/absolute/path/to/repository" required maxLength={1000} />
            </label>
            <label>
              <span>REPORTED ISSUE</span>
              <textarea value={issue} onChange={(event) => setIssue(event.target.value)} placeholder="Describe the bug, failure, or unexpected behaviour..." required minLength={5} maxLength={5000} rows={4} />
            </label>
            {launchError && <p className="form-error">{launchError}</p>}
            <div className="form-footer">
              <span>Analysis runs against the configured model provider.</span>
              <button className="primary-button" type="submit" disabled={launching || apiState !== 'online'}>
                {launching ? 'INVESTIGATION RUNNING…' : 'START INVESTIGATION →'}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="overview-section">
        <div className="section-heading">
          <div><span className="section-index">02 / OPERATIONS</span><h2>System overview</h2></div>
          <span className="section-note">LIVE DATABASE AGGREGATES</span>
        </div>
        <div className="metric-grid">
          <article className="metric-card"><span className="metric-label">TOTAL INVESTIGATIONS</span><strong>{summary ? formatNumber(summary.total) : '—'}</strong><span className="metric-foot">Recorded executions</span></article>
          <article className="metric-card"><span className="metric-label">COMPLETED</span><strong className="metric-green">{summary ? formatNumber(summary.completed) : '—'}</strong><span className="metric-foot">Model-authored completion</span></article>
          <article className="metric-card"><span className="metric-label">FAILED</span><strong className="metric-red">{summary ? formatNumber(summary.failed) : '—'}</strong><span className="metric-foot">Failed trace outcomes</span></article>
          <article className="metric-card"><span className="metric-label">COMPLETION RATE</span><strong>{summary ? `${summary.success_rate}%` : '—'}</strong><span className="metric-foot">Completed / all records</span></article>
        </div>
      </section>

      <section className="severity-section">
        <div className="section-heading compact-heading">
          <div><span className="section-index">03 / SEVERITY DISTRIBUTION</span><h2>Execution outcomes</h2></div>
          <span className="section-note">BASED ON ROOT TRACE STATUS</span>
        </div>
        <div className="severity-grid">
          <div className="severity-item"><span className="severity-indicator critical" /><div><strong>{summary?.severity_counts.critical ?? '—'}</strong><span>CRITICAL</span></div></div>
          <div className="severity-item"><span className="severity-indicator medium" /><div><strong>{summary?.severity_counts.medium ?? '—'}</strong><span>FALLBACK</span></div></div>
          <div className="severity-item"><span className="severity-indicator low" /><div><strong>{summary?.severity_counts.low ?? '—'}</strong><span>COMPLETED</span></div></div>
          <div className="severity-item"><span className="severity-indicator unknown" /><div><strong>{summary?.severity_counts.unknown ?? '—'}</strong><span>UNKNOWN</span></div></div>
        </div>
      </section>

      <section className="investigations-section">
        <div className="section-heading">
          <div><span className="section-index">04 / INVESTIGATION QUEUE</span><h2>Recent investigations <span className="count-label">{total}</span></h2></div>
          <span className="section-note">LATEST FIRST</span>
        </div>
        <div className="queue-controls">
          <div className="search-field"><span>⌕</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search repository, issue, or ID..." aria-label="Search investigations" /></div>
          <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Filter by status">
            <option value="all">ALL STATUSES</option><option value="completed">COMPLETED</option><option value="completed_with_fallback">FALLBACK</option><option value="failed">FAILED</option><option value="unknown">UNKNOWN</option>
          </select>
        </div>
        {error && <div className="inline-error">{error}</div>}
        {loading ? <div className="empty-state">LOADING INVESTIGATION RECORDS…</div> : investigations.length === 0 ? (
          <div className="empty-state">
            <span className="empty-mark">∅</span><strong>NO INVESTIGATIONS FOUND</strong>
            <p>{search || statusFilter !== 'all' ? 'Try changing your search or status filter.' : 'Launch your first investigation to populate the command centre.'}</p>
            {!search && statusFilter === 'all' && <button className="primary-button" type="button" onClick={() => setShowLauncher(true)}>START FIRST INVESTIGATION →</button>}
          </div>
        ) : (
          <div className="investigation-list">
            {investigations.map((item) => (
              <button className={`investigation-row ${selectedId === item.investigation_id ? 'selected' : ''}`} key={item.investigation_id} type="button" onClick={() => setSelectedId(item.investigation_id)}>
                <span className={`row-severity ${item.severity}`} />
                <span className="row-main"><strong>{item.issue}</strong><span className="row-repository">{item.repository}</span><span className="row-id">{shortId(item.investigation_id)} · {formatDate(item.created_at)}</span></span>
                <span className="row-metrics"><span>{formatDuration(item.metrics.duration_seconds)}</span><span>{formatNumber(item.metrics.tool_calls)} TOOL CALLS</span></span>
                <span className={`row-status ${item.status}`}>{statusLabel(item.status)}</span><span className="row-arrow">↗</span>
              </button>
            ))}
          </div>
        )}
      </section>

      {selectedId && (
        <section className="inspector-section">
          <div className="section-heading">
            <div><span className="section-index">05 / INVESTIGATION INSPECTOR</span><h2>Execution record</h2></div>
            <button className="quiet-button" type="button" onClick={() => setSelectedId(null)}>CLOSE ×</button>
          </div>
          {detailLoading ? <div className="empty-state">LOADING INVESTIGATION DETAIL…</div> : detailError ? <div className="inline-error">{detailError}</div> : detail && (
            <>
              <div className="detail-meta">
                <div><span>INVESTIGATION ID</span><strong>{detail.investigation_id}</strong></div>
                <div><span>CREATED</span><strong>{formatDate(detail.created_at)}</strong></div>
                <div><span>REPOSITORY</span><strong>{detail.repository}</strong></div>
              </div>
              <div className="detail-issue"><span>REPORTED ISSUE</span><p>{detail.issue}</p></div>

              <section className="autopsy-panel">
                <div className="subsection-heading">
                  <span>FAILURE AUTOPSY</span>
                  <span>{autopsy ? statusLabel(autopsy.classification) : 'ANALYSIS'}</span>
                </div>

                {autopsyError ? (
                  <p className="trace-unavailable">{autopsyError}</p>
                ) : !autopsy ? (
                  <p className="trace-unavailable">Loading failure analysis…</p>
                ) : (
                  <>
                    <div className="autopsy-overview">
                      <div className="autopsy-title-row">
                        <div>
                          <span className="autopsy-kicker">PRIMARY ASSESSMENT</span>
                          <h3>{autopsy.title}</h3>
                        </div>
                        <span className={`autopsy-severity ${autopsy.severity}`}>
                          {autopsy.severity.toUpperCase()}
                        </span>
                      </div>
                      <p className="autopsy-summary">{autopsy.summary}</p>
                      <div className="autopsy-facts">
                        <div>
                          <span>ROOT TRACE</span>
                          <strong>{statusLabel(autopsy.root_status)}</strong>
                        </div>
                        <div>
                          <span>RECOVERY</span>
                          <strong>{autopsy.recovered ? 'RECOVERED' : 'NOT RECOVERED'}</strong>
                        </div>
                        <div>
                          <span>STOP REASON</span>
                          <strong>{statusLabel(autopsy.stop_reason)}</strong>
                        </div>
                        <div>
                          <span>REPORT SOURCE</span>
                          <strong>{autopsy.report_source.toUpperCase()}</strong>
                        </div>
                      </div>
                    </div>

                    {autopsy.primary_failure && (
                      <div className="autopsy-block">
                        <span className="autopsy-kicker">PRIMARY FAILURE</span>
                        <div className="autopsy-facts">
                          <div>
                            <span>STAGE</span>
                            <strong>{autopsy.primary_failure.stage || '—'}</strong>
                          </div>
                          <div>
                            <span>CATEGORY</span>
                            <strong>{autopsy.primary_failure.category || '—'}</strong>
                          </div>
                          {autopsy.primary_failure.error_type && (
                            <div>
                              <span>ERROR TYPE</span>
                              <strong>{autopsy.primary_failure.error_type}</strong>
                            </div>
                          )}
                          {autopsy.primary_failure.tool && (
                            <div>
                              <span>TOOL</span>
                              <strong>{autopsy.primary_failure.tool}</strong>
                            </div>
                          )}
                        </div>
                      </div>
                    )}

                    <div className="autopsy-block">
                      <div className="subsection-heading">
                        <span>FAILED TRACE EVENTS</span>
                        <span>{autopsy.failed_events.length} RECORDED</span>
                      </div>
                      {autopsy.failed_events.length === 0 ? (
                        <p className="trace-unavailable">No failed trace events were recorded.</p>
                      ) : (
                        <div className="autopsy-failure-list">
                          {autopsy.failed_events.map((event, index) => (
                            <div className="autopsy-failure-row" key={event.event_id || `${event.name}-${index}`}>
                              <span className="trace-event-dot error" />
                              <div>
                                <strong>{event.name}</strong>
                                <span>{event.event_type.replaceAll('_', ' ')} · {event.error_type || event.failure_category || 'Execution error'}</span>
                              </div>
                              <span className="trace-event-status error">ERROR</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div className="autopsy-block">
                      <span className="autopsy-kicker">RECOMMENDED RECOVERY ACTIONS</span>
                      {autopsy.recommended_actions.length > 0 ? (
                        <ol className="autopsy-actions">
                          {autopsy.recommended_actions.map((action, index) => (
                            <li key={`${index}-${action}`}>{action}</li>
                          ))}
                        </ol>
                      ) : (
                        <p className="trace-unavailable">No recovery actions are required for this execution.</p>
                      )}
                    </div>

                    <p className="autopsy-disclaimer">
                      This assessment is derived from recorded execution events and status metadata.
                      It does not independently establish the underlying code-level root cause.
                    </p>
                  </>
                )}
              </section>

              <div className="detail-metrics">
                <div><span>DURATION</span><strong>{formatDuration(detail.result.metrics?.duration_seconds)}</strong></div>
                <div><span>MODEL CALLS</span><strong>{formatNumber(detail.result.metrics?.model_calls)}</strong></div>
                <div><span>TOOL CALLS</span><strong>{formatNumber(detail.result.metrics?.tool_calls)}</strong></div>
                <div><span>TOTAL TOKENS</span><strong>{formatNumber(detail.result.metrics?.total_tokens)}</strong></div>
              </div>

              <IncidentReplay investigationId={selectedId} />

      <EvidenceGraph investigationId={selectedId} />

              <div className="report-panel">
                <div className="subsection-heading"><span>INVESTIGATION REPORT</span><span>{detail.result.report_source?.toUpperCase() ?? 'REPORT'}</span></div>
                <pre className="report-content">{detail.result.report || 'No report was recorded.'}</pre>
              </div>

              <div className="trace-panel">
                <div className="subsection-heading"><span>EXECUTION TIMELINE</span><span>{trace ? `${trace.events.length} EVENTS` : 'UNAVAILABLE'}</span></div>
                {trace && trace.events.length > 0 ? (
                  <>
                    <div className="trace-events">{traceTree.map((node) => renderTraceNode(node))}</div>

                    {traceRange > 0 && (
                      <div className="trace-waterfall">
                        <div className="subsection-heading"><span>EXECUTION WATERFALL</span><span>RELATIVE TO FIRST RECORDED EVENT</span></div>
                        {trace.events.map((event) => {
                          const start = new Date(event.started_at).getTime()
                          const end = event.ended_at ? new Date(event.ended_at).getTime() : Number.NaN
                          if (!Number.isFinite(start) || !Number.isFinite(end) || end < start) return null
                          const left = ((start - traceBounds!.start) / traceRange) * 100
                          const width = ((end - start) / traceRange) * 100
                          return (
                            <div className="trace-waterfall-row" key={event.event_id}>
                              <span className="trace-waterfall-name">{event.name}</span>
                              <div className="trace-waterfall-track">
                                <span className={`trace-waterfall-bar ${event.status}`} style={{ left: `${left}%`, width: `${Math.max(width, 0.25)}%` }} />
                              </div>
                              <span className="trace-waterfall-duration">{event.duration_ms === null ? '—' : `${event.duration_ms.toFixed(1)} ms`}</span>
                            </div>
                          )
                        })}
                      </div>
                    )}

                    {selectedTraceEventData && (
                      <div className="trace-event-inspector">
                        <div className="subsection-heading"><span>EVENT INSPECTOR</span><span>{selectedTraceEventData.event_type.toUpperCase()}</span></div>
                        <div className="trace-inspector-grid">
                          <div><span>EVENT</span><strong>{selectedTraceEventData.name}</strong></div>
                          <div><span>STATUS</span><strong>{statusLabel(selectedTraceEventData.status)}</strong></div>
                          <div><span>STARTED</span><strong>{formatDate(selectedTraceEventData.started_at)}</strong></div>
                          <div><span>ENDED</span><strong>{selectedTraceEventData.ended_at ? formatDate(selectedTraceEventData.ended_at) : 'INCOMPLETE'}</strong></div>
                          <div><span>DURATION</span><strong>{selectedTraceEventData.duration_ms === null ? '—' : `${selectedTraceEventData.duration_ms.toFixed(2)} ms`}</strong></div>
                        </div>
                        {getSafeTraceAttributes(selectedTraceEventData).length > 0 && (
                          <div className="trace-inspector-attributes">
                            <span className="trace-inspector-label">RECORDED ATTRIBUTES</span>
                            <div className="trace-inspector-grid">
                              {getSafeTraceAttributes(selectedTraceEventData).map(([key, value]) => <div key={key}><span>{key.toUpperCase()}</span><strong>{value}</strong></div>)}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </>
                ) : <p className="trace-unavailable">No persisted trace is available for this investigation.</p>}
              </div>
            </>
          )}
        </section>
      )}

      <footer className="footer">
        <span>TRACE//LAB <span className="footer-muted">— RELIABILITY THROUGH EVIDENCE</span></span>
        <span>DAY 09 / FAILURE AUTOPSY</span>
      </footer>
    
<ReliabilityFingerprint />

<InvestigationReports />
</main>
  )
}

export default App
