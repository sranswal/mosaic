import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, type SimulationLinkDatum, type SimulationNodeDatum } from 'd3-force'
import type { MatchGraph, MatchNode } from '../api'

type N = SimulationNodeDatum & MatchNode & { r: number; fx?: number | null; fy?: number | null }
type L = SimulationLinkDatum<N> & { type: string; order: number; skill?: string; candidate_id?: string; documents?: string[] }

const W = 1100, H = 560
const STEP_MS = 110
const HOLD_MS = 900   // pause on the finished graph before handing over to the cards

export default function LiveMatchGraph({ graph, onDone }: { graph: MatchGraph; onDone?: () => void }) {
  const nav = useNavigate()
  const [shown, setShown] = useState(0)          // how many edges are revealed so far
  const [playing, setPlaying] = useState(true)
  const [hover, setHover] = useState<N | null>(null)
  const timer = useRef(0)

  // layout: JD keywords on a vertical spine in the middle, candidates in a ring, entities float between
  const sim = useMemo(() => {
    const jd = graph.nodes.filter(n => n.kind === 'jd')
    const cands = graph.nodes.filter(n => n.kind === 'candidate')
    const nodes: N[] = graph.nodes.map(n => ({ ...n, r: n.kind === 'jd' ? 22 : n.kind === 'candidate' ? 26 : 7 }))
    const byId = new Map(nodes.map(n => [n.id, n]))
    jd.forEach((n, i) => { const m = byId.get(n.id)!; m.fx = W / 2; m.fy = 50 + (i * (H - 100)) / Math.max(1, jd.length - 1) })
    cands.forEach((n, i) => {
      const m = byId.get(n.id)!
      const left = i % 2 === 0, row = Math.floor(i / 2), rows = Math.ceil(cands.length / 2)
      m.fx = left ? 110 : W - 110
      m.fy = 60 + (row * (H - 120)) / Math.max(1, rows - 1)
    })
    const ids = new Set(nodes.map(n => n.id))
    const links: L[] = graph.edges.filter(e => ids.has(e.source) && ids.has(e.target)).map(e => ({ ...e }))
    const s = forceSimulation<N>(nodes)
      .force('link', forceLink<N, L>(links).id(d => d.id).distance(l => (l.type === 'belongs' ? 70 : 150)).strength(0.5))
      .force('charge', forceManyBody().strength(-90))
      .force('x', forceX<N>(d => (d.kind === 'entity' ? (byId.get(`cand:${d.candidate_id}`)?.fx ?? W / 2) * 0.55 + W / 2 * 0.45 : W / 2)).strength(0.15))
      .force('y', forceY<N>(d => (d.kind === 'entity' ? byId.get(`cand:${d.candidate_id}`)?.fy ?? H / 2 : H / 2)).strength(0.08))
      .force('collide', forceCollide<N>().radius(d => d.r + 6))
      .stop()
    s.tick(300)
    for (const n of nodes) { n.x = Math.max(16, Math.min(W - 16, n.x ?? W / 2)); n.y = Math.max(16, Math.min(H - 16, n.y ?? H / 2)) }
    links.sort((a, b) => a.order - b.order)
    return { nodes, links, byId }
  }, [graph])

  useEffect(() => { setShown(0); setPlaying(true) }, [graph])
  useEffect(() => {
    if (!playing) return
    if (shown >= sim.links.length) { setPlaying(false); return }
    timer.current = window.setTimeout(() => setShown(s => s + 1), STEP_MS)
    return () => clearTimeout(timer.current)
  }, [playing, shown, sim.links.length])

  // hand-off to the cards lives in its own effect: the step effect above re-runs (and clears its timer) when
  // `playing` flips, so scheduling onDone there would be cancelled immediately.
  const onDoneRef = useRef(onDone)
  onDoneRef.current = onDone
  useEffect(() => {
    if (!onDoneRef.current || sim.links.length === 0 || shown < sim.links.length) return
    const t = window.setTimeout(() => onDoneRef.current?.(), HOLD_MS)
    return () => clearTimeout(t)
  }, [shown, sim.links.length])
  // stopped mid-way: stay on the graph; the user can Play or Skip

  const visible = sim.links.slice(0, shown)
  const lit = new Set<string>()
  for (const l of visible) { lit.add((l.source as N).id); lit.add((l.target as N).id) }
  const current = shown > 0 ? sim.links[shown - 1] : null
  const currentSkill = current?.type === 'matches' ? current.skill : (sim.links.slice(0, shown).reverse().find(l => l.type === 'matches')?.skill)
  const perCandSkills = new Map<string, Set<string>>()
  for (const l of visible) if (l.type === 'matches' && l.candidate_id && l.skill) (perCandSkills.get(l.candidate_id) ?? perCandSkills.set(l.candidate_id, new Set()).get(l.candidate_id)!).add(l.skill)
  const perCand = new Map([...perCandSkills].map(([k, v]) => [k, v.size]))

  return (
    <div className="live">
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
        <div className="sub" style={{ fontSize: 12.5 }}>
          {currentSkill ? <>Matching <b style={{ color: 'var(--text)' }}>{currentSkill}</b> against each candidate's knowledge graph…</> : 'JD keywords in the centre, top-ranked candidates on the sides. Entities are what Cognee extracted into Neo4j.'}
          <span className="mono" style={{ marginLeft: 10 }}>{Math.min(shown, sim.links.length)}/{sim.links.length} links</span>
        </div>
        <div className="row">
          {onDone
            ? <>
              <button style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => { if (shown >= sim.links.length) setShown(0); setPlaying(p => !p) }}>{playing ? '■ Stop' : '▶ Play'}</button>
              <button className="primary" style={{ padding: '4px 12px', fontSize: 12 }} onClick={() => { clearTimeout(timer.current); setPlaying(false); onDone() }}>Skip → candidates</button>
            </>
            : <>
              <button style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => { setShown(0); setPlaying(true) }}>↺ Replay</button>
              <button style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => (shown >= sim.links.length ? setShown(0) : null, setPlaying(p => !p))}>{playing ? '❚❚ Pause' : '▶ Play'}</button>
              <button style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => { setShown(sim.links.length); setPlaying(false) }}>⏭ All</button>
            </>}
        </div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`}>
        <defs>
          <filter id="glow"><feGaussianBlur stdDeviation="3" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>
        {visible.map((l, i) => {
          const a = l.source as N, b = l.target as N
          const isNew = i === shown - 1
          const match = l.type === 'matches'
          return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} className={`ln ${match ? 'match' : 'belongs'} ${isNew ? 'new' : ''}`} />
        })}
        {sim.nodes.map(n => {
          const on = lit.has(n.id) || n.kind === 'jd' || n.kind === 'candidate'
          const active = n.kind === 'jd' ? n.label === currentSkill : n.kind === 'candidate' ? current?.candidate_id === n.candidate_id : current && ((current.source as N).id === n.id || (current.target as N).id === n.id)
          const count = n.kind === 'candidate' ? perCand.get(n.candidate_id ?? '') ?? 0 : 0
          return (
            <g key={n.id} transform={`translate(${n.x ?? 0},${n.y ?? 0})`} opacity={on ? 1 : 0.12}
               onMouseEnter={() => setHover(n)} onMouseLeave={() => setHover(null)}
               onClick={() => n.kind === 'candidate' && n.candidate_id && nav(`/c/${n.candidate_id}?tab=graph`)}
               style={{ cursor: n.kind === 'candidate' ? 'pointer' : 'default' }}>
              {n.kind === 'jd' && <><rect x={-n.r * 2.2} y={-14} width={n.r * 4.4} height={28} rx={14} className={`jd ${active ? 'active' : ''}`} /><text className="jd-text" textAnchor="middle" dy={4} fontSize={12} fontWeight={700}>{n.label}</text></>}
              {n.kind === 'candidate' && <>
                <circle r={n.r + count * 2} className={`cand ${active ? 'active' : ''} ${n.in_graph ? '' : 'nograph'}`} />
                <text textAnchor="middle" dy={4} fontSize={11} fontWeight={700}>{count > 0 ? count : ''}</text>
                <text textAnchor="middle" y={n.r + count * 2 + 14} fontSize={11.5} fontWeight={600}>{n.label}</text>
                {!n.in_graph && <text className="t-muted" textAnchor="middle" y={n.r + 27} fontSize={9.5}>not in graph</text>}
              </>}
              {n.kind === 'entity' && <>
                <circle r={active ? n.r + 3 : n.r} className={`ent ${active ? 'active' : ''}`} filter={active ? 'url(#glow)' : undefined} />
                {(lit.has(n.id)) && <text className="t-muted" textAnchor="middle" y={n.r + 10} fontSize={9.5}>{n.label}</text>}
              </>}
            </g>
          )
        })}
      </svg>
      {hover && hover.kind !== 'jd' && (
        <div className="card" style={{ position: 'absolute', right: 8, bottom: 8, maxWidth: 320, fontSize: 12.5, padding: '8px 10px' }}>
          <b>{hover.label}</b>
          {hover.kind === 'entity' && <div className="sub">entity of {sim.byId.get(`cand:${hover.candidate_id}`)?.label} · found in {hover.documents?.join(', ')}</div>}
          {hover.kind === 'candidate' && <div className="sub">{graph.stats[hover.candidate_id ?? '']?.matched_requirements ?? 0} of {graph.requirements.length} requirements found in graph · click to open</div>}
        </div>
      )}
      <div className="graph-legend">
        <span><i style={{ background: 'var(--accent)', borderRadius: 3 }} />JD requirement</span>
        <span><i style={{ background: 'var(--panel)', border: '1px solid var(--accent)' }} />candidate (number = requirements matched)</span>
        <span><i style={{ background: 'var(--good)' }} />matched entity in Neo4j</span>
        <span>— orange edge: requirement → entity · grey edge: entity → candidate</span>
      </div>
    </div>
  )
}
