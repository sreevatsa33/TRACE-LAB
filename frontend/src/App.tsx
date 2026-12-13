import { useEffect, useState } from 'react'
import './App.css'

type HealthResponse = {
  status: string
  application: string
  provider: string
  sentry_enabled: boolean
}

type ApiState =
  | { status: 'checking' }
  | { status: 'online'; data: HealthResponse }
  | { status: 'offline'; message: string }

async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch('/api/health')

  if (!response.ok) {
    throw new Error(`Backend returned HTTP ${response.status}`)
  }

  return (await response.json()) as HealthResponse
}

function App() {
  const [apiState, setApiState] = useState<ApiState>({ status: 'checking' })
  const [lastChecked, setLastChecked] = useState<string | null>(null)

  useEffect(() => {
    let active = true

    fetchHealth()
      .then((data) => {
        if (!active) return
        setApiState({ status: 'online', data })
        setLastChecked(new Date().toLocaleTimeString())
      })
      .catch((error: unknown) => {
        if (!active) return
        setApiState({
          status: 'offline',
          message: error instanceof Error ? error.message : 'Unable to reach backend',
        })
        setLastChecked(new Date().toLocaleTimeString())
      })

    return () => {
      active = false
    }
  }, [])

  const handleRecheck = () => {
    setApiState({ status: 'checking' })

    fetchHealth()
      .then((data) => {
        setApiState({ status: 'online', data })
        setLastChecked(new Date().toLocaleTimeString())
      })
      .catch((error: unknown) => {
        setApiState({
          status: 'offline',
          message: error instanceof Error ? error.message : 'Unable to reach backend',
        })
        setLastChecked(new Date().toLocaleTimeString())
      })
  }

  const connectionLabel =
    apiState.status === 'online'
      ? 'OPERATIONAL'
      : apiState.status === 'offline'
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
          <span className="environment-dot" />
        </div>
      </header>

      <section className="hero">
        <div className="eyebrow">
          <span className="eyebrow-line" />
          AI AGENT RELIABILITY WORKBENCH
        </div>
        <h1>
          Every failure
          <br />
          leaves a <span className="accent-text">trace.</span>
        </h1>
        <p className="hero-description">
          Investigate agent executions. Reconstruct tool activity. Separate
          evidence from assumption.
        </p>
        <div className="hero-meta">
          <span>TRACE ENGINE</span>
          <span className="meta-divider" />
          <span>LOCAL-FIRST</span>
          <span className="meta-divider" />
          <span>INVESTIGATION SYSTEM</span>
        </div>
      </section>

      <section className="system-panel" aria-label="System status">
        <div className="panel-heading">
          <div>
            <span className="section-index">01 / SYSTEM</span>
            <h2>Environment status</h2>
          </div>
          <span className={`status-pill ${apiState.status}`}>
            <span className="status-dot" />
            {connectionLabel}
          </span>
        </div>

        <div className="status-grid">
          <div className="status-item">
            <span className="status-label">APPLICATION</span>
            <strong>{apiState.status === 'online' ? apiState.data.application : 'TRACE-LAB'}</strong>
            <span className="status-detail">Investigation backend</span>
          </div>
          <div className="status-item">
            <span className="status-label">MODEL PROVIDER</span>
            <strong>{apiState.status === 'online' ? apiState.data.provider.toUpperCase() : '—'}</strong>
            <span className="status-detail">Configured inference provider</span>
          </div>
          <div className="status-item">
            <span className="status-label">SENTRY TELEMETRY</span>
            <strong>
              {apiState.status === 'online'
                ? apiState.data.sentry_enabled ? 'ENABLED' : 'DISABLED'
                : '—'}
            </strong>
            <span className="status-detail">Optional observability</span>
          </div>
        </div>

        {apiState.status === 'offline' && (
          <p className="error-message">CONNECTION FAILED — {apiState.message}</p>
        )}

        <div className="panel-footer">
          <span>{lastChecked ? `LAST CHECKED ${lastChecked}` : 'AWAITING FIRST CHECK'}</span>
          <button
            className="refresh-button"
            type="button"
            onClick={handleRecheck}
            disabled={apiState.status === 'checking'}
          >
            <span className={apiState.status === 'checking' ? 'refresh-icon spinning' : 'refresh-icon'}>↻</span>
            {apiState.status === 'checking' ? 'CHECKING' : 'RECHECK SYSTEM'}
          </button>
        </div>
      </section>

      <section className="capability-strip">
        <div className="capability-heading">
          <span className="section-index">02 / CORE SYSTEMS</span>
          <span className="capability-note">INVESTIGATION MODULES</span>
        </div>
        <div className="capability-grid">
          <article className="capability">
            <span className="capability-number">01</span>
            <div>
              <h3>Execution tracing</h3>
              <p>Reconstruct model and tool activity.</p>
            </div>
            <span className="module-state">FOUNDATION</span>
          </article>
          <article className="capability">
            <span className="capability-number">02</span>
            <div>
              <h3>Evidence analysis</h3>
              <p>Ground findings in collected evidence.</p>
            </div>
            <span className="module-state">FOUNDATION</span>
          </article>
          <article className="capability">
            <span className="capability-number">03</span>
            <div>
              <h3>Incident replay</h3>
              <p>Inspect execution history and outcomes.</p>
            </div>
            <span className="module-state planned">PLANNED</span>
          </article>
        </div>
      </section>

      <footer className="footer">
        <span>TRACE//LAB <span className="footer-muted">— RELIABILITY THROUGH EVIDENCE</span></span>
        <span>DEVELOPMENT BUILD / 0.1.0</span>
      </footer>
    </main>
  )
}

export default App
