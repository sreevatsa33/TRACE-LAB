import { useEffect, useMemo, useState } from 'react'
import './EvidenceGraph.css'

type GraphNode = {
  id: string
  type: string
  label: string
  status: string | null
  details: Record<string, unknown>
}

type GraphEdge = {
  id: string
  source: string
  target: string
  relationship: string
  provenance: string
}

type EvidenceGraphData = {
  investigation_id: string
  nodes: GraphNode[]
  edges: GraphEdge[]
  summary: {
    node_count: number
    edge_count: number
    trace_available: boolean
    findings_available: boolean
  }
}

type PositionedNode = GraphNode & {
  x: number
  y: number
  width: number
  height: number
}

const API = '/api'

const columns: Record<string, number> = {
  investigation: 65,
  trace_event: 310,
  evidence: 555,
  file: 830,
  report: 1080,
}

const nodeColors: Record<string, string> = {
  investigation: '#d8a04e',
  trace_event: '#6598d9',
  evidence: '#a78bce',
  file: '#6bc58d',
  report: '#d18b72',
}

const typeLabels: Record<string, string> = {
  investigation: 'INVESTIGATION',
  trace_event: 'TRACE EVENT',
  evidence: 'EVIDENCE',
  file: 'REPOSITORY FILE',
  report: 'REPORT',
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function EvidenceGraph({ investigationId }: { investigationId: string }) {
  const [graph, setGraph] = useState<EvidenceGraphData | null>(null)
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    async function loadGraph() {
      setLoading(true)
      setError('')
      setGraph(null)
      setSelectedNodeId(null)

      try {
        const response = await fetch(
          `${API}/investigations/${encodeURIComponent(investigationId)}/graph`,
        )

        if (!response.ok) {
          let message = `Graph request failed with HTTP ${response.status}`
          try {
            const body = await response.json()
            if (typeof body.detail === 'string') message = body.detail
          } catch {
            // Keep the HTTP status message.
          }
          throw new Error(message)
        }

        const data = (await response.json()) as EvidenceGraphData

        if (!active) return

        setGraph(data)
        setSelectedNodeId(data.nodes[0]?.id ?? null)
      } catch (failure) {
        if (active) {
          setError(
            failure instanceof Error
              ? failure.message
              : 'Unable to load evidence graph',
          )
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    loadGraph()

    return () => {
      active = false
    }
  }, [investigationId])

  const positionedNodes = useMemo(() => {
    if (!graph) return []

    const grouped = new Map<string, GraphNode[]>()

    for (const node of graph.nodes) {
      const group = grouped.get(node.type) ?? []
      group.push(node)
      grouped.set(node.type, group)
    }

    const result: PositionedNode[] = []

    for (const [type, nodes] of grouped) {
      const x = columns[type] ?? 65

      nodes.forEach((node, index) => {
        result.push({
          ...node,
          x,
          y: 70 + index * 112,
          width: type === 'file' ? 225 : 205,
          height: 70,
        })
      })
    }

    return result
  }, [graph])

  const nodeMap = useMemo(
    () => new Map(positionedNodes.map((node) => [node.id, node])),
    [positionedNodes],
  )

  const selectedNode = positionedNodes.find(
    (node) => node.id === selectedNodeId,
  )

  const graphHeight = Math.max(
    300,
    ...positionedNodes.map((node) => node.y + node.height + 55),
  )

  if (loading) {
    return (
      <section className="evidence-graph-panel">
        <div className="evidence-graph-heading">
          <div>
            <span className="evidence-index">06 / EVIDENCE GRAPH</span>
            <h3>Investigation relationships</h3>
          </div>
          <span className="evidence-state">LOADING</span>
        </div>
        <div className="evidence-empty">CONSTRUCTING EVIDENCE GRAPH…</div>
      </section>
    )
  }

  if (error) {
    return (
      <section className="evidence-graph-panel">
        <div className="evidence-graph-heading">
          <div>
            <span className="evidence-index">06 / EVIDENCE GRAPH</span>
            <h3>Investigation relationships</h3>
          </div>
          <span className="evidence-state error">UNAVAILABLE</span>
        </div>
        <div className="evidence-error">{error}</div>
      </section>
    )
  }

  if (!graph || graph.nodes.length === 0) {
    return (
      <section className="evidence-graph-panel">
        <div className="evidence-graph-heading">
          <div>
            <span className="evidence-index">06 / EVIDENCE GRAPH</span>
            <h3>Investigation relationships</h3>
          </div>
          <span className="evidence-state">EMPTY</span>
        </div>
        <div className="evidence-empty">NO GRAPH NODES WERE RECORDED.</div>
      </section>
    )
  }

  return (
    <section className="evidence-graph-panel">
      <div className="evidence-graph-heading">
        <div>
          <span className="evidence-index">06 / EVIDENCE GRAPH</span>
          <h3>Investigation relationships</h3>
          <p>Explore the recorded execution and its repository evidence.</p>
        </div>
        <span className="evidence-state">PERSISTED DATA</span>
      </div>

      <div className="evidence-summary">
        <div>
          <strong>{graph.summary.node_count}</strong>
          <span>NODES</span>
        </div>
        <div>
          <strong>{graph.summary.edge_count}</strong>
          <span>RELATIONSHIPS</span>
        </div>
        <div>
          <strong>{graph.summary.trace_available ? 'YES' : 'NO'}</strong>
          <span>TRACE AVAILABLE</span>
        </div>
        <div>
          <strong>{graph.summary.findings_available ? 'YES' : 'NO'}</strong>
          <span>STRUCTURED FINDINGS</span>
        </div>
      </div>

      <div className="evidence-legend">
        {Object.entries(typeLabels).map(([type, label]) => (
          <span key={type}>
            <i style={{ background: nodeColors[type] }} />
            {label}
          </span>
        ))}
      </div>

      <div className="evidence-graph-scroll">
        <svg
          className="evidence-graph-svg"
          viewBox={`0 0 1320 ${graphHeight}`}
          role="img"
          aria-label="Interactive investigation evidence graph"
          style={{ minHeight: `${graphHeight}px` }}
        >
          {Object.entries(columns).map(([type, x]) => (
            <text
              key={type}
              x={x}
              y="28"
              className="evidence-column-label"
            >
              {typeLabels[type]}
            </text>
          ))}

          {graph.edges.map((edge) => {
            const source = nodeMap.get(edge.source)
            const target = nodeMap.get(edge.target)

            if (!source || !target) return null

            const startX = source.x + source.width
            const startY = source.y + source.height / 2
            const endX = target.x
            const endY = target.y + target.height / 2
            const middleX = (startX + endX) / 2

            return (
              <g key={edge.id} className="evidence-edge">
                <path
                  d={`M ${startX} ${startY} C ${middleX} ${startY}, ${middleX} ${endY}, ${endX} ${endY}`}
                />
                <title>
                  {edge.relationship} · {edge.provenance}
                </title>
              </g>
            )
          })}

          {positionedNodes.map((node) => {
            const selected = node.id === selectedNodeId
            const color = nodeColors[node.type] ?? '#888888'

            return (
              <g
                key={node.id}
                className={`evidence-node ${selected ? 'selected' : ''}`}
                role="button"
                tabIndex={0}
                aria-label={`${typeLabels[node.type] ?? node.type}: ${node.label}`}
                onClick={() => setSelectedNodeId(node.id)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault()
                    setSelectedNodeId(node.id)
                  }
                }}
              >
                <rect
                  x={node.x}
                  y={node.y}
                  width={node.width}
                  height={node.height}
                  rx="5"
                  style={{
                    stroke: selected ? color : '#36383d',
                    fill: selected ? `${color}18` : '#111315',
                  }}
                />
                <rect
                  x={node.x}
                  y={node.y}
                  width="3"
                  height={node.height}
                  rx="2"
                  fill={color}
                />
                <text
                  x={node.x + 13}
                  y={node.y + 23}
                  className="evidence-node-type"
                  fill={color}
                >
                  {(typeLabels[node.type] ?? node.type).slice(0, 22)}
                </text>
                <text
                  x={node.x + 13}
                  y={node.y + 46}
                  className="evidence-node-label"
                >
                  {node.label.length > 27
                    ? `${node.label.slice(0, 25)}…`
                    : node.label}
                </text>
                <title>{node.label}</title>
              </g>
            )
          })}
        </svg>
      </div>

      <div className="evidence-inspector">
        <div className="evidence-inspector-heading">
          <span>SELECTED NODE</span>
          <span>{selectedNode ? typeLabels[selectedNode.type] ?? selectedNode.type : 'NONE'}</span>
        </div>

        {selectedNode ? (
          <>
            <h4>{selectedNode.label}</h4>
            <div className="evidence-detail-grid">
              <div>
                <span>STATUS</span>
                <strong>{selectedNode.status ?? '—'}</strong>
              </div>
              <div>
                <span>NODE ID</span>
                <strong>{selectedNode.id}</strong>
              </div>
              {Object.entries(selectedNode.details).map(([key, value]) => (
                <div key={key}>
                  <span>{key.replaceAll('_', ' ').toUpperCase()}</span>
                  <strong>{formatValue(value)}</strong>
                </div>
              ))}
            </div>
          </>
        ) : (
          <p>Select a graph node to inspect its recorded metadata.</p>
        )}
      </div>

      <div className="evidence-graph-note">
        Raw repository contents, search snippets, issue text, and tool arguments
        are intentionally excluded. Relationships represent persisted trace
        events and recorded tool results.
      </div>
    </section>
  )
}

export default EvidenceGraph
