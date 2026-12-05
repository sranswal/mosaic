import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import ReactMarkdown from 'react-markdown'
import { api, type Brief, type Context, type Graph, type GraphEvidence, type JDMatch, type Questions, type Requirement } from '../api'
import EvidenceBar from '../components/EvidenceBar'
import EvidenceCard from '../components/EvidenceCard'
import GraphView from '../components/GraphView'
import { useJD } from '../jd'

type Tab = 'overview' | 'jd' | 'evidence' | 'graph' | 'brief'

export default function Profile() {
  const { id = '' } = useParams()
  const [jd] = useJD()
  const [ctx, setCtx] = useState<Context | null>(null)
  const [params] = useSearchParams()
  const [tab, setTab] = useState<Tab>((params.get('tab') as Tab) || 'overview')
  const [err, setErr] = useState('')
  useEffect(() => { setCtx(null); api.context(id).then(setCtx).catch(e => setErr(e.message)) }, [id])

  return (
    <div className="profile">
      <div className="resume-pane">
        <div className="pane-head">
          <span><b>{ctx?.identity.name ?? '…'}</b> <span className="sub">· original resume</span></span>
          <Link to="/"><button style={{ padding: '4px 10px', fontSize: 12 }}>← Candidates</button></Link>
        </div>
        <iframe title="resume" src={api.resumeUrl(id) + '#toolbar=0&view=FitH'} />
      </div>
      <div className="right-pane">
        <div className="card summary-pane">
          <div className="tabs">
            {(['overview', 'jd', 'evidence', 'graph', 'brief'] as Tab[]).map(t => (
              <button key={t} className={tab === t ? 'on' : ''} onClick={() => setTab(t)}>
                {{ overview: 'Overview', jd: 'JD match', evidence: 'Evidence', graph: 'Knowledge graph', brief: 'Brief & questions' }[t]}
              </button>
            ))}
          </div>
          <div className="body">
            {err && <p className="err">{err}</p>}
            {!ctx && !err && <p><span className="spinner" />Building context…</p>}
            {ctx && tab === 'overview' && <Overview ctx={ctx} />}
            {ctx && tab === 'jd' && <JDTab id={id} ctx={ctx} jd={jd} />}
            {ctx && tab === 'evidence' && <div className="grid" style={{ gap: 8 }}>{ctx.claims.map(c => <EvidenceCard key={c.claim_id} card={c} />)}</div>}
            {ctx && tab === 'graph' && <GraphTab id={id} jd={jd} />}
            {ctx && tab === 'brief' && <BriefTab id={id} jd={jd} />}
          </div>
        </div>
      </div>
    </div>
  )
}

