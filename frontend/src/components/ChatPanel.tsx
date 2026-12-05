import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { api, type ChatMsg } from '../api'
import { useJD } from '../jd'

const GLOBAL_CHIPS = [
  'Is Ananya Krishnan in our database?',
  'Is Vaishali in our database?',
  'Who has applied to us more than once?',
]
const CHIPS = [
  'Tell me about this candidate.',
  'How does this candidate align with the JD?',
  'Has this candidate applied to us before? What happened?',
  'Which skills are supported by external evidence?',
  'Where are the gaps between the resume and the evidence?',
]

export default function ChatPanel({ candidateId, compact = false }: { candidateId: string | null; compact?: boolean }) {
  const [jd] = useJD()
  const [msgs, setMsgs] = useState<ChatMsg[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs, busy])

  const send = async (text: string) => {
    if (!text.trim() || busy) return
    const history = msgs
    setMsgs(m => [...m, { role: 'user', content: text }])
    setInput('')
    setBusy(true)
    try {
      const r = await api.chat(candidateId, text, history, jd)
      setMsgs(m => [...m, { role: 'assistant', content: r.reply, tools: r.tool_calls.map(t => t.tool) }])
    } catch (e) {
      setMsgs(m => [...m, { role: 'assistant', content: `Error: ${(e as Error).message}` }])
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className={`card chat ${compact ? 'compact' : ''}`}>
      <div className="msgs">
        {msgs.length === 0 && <div className="na">{candidateId ? 'Answers cite their source. Absence of evidence is reported as such — never as a verdict.' : 'Ask about anyone on the platform. We check existence first — no invented profiles.'}</div>}
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.role === 'assistant' ? <div className="md"><ReactMarkdown>{m.content}</ReactMarkdown></div> : m.content}
            {/* {m.tools && m.tools.length > 0 && <span className="tools">tools: {m.tools.join(', ')}</span>} */}
          </div>
        ))}
        {busy && <div className="msg assistant"><span className="spinner" />thinking…</div>}
        <div ref={end} />
      </div>
      <div className="chips">{(candidateId ? CHIPS : GLOBAL_CHIPS).map(c => <button key={c} disabled={busy} onClick={() => send(c)}>{c}</button>)}</div>
      <form onSubmit={e => { e.preventDefault(); send(input) }}>
        <input value={input} onChange={e => setInput(e.target.value)} placeholder={candidateId ? 'Ask anything about this candidate…' : 'Ask about a candidate by name…'} disabled={busy} />
        <button className="primary" disabled={busy || !input.trim()}>Send</button>
      </form>
    </div>
  )
}
