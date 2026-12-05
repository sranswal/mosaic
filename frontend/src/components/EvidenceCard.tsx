import { useState } from 'react'
import type { Card } from '../api'
import EvidenceBar from './EvidenceBar'

const fmt = (iso?: string) => (iso ? iso.slice(0, 7) : 'undated')

export default function EvidenceCard({ card, defaultOpen = false }: { card: Card; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen)
  const n = card.independent_source_count
  return (
    <div className={`evidence ${open ? 'open' : ''}`} onClick={() => setOpen(o => !o)}>
      <div className="head">
        <div>
          <div className="skill">{card.skill}</div>
          <div className="label">{card.assertion}</div>
        </div>
        <div style={{ textAlign: 'right' }}>
          <EvidenceBar bar={card.bar} label={card.label} />
          <div className="label">{card.label} · {n === 0 ? 'no independent sources' : `supported by ${n} independent source${n > 1 ? 's' : ''}`}</div>
        </div>
      </div>
      {open && (
        <div className="trail" onClick={e => e.stopPropagation()}>
          {card.signals.length === 0 && <div className="na">No signals found outside the resume. This is a gap, not a verdict.</div>}
          {card.signals.map((s, i) => (
            <div key={i} className={`signal ${s.weight === 0 ? 'neg' : ''}`}>
              <span className="src">{s.source}</span>
              <span>{s.observation}{s.url && <> · <a href={s.url} target="_blank" rel="noreferrer" onClick={e => e.stopPropagation()}>open ↗</a></>}</span>
              <span className="w" title={`weight ${s.weight} × recency ${s.recency}`}>{s.weight}×{s.recency} · {fmt(s.dated)}</span>
            </div>
          ))}
          <div className="label">raw score {card.raw_score} = Σ weight × recency · claim source: resume</div>
        </div>
      )}
    </div>
  )
}
