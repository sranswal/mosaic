import { useMemo, useState } from 'react'
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, type SimulationLinkDatum, type SimulationNodeDatum } from 'd3-force'
import type { Graph, GraphNode } from '../api'

type N = SimulationNodeDatum & GraphNode & { r: number }
type L = SimulationLinkDatum<N> & { type: string }

const DOC_COLOR: Record<string, string> = { resume: '#ea7a1e', applications: '#a855f7', feedback: '#f5b043', projects: '#22c55e', github: '#ec4899', external: '#9ca3af' }
const TYPE_COLOR: Record<string, string> = { technology: '#4ade80', skill: '#4ade80', concept: '#facc15', organization: '#60a5fa', company: '#60a5fa', person: '#f87171', 'educational institution': '#a78bfa', project: '#34d399', role: '#fb923c', 'job title': '#fb923c' }

function colorOf(n: GraphNode) {
  if (n.kind === 'doc') return DOC_COLOR[n.label] ?? '#888'
  for (const t of n.types ?? []) if (TYPE_COLOR[t]) return TYPE_COLOR[t]
  return '#9ca3af'
}

export default function GraphView({ graph, highlight }: { graph: Graph; highlight: Set<string> }) {
  const [hover, setHover] = useState<N | null>(null)
  const W = 720, H = 420
  const sim = useMemo(() => {
    const nodes: N[] = graph.nodes.map(n => ({ ...n, r: n.kind === 'doc' ? 14 : 6 }))
    const ids = new Set(nodes.map(n => n.id))
    const links: L[] = graph.edges.filter(e => ids.has(e.source) && ids.has(e.target)).map(e => ({ source: e.source, target: e.target, type: e.type }))
    const s = forceSimulation<N>(nodes)
      .force('link', forceLink<N, L>(links).id(d => d.id).distance(l => (l.type === 'contains' ? 60 : 40)).strength(0.6))
      .force('charge', forceManyBody().strength(-120))
      .force('center', forceCenter(W / 2, H / 2))
      .force('collide', forceCollide<N>().radius(d => d.r + 4))
      .stop()
    // settle synchronously: layout is final on first paint, no animation frames needed
    s.tick(300)
    for (const n of nodes) { n.x = Math.max(20, Math.min(W - 20, n.x ?? W / 2)); n.y = Math.max(20, Math.min(H - 20, n.y ?? H / 2)) }
    return { s, nodes, links }
  }, [graph])

  return (
    <div className="graph-wrap">
      <svg viewBox={`0 0 ${W} ${H}`}>
        {sim.links.map((l, i) => {
          const a = l.source as N, b = l.target as N
          const hi = highlight.has(a.id) || highlight.has(b.id)
          return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} className={hi ? 'hi' : ''} strokeWidth={hi ? 1.8 : 1} />
        })}
        {sim.nodes.map(n => {
          const hi = highlight.has(n.id)
          return (
            <g key={n.id} transform={`translate(${n.x ?? 0},${n.y ?? 0})`} onMouseEnter={() => setHover(n)} onMouseLeave={() => setHover(null)}>
              {n.kind === 'doc'
                ? <rect x={-n.r} y={-n.r} width={n.r * 2} height={n.r * 2} rx={4} fill={colorOf(n)} opacity={0.9} />
                : <circle r={hi ? n.r + 3 : n.r} fill={colorOf(n)} stroke={hi ? 'var(--accent)' : 'none'} strokeWidth={hi ? 2.5 : 0} opacity={hi ? 1 : 0.85} />}
              {(n.kind === 'doc' || hi) && <text y={n.r + 11} textAnchor="middle" fontSize={n.kind === 'doc' ? 11 : 10} fontWeight={n.kind === 'doc' ? 700 : 500}>{n.label}</text>}
            </g>
          )
        })}
      </svg>
      {hover && (
        <div className="card" style={{ position: 'absolute', left: 8, bottom: 8, maxWidth: 360, fontSize: 12.5, padding: '8px 10px' }}>
          <b>{hover.label}</b>{hover.types?.length ? <span className="sub"> · {hover.types.join(', ')}</span> : null}
          <div className="sub">{hover.kind === 'doc' ? hover.text?.slice(0, 200) : hover.description}</div>
        </div>
      )}
      <div className="graph-legend">
        <span>■ source document</span>
        {Object.entries(DOC_COLOR).map(([k, c]) => <span key={k}><i style={{ background: c, borderRadius: 2 }} />{k}</span>)}
        <span>● entity:</span>
        <span><i style={{ background: TYPE_COLOR.technology }} />technology</span>
        <span><i style={{ background: TYPE_COLOR.organization }} />organization</span>
        <span><i style={{ background: TYPE_COLOR.person }} />person</span>
        <span><i style={{ background: TYPE_COLOR.concept }} />concept</span>
        <span>○ orange ring = matches a JD requirement</span>
      </div>
    </div>
  )
}