function Overview({ ctx }: { ctx: Context }) {
  const { identity: I, professional_context: P, company_history: H, external_signals: E } = ctx
  const gh = E.github, li = E.linkedin
  return (
    <div className="grid" style={{ gap: 12 }}>
      <div>
        <h1 style={{ fontSize: 20 }}>{I.name}</h1>
        <div className="sub">{I.title || '—'}{I.location ? ` · ${I.location}` : ''}{I.email ? ` · ${I.email}` : ''}</div>
        <div className="row wrap" style={{ marginTop: 8 }}>
          <span className="chip ok">Identity verified across {I.sources_verified.length} sources</span>
          {I.sources_verified.map(s => <span key={s} className="chip src">{s}</span>)}
        </div>
      </div>
      <div>
        <h2>Professional</h2>
        <p style={{ margin: '0 0 4px' }}>{P.trajectory}</p>
        {P.summary && <p className="sub" style={{ margin: 0 }}>{P.summary}</p>}
        <div className="row wrap" style={{ marginTop: 6 }}><span className="sub">Primary stack:</span>{P.primary_stack.map(s => <span key={s} className="chip">{s}</span>)}</div>
      </div>
      <div>
        <h2>History with us</h2>
        {H.application_count === 0 ? <p className="na">No prior applications — first contact.</p> : (
          <div className="timeline">
            {H.prior_outcomes.map((a, i) => (
              <div key={i} className="tl">
                <span className="yr">{a.year}</span>
                <div><b>{a.role}</b> · {a.stage_reached}<span className={`outcome ${a.outcome.split(' ')[0]}`}>{a.outcome}</span>{a.feedback && <div className="fb">“{a.feedback}”</div>}</div>
              </div>
            ))}
          </div>
        )}
        {H.recurring_themes.length > 0 && <div style={{ marginTop: 6 }}>{H.recurring_themes.map(t => <span key={t} className="chip warn" style={{ marginRight: 4 }}>{t}</span>)}</div>}
        {H.recruiter_notes.length > 0 && <div className="fb" style={{ marginTop: 6 }}>Recruiter: {H.recruiter_notes.join(' · ')}</div>}
      </div>
      <div>
        <h2>External signals</h2>
        <dl className="kv">
          <dt>GitHub</dt><dd>{gh.available ? <>{gh.repos} repos · last push {gh.last_commit?.slice(0, 10)} · {Object.entries(gh.languages as Record<string, number>).slice(0, 4).map(([k, v]) => `${k} ${Math.round(v * 100)}%`).join(', ')} · <a href={gh.profile_url} target="_blank" rel="noreferrer">@{gh.username} ↗</a></> : <span className="na">{gh.reason}</span>}</dd>
          <dt>LinkedIn</dt><dd>{li.available ? <>{li.headline} · <a href={li.url} target="_blank" rel="noreferrer">↗</a></> : <span className="na">{li.reason}</span>}</dd>
          <dt>LeetCode</dt><dd>{E.leetcode.available ? `${E.leetcode.solved} solved` : <span className="na">{E.leetcode.reason}</span>}</dd>
        </dl>
      </div>
      {ctx.gaps.length > 0 && <div><h2>Gaps</h2><ul className="gaps" style={{ margin: 0, paddingLeft: 18 }}>{ctx.gaps.map(g => <li key={g}>{g}</li>)}</ul></div>}
    </div>
  )
}

function JDTab({ id, ctx, jd }: { id: string; ctx: Context; jd: string }) {
  const [m, setM] = useState<JDMatch | null>(null)
  const [open, setOpen] = useState<number | null>(null)
  const [err, setErr] = useState('')
  useEffect(() => { if (jd) api.jdMatch(id, jd).then(setM).catch(e => setErr(e.message)) }, [id, jd])
  if (!jd) return <p className="na">No JD set. <Link to="/">Go back and add one.</Link></p>
  if (err) return <p className="err">{err}</p>
  if (!m) return <p><span className="spinner" />Scoring requirements…</p>
  const cardFor = (r: Requirement) => ctx.claims.find(c => c.claim_id === r.claim_id) ?? r.card ?? undefined
  return (
    <div>
      <div className="row" style={{ gap: 16, marginBottom: 10 }}>
        <div><div className="coverage">{Math.round(m.coverage * 100)}%</div><div className="sub" style={{ fontSize: 12 }}>requirements with ≥ Some evidence</div></div>
        <div className="sub" style={{ flex: 1, fontSize: 13 }}>{m.narrative}</div>
      </div>
      <div className="grid" style={{ gap: 6 }}>
        {m.requirements.map((r, i) => {
          const card = cardFor(r)
          return (
            <div key={i}>
              <div className={`req ${open === i ? 'open' : ''}`} onClick={() => setOpen(open === i ? null : i)} style={{ gridTemplateColumns: '1fr 120px 1fr' }}>
                <div><b>{r.skill}</b><div className="r-label">{r.requirement}</div></div>
                <EvidenceBar bar={r.bar} label={r.label} />
                <div className="r-label">{r.label}{r.independent_source_count > 0 && ` · ${r.independent_source_count} src`}</div>
              </div>
              {open === i && (card ? <div style={{ marginTop: 4 }}><EvidenceCard card={card} defaultOpen /></div>
                : <div className="na" style={{ padding: '4px 12px' }}>{r.on_resume ? 'Mentioned on the resume; no corroborating signal in any other source.' : 'Not on the resume, and no external source shows it either.'}</div>)}
            </div>
          )
        })}
      </div>
    </div>
  )
}

