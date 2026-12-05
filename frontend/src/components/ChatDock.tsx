/* Floating chat launcher (bottom-right). Opens a window over any page; knows the candidate when on /c/:id. */
import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import ChatPanel from './ChatPanel'

export default function ChatDock() {
  const { pathname } = useLocation()
  const m = pathname.match(/^\/c\/([^/]+)/)
  const candidateId = m ? decodeURIComponent(m[1]) : null
  const [open, setOpen] = useState(false)
  const [pulse, setPulse] = useState(true)
  useEffect(() => { const t = setTimeout(() => setPulse(false), 6000); return () => clearTimeout(t) }, [])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', onKey); return () => window.removeEventListener('keydown', onKey)
  }, [])
  return (
    <>
      {open && (
        <div className="chat-window" role="dialog" aria-label="Ask Mosaic">
          <div className="chat-window-head">
            <span><span className="dot" /> Ask Mosaic <span className="sub">{candidateId ? '· about this candidate' : '· about anyone in the database'}</span></span>
            <button className="icon-btn" onClick={() => setOpen(false)} title="Close (Esc)">✕</button>
          </div>
          <ChatPanel key={candidateId ?? 'global'} candidateId={candidateId} compact />
        </div>
      )}
      <button className={`chat-fab ${open ? 'open' : ''} ${pulse && !open ? 'pulse' : ''}`} onClick={() => setOpen(o => !o)} title="Ask Mosaic">
        {open ? '✕' : <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 12a8 8 0 0 1-8 8H8l-5 3 1.5-4.5A8 8 0 1 1 21 12z" /></svg>}
      </button>
    </>
  )
}
