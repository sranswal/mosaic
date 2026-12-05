export type Candidate = { id: string; name: string; current_title: string; location: string; applications: number; handles: Record<string, string | null> }
export type Resolve = { status: 'exact' | 'fuzzy' | 'multiple' | 'not_found'; query: string; matches: Candidate[] & { score: number }[] }
export type Signal = { source: string; kind: string; observation: string; weight: number; recency: number; dated?: string; url?: string }
export type Card = { claim_id: string; skill: string; assertion: string; raw_score: number; label: string; bar: string; independent_source_count: number; sources: string[]; signals: Signal[] }
export type Context = {
  candidate_id: string; engine: string
  identity: { name: string; title: string; location: string; email?: string; handles: Record<string, string | null>; sources_verified: string[] }
  professional_context: { summary: string; years_experience?: number; primary_stack: string[]; claimed_skills: string[]; trajectory: string; work_history: any[]; education: string[] }
  company_history: { application_count: number; first_seen?: number; prior_outcomes: any[]; recurring_themes: string[]; projects: any[]; recruiter_notes: string[] }
  external_signals: { github: any; leetcode: any; linkedin: any }
  claims: Card[]; gaps: string[]
}
export type Requirement = { requirement: string; skill: string; must_have?: boolean; matched_claim: string | null; raw_score: number; label: string; bar: string; independent_source_count: number; sources: string[]; on_resume: boolean; claim_id: string | null; card?: Card | null }
export type JDMatch = { requirements: Requirement[]; coverage: number; well_evidenced: string[]; thin: string[]; narrative: string }
export type Brief = { markdown: string; source_trail: string[]; sources_verified: string[] }
export type Question = { question: string; targets: string; why: string; listen_for: string }
export type Questions = { questions: Question[]; targets: { skill: string; label: string }[]; recurring_themes: string[] }
export type RankedCandidate = {
  rank: number; id: string; name: string; email?: string; current_title: string; location: string; years_experience?: number
  application_count: number; first_applied?: number
  last_applied?: { year: number; role: string; stage: string; outcome: string } | null
  sources_verified: string[]
  match: { coverage: number; strength: number; resume_fit: number; on_resume: number; total: number; score: number; well_evidenced: string[]; some: string[]; thin: string[]; requirements: Requirement[] }
}
export type Rank = { requirements: { requirement: string; skill: string; must_have?: boolean }[]; candidates: RankedCandidate[] }
export type GraphNode = { id: string; kind: 'doc' | 'entity'; label: string; types?: string[]; text?: string; description?: string }
export type Graph = { available: boolean; reason?: string; nodes: GraphNode[]; edges: { source: string; target: string; type: string }[] }
export type GraphEvidence = { available: boolean; reason?: string; in_graph: number; total: number; narrative: string | null; narrative_engine?: 'cognee' | 'llm-over-neo4j' | null
  matches: { requirement: string; skill: string; entities: string[]; entity_ids: string[]; documents: string[]; in_graph: boolean }[] }
export type MatchNode = { id: string; kind: 'jd' | 'candidate' | 'entity'; label: string; candidate_id?: string; requirement?: string; documents?: string[]; in_graph?: boolean }
export type MatchEdge = { source: string; target: string; type: 'matches' | 'belongs'; order: number; skill?: string; candidate_id?: string; documents?: string[] }
export type MatchGraph = { available: boolean; nodes: MatchNode[]; edges: MatchEdge[]; stats: Record<string, { matched_requirements: number; entities: number }>; requirements: { skill: string; requirement: string }[] }
export type Job = { job_id: string; title: string; department?: string; location?: string; status?: string; posted?: string; score?: number }
export type JobFull = Job & { jd_text: string }
export type SimilarJob = Job & { score: number; shared_skills: string[]; identical: boolean }
export type ChatMsg = { role: 'user' | 'assistant'; content: string; tools?: string[] }

// In dev, Vite proxies /api → backend. In production set VITE_API_BASE to the backend's public URL.
export const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, '') || '/api'

const j = async <T,>(r: Promise<Response>): Promise<T> => {
  const res = await r
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`)
  return res.json()
}
const post = (url: string, body: unknown) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

export const api = {
  candidates: () => j<Candidate[]>(fetch(`${API_BASE}/candidates`)),
  resolve: (name: string) => j<Resolve>(fetch(`${API_BASE}/candidates/resolve?name=${encodeURIComponent(name)}`)),
  context: (id: string) => j<Context>(fetch(`${API_BASE}/candidates/${id}/context`)),
  jdMatch: (id: string, jd_text: string) => j<JDMatch>(post(`${API_BASE}/candidates/${id}/jd-match`, { jd_text })),
  brief: (id: string, jd_text?: string) => j<Brief>(post(`${API_BASE}/candidates/${id}/brief`, { jd_text })),
  questions: (id: string, jd_text?: string) => j<Questions>(post(`${API_BASE}/candidates/${id}/interview-questions`, { jd_text })),
  chat: (candidate_id: string | null, message: string, history: ChatMsg[], jd_text?: string) =>
    j<{ reply: string; tool_calls: { tool: string }[] }>(post(`${API_BASE}/agent/chat`, { candidate_id, message, jd_text: jd_text || undefined, history: history.map(({ role, content }) => ({ role, content })) })),
  jds: () => j<{ name: string; text: string }[]>(fetch(`${API_BASE}/jds`)),
  rank: (jd_text: string) => j<Rank>(post(`${API_BASE}/jd/rank`, { jd_text })),
  extractJD: (file: File) => { const fd = new FormData(); fd.append('file', file); return j<{ filename: string; jd_text: string }>(fetch(`${API_BASE}/jd/extract`, { method: 'POST', body: fd })) },
  jobs: (q = '') => j<Job[]>(fetch(`${API_BASE}/jobs?q=${encodeURIComponent(q)}`)),
  job: (id: string) => j<JobFull>(fetch(`${API_BASE}/jobs/${encodeURIComponent(id)}`)),
  similar: (jd_text: string) => j<{ similar: SimilarJob[] }>(post(`${API_BASE}/jd/similar`, { jd_text })),
  matchGraph: (jd_text: string) => j<MatchGraph>(post(`${API_BASE}/jd/graph`, { jd_text })),
  graph: (id: string) => j<Graph>(fetch(`${API_BASE}/candidates/${id}/graph`)),
  graphEvidence: (id: string, jd_text: string) => j<GraphEvidence>(post(`${API_BASE}/candidates/${id}/graph-evidence`, { jd_text })),
  resumeUrl: (id: string) => `${API_BASE}/candidates/${id}/resume`,
}