function GraphTab({ id, jd }: { id: string; jd: string }) {
  const [g, setG] = useState<Graph | null>(null)
  const [ev, setEv] = useState<GraphEvidence | null>(null)
  const [err, setErr] = useState('')
  useEffect(() => { api.graph(id).then(setG).catch(e => setErr(e.message)) }, [id])
  useEffect(() => { if (jd) api.graphEvidence(id, jd).then(setEv).catch(() => {}) }, [id, jd])
  if (err) return <p className="err">{err}</p>
  if (!g) return <p><span className="spinner" />Loading graph from Neo4j…</p>
  if (!g.available) return <p className="na">{g.reason}</p>
  const highlight = new Set(ev?.matches.flatMap(m => m.entity_ids) ?? [])
  return (
    <div>
      <div className="sub" style={{ fontSize: 12.5, marginBottom: 6 }}>
        {g.nodes.filter(n => n.kind === 'entity').length} entities extracted by Cognee from {g.nodes.filter(n => n.kind === 'doc').length} source documents, stored in Neo4j.
        {ev?.available && <> <b>{ev.in_graph}/{ev.total}</b> JD requirements have a matching entity in the graph.</>}
      </div>
      <GraphView graph={g} highlight={highlight} />
      {jd && ev && (
        <div style={{ marginTop: 12 }}>
          <h2>JD → graph match</h2>
          <div className="gm">
            {ev.matches.map(m => (
              <div key={m.skill} style={{ display: 'contents' }}>
                <span className={`k ${m.in_graph ? '' : 'na'}`}>{m.skill}</span>
                <span>{m.in_graph ? <>{m.entities.join(', ')} <span className="sub">· in {m.documents.join(', ')}</span></> : <span className="na">no matching entity in graph</span>}</span>
              </div>
            ))}
          </div>
          {ev.narrative && <div style={{ marginTop: 10 }}><h2>Graph completion {ev.narrative_engine === 'cognee' ? '(Cognee)' : '(LLM over the Neo4j subgraph)'}</h2><div className="md" style={{ fontSize: 13 }}><ReactMarkdown>{ev.narrative}</ReactMarkdown></div></div>}
        </div>
      )}
      {!jd && <p className="na" style={{ marginTop: 8 }}>Set a JD to highlight matching entities.</p>}
    </div>
  )
}

function BriefTab({ id, jd }: { id: string; jd: string }) {
  const [b, setB] = useState<Brief | null>(null)
  const [q, setQ] = useState<Questions | null>(null)
  const [busy, setBusy] = useState<'' | 'b' | 'q'>('')
  const run = async (w: 'b' | 'q') => {
    setBusy(w)
    try { if (w === 'b') setB(await api.brief(id, jd || undefined)); else setQ(await api.questions(id, jd || undefined)) } finally { setBusy('') }
  }
  return (
    <div>
      <div className="actions" style={{ marginBottom: 12 }}>
        <button className="primary" disabled={!!busy} onClick={() => run('b')}>{busy === 'b' && <span className="spinner" />}Generate candidate brief</button>
        <button disabled={!!busy} onClick={() => run('q')}>{busy === 'q' && <span className="spinner" />}What should I ask in the interview?</button>
        {!jd && <span className="sub" style={{ alignSelf: 'center' }}>(no JD set — brief will be general)</span>}
      </div>
      {b && (
        <div style={{ marginBottom: 14 }}>
          <div className="md"><ReactMarkdown>{b.markdown}</ReactMarkdown></div>
          <div className="row wrap" style={{ marginTop: 8, borderTop: '1px solid var(--line)', paddingTop: 8 }}><span className="sub">Source trail:</span>{b.source_trail.map(s => <span key={s} className="chip src">{s}</span>)}</div>
        </div>
      )}
      {q && (
        <div>
          <div className="row wrap" style={{ marginBottom: 6 }}>{q.targets.map(t => <span key={t.skill} className="chip warn">{t.skill}: {t.label}</span>)}{q.recurring_themes.map(t => <span key={t} className="chip warn">{t}</span>)}</div>
          {q.questions.map((x, i) => (
            <div key={i} className="q"><div className="qt">{i + 1}. {x.question}</div><div className="meta"><b>Targets:</b> {x.targets} · <b>Why:</b> {x.why}</div>{x.listen_for && <div className="meta"><b>Listen for:</b> {x.listen_for}</div>}</div>
          ))}
        </div>
      )}
    </div>
  )
}
