import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, type Job, type MatchGraph, type Rank, type RankedCandidate, type SimilarJob } from '../api'
import EvidenceBar from '../components/EvidenceBar'
import LiveMatchGraph from '../components/LiveMatchGraph'
import { readJob, useJD, writeJob } from '../jd'

const YEAR = new Date().getFullYear()
const TOP_N = 6

/** Keep only the top-N ranked candidates (and their entities/edges) so the animation stays readable with a big pool. */
function topGraph(g: MatchGraph, rank: Rank): MatchGraph {
  const keep = new Set(rank.candidates.slice(0, TOP_N).map(c => c.id))
  const nodes = g.nodes.filter(n => n.kind === 'jd' || (n.candidate_id ? keep.has(n.candidate_id) : true))
  const ids = new Set(nodes.map(n => n.id))
  const edges = g.edges.filter(e => ids.has(e.source) && ids.has(e.target)).map((e, i) => ({ ...e, order: i }))
  return { ...g, nodes, edges }
}
type Mode = 'job' | 'paste'

export default function Recruiter() {
  const [jd, setJD] = useJD()
  const [params] = useSearchParams()
  const [mode, setMode] = useState<Mode>(() => (params.get('mode') === 'paste' ? 'paste' : readJob() || !readJob() ? 'job' : 'paste'))
  const [job, setJob] = useState<{ job_id: string; title: string } | null>(readJob)
  const [jobs, setJobs] = useState<Job[]>([])
  const [jobQ, setJobQ] = useState('')
  const [similar, setSimilar] = useState<SimilarJob[] | null>(null)
  const [rank, setRank] = useState<Rank | null>(null)
  const [mg, setMg] = useState<MatchGraph | null>(null)
  const [phase, setPhase] = useState<'idle' | 'matching' | 'cards'>('idle')  // matching = graph animation plays before the cards
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [q, setQ] = useState('')
  const [reqFilter, setReqFilter] = useState<Set<string>>(new Set())   // selected requirement chips (AND)
  const [open, setOpen] = useState(true)
  const file = useRef<HTMLInputElement>(null)

  // job search (debounced)
  useEffect(() => { const t = setTimeout(() => api.jobs(jobQ).then(setJobs).catch(() => {}), 150); return () => clearTimeout(t) }, [jobQ])

  useEffect(() => {
    // deep links: /?job=JOB-1041  or  /?sample=<title>  (sample kept for old links)
    const jobId = params.get('job'); const sample = params.get('sample')
    if (jobId) { pickJob(jobId); return }
    if (sample) { api.jobs(sample).then(l => l[0] && pickJob(l[0].job_id)).catch(() => {}); return }
    // coming back from a profile (or reopening the tab): restore the last job's results quietly — no animation
    if (job && jd) restore(jd)
  }, [])

  // logo click → /?fresh=…: wipe everything and show the starting dashboard, even if we're already on /
  useEffect(() => {
    if (!params.get('fresh')) return
    setRank(null); setMg(null); setPhase('idle'); setJob(null); setSimilar(null); setQ(''); setJobQ(''); setErr(''); setOpen(true); setMode('job'); setReqFilter(new Set())
  }, [params]) // eslint-disable-line react-hooks/exhaustive-deps

  // last results, so coming back from a profile paints instantly (then refreshes in the background)
  const CACHE = 'mosaic.results'
  const restore = async (text: string) => {
    setOpen(false); setPhase('cards')
    let painted = false
    try {
      const c = JSON.parse(sessionStorage.getItem(CACHE) || 'null')
      if (c && c.jd === text) { setRank(c.rank); setMg(c.mg); painted = true }
    } catch { /* ignore */ }
    if (!painted) setBusy(true)
    try {
      const [r, g0] = await Promise.all([api.rank(text), api.matchGraph(text).catch(() => null)])
      const g = g0 && g0.available ? topGraph(g0, r) : g0
      setRank(r); setMg(g); remember(text, r, g)
    } catch (e) { if (!painted) { setErr((e as Error).message); setPhase('idle'); setOpen(true) } } finally { setBusy(false) }
  }
  const remember = (text: string, r: Rank, g: MatchGraph | null) => { try { sessionStorage.setItem(CACHE, JSON.stringify({ jd: text, rank: r, mg: g })) } catch { /* quota */ } }

  const rankWith = async (text: string) => {
    setBusy(true); setErr(''); setMg(null); setPhase('matching')
    try {
      // rank + graph in parallel; the animation plays as soon as the graph is back, cards follow when it finishes
      const [r, g] = await Promise.all([
        api.rank(text),
        api.matchGraph(text).catch(() => ({ available: false, nodes: [], edges: [], stats: {}, requirements: [] } as MatchGraph)),
      ])
      const top = g.available ? topGraph(g, r) : g
      setRank(r); setOpen(false); setMg(top); remember(text, r, top); setReqFilter(new Set())
      if (!top.available || top.edges.length === 0) setPhase('cards')
    } catch (e) { setErr((e as Error).message); setPhase('idle') } finally { setBusy(false) }
  }

  const pickJob = async (jobId: string) => {
    setBusy(true); setErr('')
    try {
      const j = await api.job(jobId)
      const sel = { job_id: j.job_id, title: j.title }
      setJob(sel); writeJob(sel); setJD(j.jd_text); setSimilar(null); setMode('job')
      await rankWith(j.jd_text)
    } catch (e) { setErr((e as Error).message); setBusy(false) }
  }

  const runPasted = async () => {
    if (!jd.trim()) return
    setJob(null); writeJob(null); setSimilar(null)
    api.similar(jd).then(r => setSimilar(r.similar.filter(s => !s.identical))).catch(() => {})
    await rankWith(jd)
  }

  const upload = async (f: File | undefined) => {
    if (!f) return
    setBusy(true); setErr('')
    try { const r = await api.extractJD(f); setJD(r.jd_text) } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }

  // a candidate "has" a requirement if it's on their resume or any external source shows it
  const hasReq = (c: RankedCandidate, skill: string) => {
    const r = c.match.requirements.find(x => x.skill === skill)
    return !!r && (r.on_resume || r.raw_score > 0)
  }
  const shown = useMemo(() => {
    if (!rank) return []
    const s = q.trim().toLowerCase()
    let list = s ? rank.candidates.filter(c => c.name.toLowerCase().includes(s) || (c.email ?? '').toLowerCase().includes(s)) : rank.candidates
    if (reqFilter.size) list = list.filter(c => [...reqFilter].every(skill => hasReq(c, skill)))
    return list
  }, [rank, q, reqFilter])
  const toggleReq = (skill: string) => setReqFilter(prev => { const n = new Set(prev); n.has(skill) ? n.delete(skill) : n.add(skill); return n })

  return (
    <div className="page">
      {!rank && phase === 'idle' && !busy && (
        <section className="hero">
          {/* <img className="hero-mark" src="/logo-mark.png" alt="" /> */}
          {/* <div className="pill-new"><span className="dot" />NEW <span className="sep">·</span> Matching now runs against a Neo4j knowledge graph <span className="arrow">→</span></div> */}
          <h2 className="display">Beyond the <span className="grad">Resume.</span></h2>
          <p className="lede">Mosaic brings together candidate <em>history</em>, <em>experience</em>, <em>projects</em>, professional signals and evidence into one complete context.</p>
        </section>
      )}
      <div className="card jd-panel glass">
        <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <h1>Who fits this role?</h1>
            <div className="sub">Pick an open job, or bring your own JD. Every candidate on the platform is scored requirement-by-requirement against verifiable evidence.</div>
          </div>
          {rank && !open && (
            <div className="row">
              {job ? <span className="chip ok">{job.job_id} · {job.title}</span> : <span className="chip">Custom JD</span>}
              <button onClick={() => setOpen(true)}>Change</button>
            </div>
          )}
        </div>

        {(open || !rank) && (
          <>
            <div className="tabs" style={{ marginTop: 14, borderBottom: 0, paddingBottom: 0 }}>
              <button className={mode === 'job' ? 'on' : ''} onClick={() => setMode('job')}>1 · Select a Job ID / role</button>
              <button className={mode === 'paste' ? 'on' : ''} onClick={() => setMode('paste')}>2 · Upload or paste a JD</button>
            </div>

            {mode === 'job' && (
              <div style={{ marginTop: 10 }}>
                <input autoFocus value={jobQ} onChange={e => setJobQ(e.target.value)} placeholder="Search by Job ID, role, department or location — e.g. JOB-1041, Java, Product" />
                <div className="joblist">
                  {jobs.map(j => (
                    <button key={j.job_id} className={`jobrow ${job?.job_id === j.job_id ? 'sel' : ''}`} disabled={busy} onClick={() => pickJob(j.job_id)}>
                      <span className="mono jobid">{j.job_id}</span>
                      <span><b>{j.title}</b><div className="sub" style={{ fontSize: 12 }}>{j.department} · {j.location} · posted {j.posted}</div></span>
                      <span className={`chip ${j.status === 'Open' ? 'ok' : 'warn'}`}>{j.status}</span>
                    </button>
                  ))}
                  {jobs.length === 0 && <div className="na" style={{ padding: 10 }}>No job matches “{jobQ}”.</div>}
                </div>
              </div>
            )}

            {mode === 'paste' && (
              <div className="grid grid-2" style={{ marginTop: 10 }}>
                <div>
                  <div className="row" style={{ marginBottom: 8 }}>
                    <input ref={file} type="file" accept=".pdf,.docx,.txt,.md" style={{ display: 'none' }} onChange={e => upload(e.target.files?.[0])} />
                    <button onClick={() => file.current?.click()} disabled={busy}>⬆ Upload JD (PDF / DOCX / TXT)</button>
                  </div>
                  <textarea value={jd} onChange={e => { setJD(e.target.value); setJob(null); writeJob(null) }} placeholder="Paste the job description…" style={{ minHeight: 200 }} />
                </div>
                <div className="dropzone" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); upload(e.dataTransfer.files?.[0]) }}>
                  <div className="sub">Drop a JD file here</div>
                  <div className="sub" style={{ fontSize: 12, marginTop: 6 }}>We'll extract the requirements, rank every candidate, and tell you if a similar opening already exists.</div>
                  <button className="primary" style={{ marginTop: 16 }} disabled={busy || !jd.trim()} onClick={runPasted}>{busy && <span className="spinner" />}Find candidates</button>
                </div>
              </div>
            )}
          </>
        )}
        {err && <p className="err">{err}</p>}
      </div>

      {similar && similar.length > 0 && (
        <div className="card similar">
          <div className="row wrap" style={{ gap: 8 }}>
            <span className="sub">Similar openings already in the system:</span>
            {similar.map(s => (
              <button key={s.job_id} onClick={() => pickJob(s.job_id)} title={`shared: ${s.shared_skills.join(', ')}`}>
                <span className="mono jobid">{s.job_id}</span> {s.title} <span className="sub">· {Math.round(s.score * 100)}% overlap</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {phase === 'matching' && (
        <div className="card" style={{ marginTop: 16 }}>
          {!mg && <p style={{ margin: 0 }}><span className="spinner" />Extracting requirements and reading candidate subgraphs from Neo4j…</p>}
          {mg && mg.available && <LiveMatchGraph graph={mg} onDone={() => setPhase('cards')} />}
        </div>
      )}

      {rank && phase === 'cards' && (
        <>
          <div className="row" style={{ justifyContent: 'space-between', margin: '20px 0 10px' }}>
            <div className="row wrap">
              <h2 style={{ margin: 0 }}>{shown.length} of {rank.candidates.length} candidates{job ? ` for ${job.job_id}` : ''}</h2>
              <span className="sub">· filter by requirement:</span>
              {rank.requirements.map(r => {
                const on = reqFilter.has(r.skill)
                const n = rank.candidates.filter(c => hasReq(c, r.skill)).length
                return <button key={r.skill} className={`chip req-chip ${on ? 'on' : ''}`} onClick={() => toggleReq(r.skill)} title={`${n} candidate${n === 1 ? '' : 's'} show ${r.skill}`}>{r.skill} <span className="cnt">{n}</span></button>
              })}
              {reqFilter.size > 0 && <button className="chip req-chip clear" onClick={() => setReqFilter(new Set())}>✕ clear</button>}
            </div>
            <div className="row">
              {mg?.available && <button style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => setPhase('matching')}>▶ Replay matching</button>}
              <input value={q} onChange={e => setQ(e.target.value)} placeholder="Search by name or email…" style={{ width: 260 }} />
            </div>
          </div>
          <div className="cards reveal">
            {shown.map(c => <CandidateCard key={c.id} c={c} />)}
            {shown.length === 0 && (reqFilter.size > 0
              ? <div className="card result"><h3>No candidate shows all of: {[...reqFilter].join(', ')}.</h3><p className="sub">Deselect a requirement to widen the pool.</p></div>
              : <div className="card result notfound"><h3>“{q}” is not in your user base.</h3><p className="sub">No name or email matches. We don't invent profiles.</p></div>)}
          </div>
        </>
      )}
    </div>
  )
}

function ago(year?: number | null) {
  if (!year) return null
  const d = YEAR - year
  return d === 0 ? 'this year' : d === 1 ? 'last year' : `${d} years ago`
}

function CandidateCard({ c }: { c: RankedCandidate }) {
  const m = c.match
  const pct = Math.round(m.score * 100)
  const ev = Math.round(m.strength * 100)
  const bar = '█'.repeat(Math.round(m.score * 10)) + '░'.repeat(10 - Math.round(m.score * 10))
  const label = pct >= 60 ? 'Strong match' : pct >= 35 ? 'Good match' : pct >= 15 ? 'Some match' : pct > 0 ? 'Limited match' : 'No match for this JD'
  return (
    <Link to={`/c/${c.id}`} className="ccard">
      <div className="ccard-rank">#{c.rank}</div>
      <div className="ccard-main">
        <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <div className="ccard-name">{c.name}</div>
            <div className="sub">{c.current_title || '—'}{c.location ? ` · ${c.location}` : ''}{c.years_experience ? ` · ${c.years_experience} yrs` : ''}</div>
            {c.email && <div className="sub mono">{c.email}</div>}
          </div>
          <div style={{ textAlign: 'right' }}>
            <EvidenceBar bar={bar} label={label.replace('match', 'evidence')} />
            <div className="sub" style={{ fontSize: 12 }}>{label} · {pct}%</div>
            <div className="sub" style={{ fontSize: 11.5 }}>resume covers {m.on_resume}/{m.total} · external evidence {ev}%</div>
          </div>
        </div>
        <div className="row wrap" style={{ marginTop: 8, fontSize: 12.5 }}>
          {c.last_applied
            ? <span className="chip">Applied {ago(c.last_applied.year)} · {c.last_applied.role} · {c.last_applied.stage}</span>
            : <span className="chip">Never applied before</span>}
          <span className="chip">{c.application_count} past application{c.application_count === 1 ? '' : 's'}{c.first_applied ? ` since ${c.first_applied}` : ''}</span>
          <span className="chip src">{c.sources_verified.join(' · ')}</span>
        </div>
        <div className="row wrap" style={{ marginTop: 8 }}>
          {m.well_evidenced.map(s => <span key={s} className="chip ok">{s}</span>)}
          {m.some.map(s => <span key={s} className="chip some">{s}</span>)}
          {m.thin.slice(0, 5).map(s => <span key={s} className="chip dim">{s}</span>)}
          {m.thin.length > 5 && <span className="chip dim">+{m.thin.length - 5} thin</span>}
        </div>
      </div>
    </Link>
  )
}
